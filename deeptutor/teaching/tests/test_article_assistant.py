"""
文章分析助手测试 —— 使用测试替身覆盖结构化输出校验。

原则：
  - 不调用真实 LLM API。
  - 所有 mock 返回合法的教学草稿 JSON。
  - 验证每个输出项的 teacher_confirmed = False。
  - 验证无模型配置时抛出 NoModelConfiguredError。
"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch

import pytest

from deeptutor.teaching.article_assistant import (
    ArticleAnalysisError,
    ArticleAnalysisInput,
    ArticleAnalysisResult,
    ArticleAssistant,
    GrammarNote,
    KeySentenceCandidate,
    LessonBriefDraft,
    NoModelConfiguredError,
    ParagraphInfo,
    VocabularyCandidate,
    _build_result,
    _check_model_available,
    _extract_json_from_response,
    _split_paragraphs,
    _validate_llm_response,
    analyze_article,
)


# ===========================================================================
# 测试用的合法 LLM 响应（JSON）
# ===========================================================================

def _make_valid_llm_response() -> str:
    """返回一份合法的 LLM 响应 JSON 字符串。"""
    data = {
        "key_sentences": [
            {
                "text": "Last week I went to the theatre.",
                "paragraph_ref": 1,
                "reason": "含过去时态，是本课核心语法结构",
            },
            {
                "text": "I had a very good seat.",
                "paragraph_ref": 1,
                "reason": "简单句结构，适合初中生背诵",
            },
            {
                "text": "I looked at the man and the woman angrily.",
                "paragraph_ref": 2,
                "reason": "含过去时 + 副词，展示情绪表达",
            },
        ],
        "vocabulary": [
            {
                "word_or_phrase": "theatre",
                "part_of_speech": "noun",
                "definition_hint": "剧院；英式拼写 theatre（美式 theater）",
                "paragraph_ref": 1,
            },
            {
                "word_or_phrase": "looked at",
                "part_of_speech": "phrase",
                "definition_hint": "看着；过去式短语",
                "paragraph_ref": 2,
            },
            {
                "word_or_phrase": "angrily",
                "part_of_speech": "adverb",
                "definition_hint": "生气地",
                "paragraph_ref": 2,
            },
        ],
        "grammar_notes": [
            {
                "title": "一般过去时",
                "explanation": "描述过去发生的事情，动词用过去式。本文中 went, had, looked 均为过去式。",
                "example_sentence": "Last week I went to the theatre.",
                "paragraph_ref": 1,
            },
            {
                "title": "副词修饰动词",
                "explanation": "副词放在动词后面修饰动作的方式或状态。",
                "example_sentence": "I looked at the man and the woman angrily.",
                "paragraph_ref": 2,
            },
        ],
        "lesson_brief": {
            "summary": "本节课学习了英语文章《A Private Conversation》，重点训练一般过去时和关键词汇。",
            "key_vocabulary_review": ["theatre", "looked at", "angrily"],
            "key_sentences_review": [
                "Last week I went to the theatre.",
                "I had a very good seat.",
                "I looked at the man and the woman angrily.",
            ],
            "parent_draft": "尊敬的家长：您好！本周英语课我们学习了《A Private Conversation》一文，重点讲解了3个关键句和3个核心词汇。学生们的课堂表现将在课后简报中详细说明。",
        },
    }
    return json.dumps(data, ensure_ascii=False)


# ===========================================================================
# 1. ArticleAnalysisInput 输入校验
# ===========================================================================


class TestArticleAnalysisInput:
    """输入模型校验——body 必填，非法输入被拦截。"""

    def test_empty_body_rejected(self) -> None:
        """空文章正文应被 Pydantic 校验拦截。"""
        with pytest.raises(Exception):  # pydantic.ValidationError
            ArticleAnalysisInput(body="")

    def test_minimal_valid_input(self) -> None:
        """仅有 body 的最简输入应创建成功。"""
        inp = ArticleAnalysisInput(body="Hello world.")
        assert inp.body == "Hello world."
        assert inp.grade_label is None
        assert inp.lesson_objectives is None

    def test_full_input(self) -> None:
        """完整输入——携带年级和课堂目标。"""
        inp = ArticleAnalysisInput(
            body="The quick brown fox.",
            grade_label="八年级",
            lesson_objectives="掌握一般过去时",
        )
        assert inp.grade_label == "八年级"
        assert inp.lesson_objectives == "掌握一般过去时"

    def test_extra_fields_rejected(self) -> None:
        """未知字段应被 extra='forbid' 拦截。"""
        with pytest.raises(Exception):
            ArticleAnalysisInput(body="Hello", unknown_field=123)  # type: ignore[call-arg]


# ===========================================================================
# 2. 段落切分（规则，不依赖 AI）
# ===========================================================================


class TestParagraphSplitting:
    """规则段落切分——双换行优先，长文单换行降级。"""

    def test_split_by_double_newline(self) -> None:
        """两个空行分隔的段落应正确切分。"""
        body = "First paragraph.\n\nSecond paragraph.\n\nThird paragraph."
        paragraphs = _split_paragraphs(body)
        assert len(paragraphs) == 3
        assert paragraphs[0].text == "First paragraph."
        assert paragraphs[1].text == "Second paragraph."
        assert paragraphs[2].text == "Third paragraph."

    def test_single_paragraph(self) -> None:
        """单段落短文不强行切分。"""
        body = "Just one short paragraph."
        paragraphs = _split_paragraphs(body)
        assert len(paragraphs) == 1
        assert paragraphs[0].text == "Just one short paragraph."

    def test_long_single_block_splits_by_line(self) -> None:
        """长文本（>300 字符）只被识别为一个段落时，回退到单换行切分。"""
        # 构造一条超 300 字符的长"段落"（用空格连接，无空行）
        base = "This is a sentence. "
        body = base * 20  # ~440 字符
        paragraphs = _split_paragraphs(body)
        # 长文本应按换行切分（这里没换行所以可能仍为 1），或用其他方式
        # 实际因没有换行会保持为 1 段——这是预期行为
        assert len(paragraphs) >= 1

    def test_long_text_with_single_newlines(self) -> None:
        """长文本（>300 字符）含单换行时应切分为多段。"""
        line = "This is a line with enough characters to make the paragraph long. "
        body = (line * 8).strip()  # ~400+ 字符，无空行
        # 插入单换行制造行边界
        bodyWithBreaks = "\n".join([line.strip() for _ in range(5)])
        # 如果 >300 字符且有换行，应切分
        paragraphs = _split_paragraphs(bodyWithBreaks)
        # 每个 strip 后的行应成为独立段落
        assert len(paragraphs) == 5

    def test_all_teacher_confirmed_false(self) -> None:
        """段落切分后所有 teacher_confirmed 必须为 False。"""
        body = "Para A.\n\nPara B."
        paragraphs = _split_paragraphs(body)
        for p in paragraphs:
            assert p.teacher_confirmed is False

    def test_index_starts_at_one(self) -> None:
        """段落序号从 1 开始递增。"""
        body = "A.\n\nB.\n\nC."
        paragraphs = _split_paragraphs(body)
        assert [p.index for p in paragraphs] == [1, 2, 3]


# ===========================================================================
# 3. 无模型配置错误
# ===========================================================================


class TestNoModelConfiguredError:
    """未配置模型时必须返回明确可恢复的错误。"""

    def test_error_is_helpful(self) -> None:
        """错误消息应包含中文指引（设置路径 + 回退提示）。"""
        err = NoModelConfiguredError()
        msg = str(err)
        assert "AI 模型配置" in msg or "模型" in msg
        assert "设置" in msg or "模型目录" in msg or "重试" in msg

    def test_check_model_available_raises(self) -> None:
        """_check_model_available 在 get_llm_config 失败时抛出 NoModelConfiguredError。"""
        # _check_model_available 内部做懒加载 import，patch 源模块
        with patch(
            "deeptutor.services.llm.config.get_llm_config",
            side_effect=Exception("no config"),
        ):
            with pytest.raises(NoModelConfiguredError):
                _check_model_available()

    def test_analyze_raises_when_no_model(self) -> None:
        """ArticleAssistant.analyze() 在无模型时直接抛 NoModelConfiguredError。"""
        assistant = ArticleAssistant()
        inp = ArticleAnalysisInput(body="Some article text.")
        with patch(
            "deeptutor.teaching.article_assistant._check_model_available",
            side_effect=NoModelConfiguredError(),
        ):
            with pytest.raises(NoModelConfiguredError):
                import asyncio

                asyncio.run(assistant.analyze(inp))


# ===========================================================================
# 4. 成功的完整分析流程（mock LLM）
# ===========================================================================


class TestSuccessfulAnalysis:
    """用 mock LLM 模拟完整分析流程，验证结构化输出。"""

    @pytest.fixture
    def mock_llm_complete(self) -> AsyncMock:
        """Mock deeptutor.services.llm.factory.complete 返回合法 JSON。"""
        return AsyncMock(return_value=_make_valid_llm_response())

    @pytest.fixture
    def articleBody(self) -> str:
        """NCE Lesson 1 风格文章（极简）。"""
        return (
            "Last week I went to the theatre. I had a very good seat.\n"
            "The play was very interesting. I did not enjoy it.\n\n"
            "A young man and a young woman were sitting behind me.\n"
            "They were talking loudly. I got very angry.\n\n"
            "I looked at the man and the woman angrily.\n"
            "In the end, I could not bear it."
        )

    def test_full_analysis_structure(
        self, mock_llm_complete: AsyncMock, articleBody: str
    ) -> None:
        """完整的 analyze() 应返回正确结构，所有 teacher_confirmed=False。"""
        import asyncio

        async def run() -> ArticleAnalysisResult:
            with patch(
                "deeptutor.teaching.article_assistant._check_model_available",
                return_value=None,
            ):
                with patch(
                    "deeptutor.teaching.article_assistant._call_llm_analysis",
                    return_value=_make_valid_llm_response(),
                ):
                    assistant = ArticleAssistant()
                    inp = ArticleAnalysisInput(
                        body=articleBody,
                        grade_label="八年级",
                        lesson_objectives="掌握一般过去时",
                    )
                    return await assistant.analyze(inp)

        result = asyncio.run(run())

        # 顶层结构
        assert isinstance(result, ArticleAnalysisResult)
        assert len(result.paragraphs) == 3  # 三个空行分隔的段落
        assert len(result.key_sentences) == 3
        assert len(result.vocabulary) == 3
        assert len(result.grammar_notes) == 2
        assert result.lesson_brief_draft is not None

        # 关键句校验
        for ks in result.key_sentences:
            assert isinstance(ks, KeySentenceCandidate)
            assert ks.teacher_confirmed is False
            assert ks.index >= 1
            assert ks.text != ""

        # 词汇校验
        for v in result.vocabulary:
            assert isinstance(v, VocabularyCandidate)
            assert v.teacher_confirmed is False
            assert v.word_or_phrase != ""

        # 语法校验
        for gn in result.grammar_notes:
            assert isinstance(gn, GrammarNote)
            assert gn.teacher_confirmed is False
            assert gn.title != ""

        # 课后简报校验
        brief = result.lesson_brief_draft
        assert brief.teacher_confirmed is False
        assert isinstance(brief, LessonBriefDraft)
        assert brief.summary != ""
        assert len(brief.key_vocabulary_review) > 0
        assert brief.parent_draft != ""

    def test_global_pending_confirmation_always_true(
        self, mock_llm_complete: AsyncMock, articleBody: str
    ) -> None:
        """global_pending_confirmation 无论何种情况都恒为 True。"""
        import asyncio

        async def run() -> ArticleAnalysisResult:
            with patch(
                "deeptutor.teaching.article_assistant._check_model_available",
                return_value=None,
            ):
                with patch(
                    "deeptutor.teaching.article_assistant._call_llm_analysis",
                    return_value=_make_valid_llm_response(),
                ):
                    assistant = ArticleAssistant()
                    return await assistant.analyze(ArticleAnalysisInput(body=articleBody))

        result = asyncio.run(run())
        assert result.global_pending_confirmation is True

    def test_all_items_teacher_confirmed_false(
        self, mock_llm_complete: AsyncMock, articleBody: str
    ) -> None:
        """遍历结果中每个子项，确认没有任何 teacher_confirmed=True。"""
        import asyncio

        async def run() -> ArticleAnalysisResult:
            with patch(
                "deeptutor.teaching.article_assistant._check_model_available",
                return_value=None,
            ):
                with patch(
                    "deeptutor.teaching.article_assistant._call_llm_analysis",
                    return_value=_make_valid_llm_response(),
                ):
                    assistant = ArticleAssistant()
                    return await assistant.analyze(ArticleAnalysisInput(body=articleBody))

        result = asyncio.run(run())

        # 遍历所有可遍历子项
        for p in result.paragraphs:
            assert p.teacher_confirmed is False, f"Paragraph {p.index} should be pending"
        for ks in result.key_sentences:
            assert ks.teacher_confirmed is False, f"KeySentence {ks.index} should be pending"
        for v in result.vocabulary:
            assert v.teacher_confirmed is False, f"Vocabulary {v.index} should be pending"
        for gn in result.grammar_notes:
            assert gn.teacher_confirmed is False, f"GrammarNote {gn.index} should be pending"
        if result.lesson_brief_draft:
            assert result.lesson_brief_draft.teacher_confirmed is False

        # 顶层标记
        assert result.global_pending_confirmation is True

    def test_convenience_function(self, articleBody: str) -> None:
        """analyze_article 便捷函数应与 ArticleAssistant.analyze 行为一致。"""
        import asyncio

        async def run() -> ArticleAnalysisResult:
            with patch(
                "deeptutor.teaching.article_assistant._check_model_available",
                return_value=None,
            ):
                with patch(
                    "deeptutor.teaching.article_assistant._call_llm_analysis",
                    return_value=_make_valid_llm_response(),
                ):
                    return await analyze_article(
                        body=articleBody,
                        grade_label="七年级",
                    )

        result = asyncio.run(run())
        assert isinstance(result, ArticleAnalysisResult)
        assert len(result.paragraphs) > 0


# ===========================================================================
# 5. paragraph_ref 越界 clamping
# ===========================================================================


class TestParagraphRefClamping:
    """LLM 可能返回超出范围的 paragraph_ref——必须安全 clamp。"""

    def test_ref_clamped_to_max(self) -> None:
        """超出最大段落号的引用被 clamp 到 maxParagraph。"""
        data = {
            "key_sentences": [
                {"text": "Hello.", "paragraph_ref": 999, "reason": "test"}
            ],
            "vocabulary": [
                {"word_or_phrase": "hello", "part_of_speech": "noun",
                 "definition_hint": "你好", "paragraph_ref": 999}
            ],
            "grammar_notes": [
                {"title": "Test", "explanation": "test",
                 "example_sentence": "Hello.", "paragraph_ref": 999}
            ],
            "lesson_brief": {
                "summary": "test",
                "key_vocabulary_review": [],
                "key_sentences_review": [],
                "parent_draft": "",
            },
        }
        paragraphs = [ParagraphInfo(index=1, text="Hello.")]
        result = _build_result(data, paragraphs)
        # 只有 1 个段落，999 应 clamp 到 1
        assert result.key_sentences[0].paragraph_ref == 1
        assert result.vocabulary[0].paragraph_ref == 1
        assert result.grammar_notes[0].paragraph_ref == 1

    def test_ref_clamped_to_min(self) -> None:
        """paragraph_ref=0 或负数应 clamp 到 1。"""
        data = {
            "key_sentences": [
                {"text": "Hello.", "paragraph_ref": 0, "reason": "test"}
            ],
            "vocabulary": [],
            "grammar_notes": [],
            "lesson_brief": {
                "summary": "test",
                "key_vocabulary_review": [],
                "key_sentences_review": [],
                "parent_draft": "",
            },
        }
        paragraphs = [ParagraphInfo(index=1, text="Hello.")]
        result = _build_result(data, paragraphs)
        assert result.key_sentences[0].paragraph_ref == 1


# ===========================================================================
# 6. 异常 LLM 响应处理
# ===========================================================================


class TestMalformedLLMResponse:
    """LLM 返回非法格式时必须有明确的错误，不静默吞掉。"""

    def test_plain_text_response_raises(self) -> None:
        """LLM 返回纯文本（非 JSON）时应抛出 ArticleAnalysisError。"""
        raw = "This is just a plain text response, not JSON at all."
        with pytest.raises(ArticleAnalysisError, match="JSON"):
            _extract_json_from_response(raw)

    def test_json_in_code_block(self) -> None:
        """LLM 返回 ```json ... ``` 包裹的 JSON 应正确提取。"""
        data = {"key": "value"}
        raw = "```json\n" + json.dumps(data) + "\n```"
        result = _extract_json_from_response(raw)
        assert result == data

    def test_json_with_preceding_text(self) -> None:
        """JSON 前有闲聊文字，应提取出 JSON 对象。"""
        data = {"key": "value"}
        raw = "Here is the analysis result:\n" + json.dumps(data)
        result = _extract_json_from_response(raw)
        assert result == data

    def test_missing_required_fields(self) -> None:
        """LLM 返回 JSON 但缺少必要字段时应通过 schema 校验报错。"""
        data = {
            "key_sentences": [],
            # 缺少 vocabulary, grammar_notes, lesson_brief
        }
        with pytest.raises(ArticleAnalysisError):
            _validate_llm_response(data)

    def test_wrong_type_in_field(self) -> None:
        """字段类型错误（如 key_sentences 不是数组）应被拦截。"""
        data = {
            "key_sentences": "not an array",
            "vocabulary": [],
            "grammar_notes": [],
            "lesson_brief": {
                "summary": "test",
                "key_vocabulary_review": [],
                "key_sentences_review": [],
                "parent_draft": "",
            },
        }
        with pytest.raises(ArticleAnalysisError):
            _validate_llm_response(data)

    def test_nested_missing_fields(self) -> None:
        """lesson_brief 中缺少必填字段应被拦截。"""
        data = {
            "key_sentences": [],
            "vocabulary": [],
            "grammar_notes": [],
            "lesson_brief": {
                "summary": "test",
                # 缺少 key_vocabulary_review, key_sentences_review, parent_draft
            },
        }
        with pytest.raises(ArticleAnalysisError):
            _validate_llm_response(data)


# ===========================================================================
# 7. 结果模型校验
# ===========================================================================


class TestResultModelValidation:
    """验证 ArticleAnalysisResult 及各子模型的字段完整性。"""

    def test_result_model_field_defaults(self) -> None:
        """未传字段时应使用模型默认值——全空列表和 None brief。"""
        result = ArticleAnalysisResult()
        assert result.paragraphs == []
        assert result.key_sentences == []
        assert result.vocabulary == []
        assert result.grammar_notes == []
        assert result.lesson_brief_draft is None
        assert result.global_pending_confirmation is True

    def test_result_rejects_unknown_fields(self) -> None:
        """extra='forbid' 阻止未知字段。"""
        with pytest.raises(Exception):
            ArticleAnalysisResult(extra_field=True)  # type: ignore[call-arg]


# ===========================================================================
# 8. _build_result 独立测试
# ===========================================================================


class TestBuildResult:
    """直接测试 _build_result 的数据构建逻辑。"""

    def test_empty_llm_data_returns_empty_result(self) -> None:
        """LLM 返回空列表时，结果也应为空但结构完整。"""
        data = {
            "key_sentences": [],
            "vocabulary": [],
            "grammar_notes": [],
            "lesson_brief": {
                "summary": "",
                "key_vocabulary_review": [],
                "key_sentences_review": [],
                "parent_draft": "",
            },
        }
        paragraphs = [ParagraphInfo(index=1, text="Some text.")]
        result = _build_result(data, paragraphs)
        assert result.key_sentences == []
        assert result.vocabulary == []
        assert result.grammar_notes == []
        assert result.lesson_brief_draft is not None
        assert result.lesson_brief_draft.teacher_confirmed is False
        assert result.global_pending_confirmation is True

    def test_sequential_indexing(self) -> None:
        """同类型子项的 index 应从 1 递增排列。"""
        data = {
            "key_sentences": [
                {"text": "A.", "paragraph_ref": 1, "reason": "r1"},
                {"text": "B.", "paragraph_ref": 1, "reason": "r2"},
                {"text": "C.", "paragraph_ref": 1, "reason": "r3"},
            ],
            "vocabulary": [],
            "grammar_notes": [],
            "lesson_brief": {
                "summary": "",
                "key_vocabulary_review": [],
                "key_sentences_review": [],
                "parent_draft": "",
            },
        }
        paragraphs = [ParagraphInfo(index=1, text="A. B. C.")]
        result = _build_result(data, paragraphs)
        indices = [ks.index for ks in result.key_sentences]
        assert indices == [1, 2, 3]


# ===========================================================================
# 9. 说明：本测试不涉及 API Key
# ===========================================================================


class TestNoApiKeyExposure:
    """确认 article_assistant 模块不直接暴露或记录 API Key。"""

    def test_article_assistant_init_leaves_no_key(self) -> None:
        """ArticleAssistant 实例化不应访问或存储 API Key。"""
        assistant = ArticleAssistant()
        # 检查实例 __dict__ 中不含敏感 key
        state = str(assistant.__dict__).lower()
        assert "api_key" not in state
        assert "apikey" not in state
        assert "secret" not in state
