"""
文章分析助手 —— Delta K12 初中英语小班 AI 辅助服务。

在老师确认材料后，AI 只提供草稿辅助：
  - 段落切分（基于规则）
  - 候选关键句（AI 草拟）
  - 词汇/短语候选（AI 草拟）
  - 语法提示候选（AI 草拟）
  - 课后简报草稿（AI 草拟）

核心原则：
  1. 任何 AI 输出都必须标记为"老师待确认"（teacher_confirmed = False）。
  2. 不把 AI 结果直接写成课堂正式记录。
  3. 没有模型配置时返回明确、可恢复的错误，不伪造 AI 结果。
  4. 不调用或暴露任何 API Key。
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Optional

from pydantic import BaseModel, Field, ValidationError

logger = logging.getLogger(__name__)


# ===========================================================================
# 数据模型 —— 所有 teacher_confirmed 默认 False（老师待确认）
# ===========================================================================


class ArticleAnalysisInput(BaseModel):
    """文章分析输入——老师提交的文章基本信息。

    body 是唯一必填字段；grade_label 与 lesson_objectives 为可选上下文，
    帮助 AI 生成更贴合年级的词汇和语法提示。
    """

    body: str = Field(..., description="文章正文", min_length=1)
    grade_label: Optional[str] = Field(default=None, description="年级标签，例如 '八年级'")
    lesson_objectives: Optional[str] = Field(default=None, description="课堂目标，例如 '掌握过去进行时'")

    model_config = {"extra": "forbid"}


class ParagraphInfo(BaseModel):
    """段落信息——基于规则自动切分，非 AI 生成。"""

    index: int = Field(..., description="段落序号，从 1 开始")
    text: str = Field(..., description="段落文本")
    teacher_confirmed: bool = Field(default=False, description="老师是否已确认此段落切分")

    model_config = {"extra": "forbid"}


class KeySentenceCandidate(BaseModel):
    """候选关键句——AI 草拟，老师确认后方可用于课堂。"""

    index: int = Field(..., description="关键句序号")
    text: str = Field(..., description="关键句原文")
    paragraph_ref: int = Field(..., description="所属段落序号")
    reason: str = Field(default="", description="教学价值说明，例如 '含本课核心语法结构'")
    teacher_confirmed: bool = Field(default=False, description="老师是否已确认此关键句")

    model_config = {"extra": "forbid"}


class VocabularyCandidate(BaseModel):
    """词汇/短语候选——AI 草拟，含词性与教学提示。"""

    index: int = Field(..., description="词汇序号")
    word_or_phrase: str = Field(..., description="词汇或短语原文")
    part_of_speech: str = Field(default="", description="词性，例如 'noun / verb / adjective / phrase'")
    definition_hint: str = Field(default="", description="中文释义或教学提示")
    paragraph_ref: int = Field(..., description="所属段落序号")
    teacher_confirmed: bool = Field(default=False, description="老师是否已确认此词汇")

    model_config = {"extra": "forbid"}


class GrammarNote(BaseModel):
    """语法提示候选——AI 草拟，含标题、说明与例句。"""

    index: int = Field(..., description="语法点序号")
    title: str = Field(..., description="语法点标题，例如 '过去进行时'")
    explanation: str = Field(..., description="语法说明")
    example_sentence: str = Field(default="", description="从文章中摘出的例句")
    paragraph_ref: int = Field(..., description="所属段落序号")
    teacher_confirmed: bool = Field(default=False, description="老师是否已确认此语法提示")

    model_config = {"extra": "forbid"}


class LessonBriefDraft(BaseModel):
    """课后简报草稿——AI 生成，老师编辑后方可发送。"""

    summary: str = Field(default="", description="本节课堂内容摘要")
    key_vocabulary_review: list[str] = Field(default_factory=list, description="重点词汇复习列表")
    key_sentences_review: list[str] = Field(default_factory=list, description="重点句子复习列表")
    parent_draft: str = Field(default="", description="家长简报中文草稿")
    teacher_confirmed: bool = Field(default=False, description="老师是否已确认此简报")

    model_config = {"extra": "forbid"}


class ArticleAnalysisResult(BaseModel):
    """文章分析完整结果。

    所有子项默认 teacher_confirmed = False，且顶层
    global_pending_confirmation 恒为 True —— 这是本服务的硬约束：
    未经老师确认的 AI 输出不是课堂正式记录。
    """

    paragraphs: list[ParagraphInfo] = Field(default_factory=list, description="段落切分")
    key_sentences: list[KeySentenceCandidate] = Field(default_factory=list, description="候选关键句")
    vocabulary: list[VocabularyCandidate] = Field(default_factory=list, description="词汇/短语候选")
    grammar_notes: list[GrammarNote] = Field(default_factory=list, description="语法提示候选")
    lesson_brief_draft: Optional[LessonBriefDraft] = Field(default=None, description="课后简报草稿")
    global_pending_confirmation: bool = Field(default=True, description="全局待确认标记（恒为 True）")

    model_config = {"extra": "forbid"}


# ===========================================================================
# 错误类型
# ===========================================================================


class NoModelConfiguredError(Exception):
    """没有模型配置时的可恢复错误。

    不伪造 AI 结果；老师在此期间仍可手动编辑文章片段和教学重点。
    """

    def __init__(self) -> None:
        super().__init__(
            "未检测到已激活的 AI 模型配置。"
            "请在 设置 > 模型目录 中激活一个模型后重试。"
            "在模型未配置期间，老师仍可手动编辑文章片段和教学重点。"
        )


class ArticleAnalysisError(Exception):
    """文章分析过程中发生的可恢复错误（如 LLM 返回格式异常）。"""

    pass


# ===========================================================================
# LLM 响应 JSON Schema（用于 structured output 校验）
# ===========================================================================

_LLM_RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "key_sentences": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "text": {"type": "string"},
                    "paragraph_ref": {"type": "integer", "minimum": 1},
                    "reason": {"type": "string"},
                },
                "required": ["text", "paragraph_ref", "reason"],
                "additionalProperties": False,
            },
        },
        "vocabulary": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "word_or_phrase": {"type": "string"},
                    "part_of_speech": {"type": "string"},
                    "definition_hint": {"type": "string"},
                    "paragraph_ref": {"type": "integer", "minimum": 1},
                },
                "required": ["word_or_phrase", "part_of_speech", "definition_hint", "paragraph_ref"],
                "additionalProperties": False,
            },
        },
        "grammar_notes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "explanation": {"type": "string"},
                    "example_sentence": {"type": "string"},
                    "paragraph_ref": {"type": "integer", "minimum": 1},
                },
                "required": ["title", "explanation", "example_sentence", "paragraph_ref"],
                "additionalProperties": False,
            },
        },
        "lesson_brief": {
            "type": "object",
            "properties": {
                "summary": {"type": "string"},
                "key_vocabulary_review": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "key_sentences_review": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "parent_draft": {"type": "string"},
            },
            "required": ["summary", "key_vocabulary_review", "key_sentences_review", "parent_draft"],
            "additionalProperties": False,
        },
    },
    "required": ["key_sentences", "vocabulary", "grammar_notes", "lesson_brief"],
    "additionalProperties": False,
}


# ===========================================================================
# 提示词模板
# ===========================================================================

def _build_system_prompt(gradeLabel: Optional[str], lessonObjectives: Optional[str]) -> str:
    """构建系统提示词——设定 AI 为 K12 英语教学辅助角色。"""
    gradeContext = f" 适用年级：{gradeLabel}。" if gradeLabel else ""
    objectivesContext = f" 课堂目标：{lessonObjectives}。" if lessonObjectives else ""

    return (
        "你是一名中国初中英语教学助理。你的职责是辅助老师备课，"
        "所有输出均为草稿，仅供老师审核和编辑，不得直接用作课堂教学内容。\n"
        f"背景信息：{gradeContext}{objectivesContext}\n"
        "输出必须为严格的 JSON 格式，不得包含额外解释文字。"
    )


def _build_user_prompt(body: str, paragraphCount: int) -> str:
    """构建用户提示词——传入文章全文和段落切分数。"""
    return (
        "分析以下英语文章，输出 JSON 格式的教学草稿。\n\n"
        f"文章全文：\n{body}\n\n"
        f"文章已被切分为 {paragraphCount} 个段落（paragraph_ref 请引用段落序号）。\n\n"
        "输出 JSON 结构：\n"
        "{\n"
        '  "key_sentences": [\n'
        '    {"text": "句子原文", "paragraph_ref": 段落序号,\n'
        '     "reason": "选这句为关键句的中文教学理由"}\n'
        "  ],\n"
        '  "vocabulary": [\n'
        '    {"word_or_phrase": "单词或短语", "part_of_speech": "词性",\n'
        '     "definition_hint": "中文释义或教学提示", "paragraph_ref": 段落序号}\n'
        "  ],\n"
        '  "grammar_notes": [\n'
        '    {"title": "语法点名称", "explanation": "语法说明",\n'
        '     "example_sentence": "文中例句", "paragraph_ref": 段落序号}\n'
        "  ],\n"
        '  "lesson_brief": {\n'
        '    "summary": "本节课堂内容中文摘要",\n'
        '    "key_vocabulary_review": ["词汇1", "词汇2"],\n'
        '    "key_sentences_review": ["句子1", "句子2"],\n'
        '    "parent_draft": "家长简报中文草稿"\n'
        "  }\n"
        "}\n\n"
        "要求：\n"
        "1. key_sentences 选出 3-8 个最有教学价值的句子。\n"
        "2. vocabulary 选出 5-15 个值得讲解的词汇/短语。\n"
        "3. grammar_notes 指出 1-5 个可讲的语法点，标题用中文。\n"
        "4. lesson_brief 中的所有文本用中文撰写。\n"
        "5. 所有 paragraph_ref 必须引用实际存在的段落序号。"
    )


# ===========================================================================
# 段落切分（基于规则，不依赖 AI）
# ===========================================================================

_PARAGRAPH_SEPARATOR = re.compile(r"\n\s*\n")  # 空行分隔段落
_LINE_BREAK = re.compile(r"\n")  # 单换行也可作为弱分隔


def _split_paragraphs(body: str) -> list[ParagraphInfo]:
    """用规则切分文章段落。

    策略：
      1. 先按连续空行（``\\n\\s*\\n``）切分。
      2. 如只切出 1 段但文本较长（>300 字符），尝试按单换行再切。
      3. 过滤空段落。
    """
    rawParts = _PARAGRAPH_SEPARATOR.split(body.strip())
    # 过滤空段落
    parts = [p.strip() for p in rawParts if p.strip()]

    # 如果只切出 1 段但文本很长，尝试按单换行切分
    if len(parts) == 1 and len(parts[0]) > 300:
        lineParts = _LINE_BREAK.split(parts[0])
        parts = [p.strip() for p in lineParts if p.strip()]

    # 构建段落对象，所有 teacher_confirmed 默认 False
    result: list[ParagraphInfo] = []
    for idx, text in enumerate(parts, start=1):
        result.append(
            ParagraphInfo(
                index=idx,
                text=text,
                teacher_confirmed=False,
            )
        )
    return result


# ===========================================================================
# LLM 调用与结果解析
# ===========================================================================


def _check_model_available() -> None:
    """检查 LLM 模型是否已配置。未配置时抛出 NoModelConfiguredError。"""
    try:
        from deeptutor.services.llm.config import get_llm_config

        config = get_llm_config()
        if not config.model:
            raise NoModelConfiguredError()
    except NoModelConfiguredError:
        raise
    except Exception as exc:
        # get_llm_config 可能抛出 LLMConfigError（model 为空或 url 为空）
        # 将底层错误包装为 NoModelConfiguredError
        raise NoModelConfiguredError() from exc


async def _call_llm_analysis(
    systemPrompt: str,
    userPrompt: str,
) -> str:
    """调用 LLM 进行分析，返回原始文本。

    Raises:
        NoModelConfiguredError: 模型未配置。
        ArticleAnalysisError: LLM 调用失败或返回异常。
    """
    _check_model_available()

    try:
        from deeptutor.services.llm.config import get_llm_config
        from deeptutor.services.llm.factory import complete

        config = get_llm_config()
        response = await complete(
            prompt=userPrompt,
            system_prompt=systemPrompt,
            model=config.model,
            api_key=config.api_key,
            base_url=config.base_url,
            api_version=config.api_version,
            binding=config.binding,
            temperature=0.3,
            max_tokens=4096,
            extra_headers=config.extra_headers,
        )
        return response

    except NoModelConfiguredError:
        raise
    except Exception as exc:
        logger.error("LLM 调用失败: %s", exc)
        raise ArticleAnalysisError(
            f"AI 分析请求失败：{exc}。请检查模型配置或稍后重试。"
        ) from exc


def _extract_json_from_response(rawResponse: str) -> dict[str, Any]:
    """从 LLM 原始响应中提取 JSON 对象。

    兼容 LLM 可能包裹在 ```json ... ``` 代码块内的情况。
    """
    text = rawResponse.strip()
    # 尝试从 markdown 代码块中提取 JSON
    codeBlockPattern = re.compile(r"```(?:json)?\s*\n?(.*?)\n?```", re.DOTALL)
    match = codeBlockPattern.search(text)
    if match:
        text = match.group(1).strip()

    # 尝试找到最外层的 { ... }
    firstBrace = text.find("{")
    lastBrace = text.rfind("}")
    if firstBrace != -1 and lastBrace > firstBrace:
        text = text[firstBrace : lastBrace + 1]

    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise ArticleAnalysisError(
            f"AI 返回的内容不是有效的 JSON 格式：{exc}。请重试或手动编辑教学重点。"
        ) from exc


def _validate_llm_response(rawData: dict[str, Any]) -> dict[str, Any]:
    """用 JSON Schema 校验 LLM 返回的结构化数据。

    校验不通过时抛出 ArticleAnalysisError，不将无效数据写入课堂记录。
    """
    try:
        import jsonschema

        jsonschema.validate(instance=rawData, schema=_LLM_RESPONSE_SCHEMA)
    except ImportError:
        # jsonschema 未安装时跳过 schema 校验，仅做基本 key 检查
        requiredKeys = {"key_sentences", "vocabulary", "grammar_notes", "lesson_brief"}
        missingKeys = requiredKeys - set(rawData.keys())
        if missingKeys:
            raise ArticleAnalysisError(
                f"AI 响应缺少必要字段：{', '.join(sorted(missingKeys))}。请重试。"
            )
    except jsonschema.ValidationError as exc:
        raise ArticleAnalysisError(
            f"AI 响应格式不符合预期：{exc.message}。请重试。"
        ) from exc

    return rawData


def _build_result(
    rawData: dict[str, Any],
    paragraphs: list[ParagraphInfo],
) -> ArticleAnalysisResult:
    """将 LLM 返回的原始数据构建为 ArticleAnalysisResult。

    关键约束：
      - 所有子项的 teacher_confirmed 强制为 False。
      - global_pending_confirmation 强制为 True。
      - 自动给每一项分配序号。
      - paragraph_ref 超出范围时调整到有效范围。
    """
    maxParagraph = len(paragraphs)

    def _clampParagraphRef(ref: int) -> int:
        """将段落引用限定在有效范围内。"""
        if ref < 1:
            return 1
        if ref > maxParagraph:
            return maxParagraph
        return ref

    # 构建关键句列表
    keySentences: list[KeySentenceCandidate] = []
    for i, item in enumerate(rawData.get("key_sentences", []), start=1):
        keySentences.append(
            KeySentenceCandidate(
                index=i,
                text=item.get("text", ""),
                paragraph_ref=_clampParagraphRef(item.get("paragraph_ref", 1)),
                reason=item.get("reason", ""),
                teacher_confirmed=False,
            )
        )

    # 构建词汇列表
    vocabulary: list[VocabularyCandidate] = []
    for i, item in enumerate(rawData.get("vocabulary", []), start=1):
        vocabulary.append(
            VocabularyCandidate(
                index=i,
                word_or_phrase=item.get("word_or_phrase", ""),
                part_of_speech=item.get("part_of_speech", ""),
                definition_hint=item.get("definition_hint", ""),
                paragraph_ref=_clampParagraphRef(item.get("paragraph_ref", 1)),
                teacher_confirmed=False,
            )
        )

    # 构建语法提示列表
    grammarNotes: list[GrammarNote] = []
    for i, item in enumerate(rawData.get("grammar_notes", []), start=1):
        grammarNotes.append(
            GrammarNote(
                index=i,
                title=item.get("title", ""),
                explanation=item.get("explanation", ""),
                example_sentence=item.get("example_sentence", ""),
                paragraph_ref=_clampParagraphRef(item.get("paragraph_ref", 1)),
                teacher_confirmed=False,
            )
        )

    # 构建课后简报草稿
    briefRaw = rawData.get("lesson_brief", {})
    lessonBrief = LessonBriefDraft(
        summary=briefRaw.get("summary", ""),
        key_vocabulary_review=list(briefRaw.get("key_vocabulary_review", [])),
        key_sentences_review=list(briefRaw.get("key_sentences_review", [])),
        parent_draft=briefRaw.get("parent_draft", ""),
        teacher_confirmed=False,
    )

    return ArticleAnalysisResult(
        paragraphs=paragraphs,
        key_sentences=keySentences,
        vocabulary=vocabulary,
        grammar_notes=grammarNotes,
        lesson_brief_draft=lessonBrief,
        global_pending_confirmation=True,
    )


# ===========================================================================
# ArticleAssistant —— 主服务类
# ===========================================================================


class ArticleAssistant:
    """文章分析助手——老师确认材料后，AI 提供草稿辅助。

    用法::

        assistant = ArticleAssistant()
        inputData = ArticleAnalysisInput(
            body="Last week I went to the theatre...",
            grade_label="八年级",
            lesson_objectives="掌握过去进行时",
        )
        result = await assistant.analyze(inputData)
        # result 中所有 teacher_confirmed 均为 False
        # result.global_pending_confirmation 恒为 True

    ``analyze()`` 是唯一公开入口。本类不持有 API Key、不暴露配置细节。
    """

    async def analyze(self, articleInput: ArticleAnalysisInput) -> ArticleAnalysisResult:
        """分析文章，返回完整教学辅助草稿。

        流程：
          1. 规则切分段落。
          2. 调用 LLM 草拟关键句、词汇、语法提示和课后简报。
          3. 校验并构建结果（所有子项标记为待确认）。

        Raises:
            NoModelConfiguredError: 未配置 AI 模型时立即返回，不伪造结果。
            ArticleAnalysisError: LLM 返回格式异常时的可恢复错误。
        """
        # 步骤 1：规则切分段落（不依赖 AI）
        paragraphs = _split_paragraphs(articleInput.body)

        # 步骤 2 & 3 & 4：构建提示词 → 调用 LLM → 校验 → 构建结果
        systemPrompt = _build_system_prompt(
            articleInput.grade_label, articleInput.lesson_objectives
        )
        userPrompt = _build_user_prompt(articleInput.body, len(paragraphs))

        rawResponse = await _call_llm_analysis(systemPrompt, userPrompt)
        rawData = _extract_json_from_response(rawResponse)
        validatedData = _validate_llm_response(rawData)
        result = _build_result(validatedData, paragraphs)

        logger.info(
            "文章分析完成：%d 段落, %d 关键句, %d 词汇, %d 语法点",
            len(result.paragraphs),
            len(result.key_sentences),
            len(result.vocabulary),
            len(result.grammar_notes),
        )

        return result


# ===========================================================================
# 便捷函数
# ===========================================================================


async def analyze_article(
    body: str,
    grade_label: Optional[str] = None,
    lesson_objectives: Optional[str] = None,
) -> ArticleAnalysisResult:
    """分析文章的便捷入口。

    Args:
        body: 文章正文。
        grade_label: 可选年级标签。
        lesson_objectives: 可选课堂目标。

    Returns:
        ArticleAnalysisResult，所有子项标记为老师待确认。

    Raises:
        NoModelConfiguredError: 未配置 AI 模型。
        ArticleAnalysisError: AI 返回格式异常。
    """
    assistant = ArticleAssistant()
    inputData = ArticleAnalysisInput(
        body=body,
        grade_label=grade_label,
        lesson_objectives=lesson_objectives,
    )
    return await assistant.analyze(inputData)


__all__ = [
    # 数据模型
    "ArticleAnalysisInput",
    "ArticleAnalysisResult",
    "ParagraphInfo",
    "KeySentenceCandidate",
    "VocabularyCandidate",
    "GrammarNote",
    "LessonBriefDraft",
    # 错误
    "NoModelConfiguredError",
    "ArticleAnalysisError",
    # 服务
    "ArticleAssistant",
    "analyze_article",
]
