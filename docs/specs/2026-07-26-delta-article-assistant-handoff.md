# Delta K12 Article Assistant —— 交接设计文档

> 本文档是 `deeptutor/teaching/article_assistant.py` 的交接说明，供后端 API 实现、前端联调和 QA 验收使用。
>
> 不新增 API 路由、不修改教学后端。本文描述当前实现状态与未来 API 建议。

---

## 1. ArticleAssistant 的输入、输出与错误

### 1.1 输入：`ArticleAnalysisInput`

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `body` | `str` | 是 | 文章正文，`min_length=1` |
| `grade_label` | `str \| None` | 否 | 年级标签，例如 `"八年级"` |
| `lesson_objectives` | `str \| None` | 否 | 课堂目标，例如 `"掌握过去进行时"` |

所有字段 `extra="forbid"`，拒绝未知字段。

### 1.2 输出：`ArticleAnalysisResult`

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `paragraphs` | `list[ParagraphInfo]` | 规则切分的段落，`teacher_confirmed=False` |
| `key_sentences` | `list[KeySentenceCandidate]` | AI 草拟的关键句，3-8 条 |
| `vocabulary` | `list[VocabularyCandidate]` | AI 草拟的词汇/短语，5-15 条 |
| `grammar_notes` | `list[GrammarNote]` | AI 草拟的语法提示，1-5 条 |
| `lesson_brief_draft` | `LessonBriefDraft \| None` | 课后简报草稿（全中文） |
| `global_pending_confirmation` | `bool` | **恒为 `True`** |

**子模型字段速查：**

`ParagraphInfo`：`index`（int）、`text`（str）、`teacher_confirmed`（bool，默认 `False`）

`KeySentenceCandidate`：`index`（int）、`text`（str）、`paragraph_ref`（int）、`reason`（str）、`teacher_confirmed`（bool，默认 `False`）

`VocabularyCandidate`：`index`（int）、`word_or_phrase`（str）、`part_of_speech`（str）、`definition_hint`（str）、`paragraph_ref`（int）、`teacher_confirmed`（bool，默认 `False`）

`GrammarNote`：`index`（int）、`title`（str）、`explanation`（str）、`example_sentence`（str）、`paragraph_ref`（int）、`teacher_confirmed`（bool，默认 `False`）

`LessonBriefDraft`：`summary`（str）、`key_vocabulary_review`（list[str]）、`key_sentences_review`（list[str]）、`parent_draft`（str）、`teacher_confirmed`（bool，默认 `False`）

### 1.3 错误类型

| 错误 | 触发条件 | 可恢复？ |
| --- | --- | --- |
| `NoModelConfiguredError` | `get_llm_config()` 失败或 `model` 为空 | 是——老师可手动编辑片段 |
| `ArticleAnalysisError` | LLM 返回非 JSON 或 JSON Schema 校验不通过 | 是——重试或手动编辑 |

**`NoModelConfiguredError` 消息（中文）**：
> 未检测到已激活的 AI 模型配置。请在 设置 > 模型目录 中激活一个模型后重试。在模型未配置期间，老师仍可手动编辑文章片段和教学重点。

---

## 2. 输出 → ArticleSegment 草稿映射

API 契约中的 `ArticleSegment`（`segment_type` 枚举：`paragraph | key_sentence | vocabulary | grammar_note`）与 `ArticleAnalysisResult` 的子项的对应关系：

| ArticleAnalysisResult 字段 | 映射到的 segment_type | 映射字段 |
| --- | --- | --- |
| `paragraphs[i]` | `paragraph` | `content = text`，`sort_order = index` |
| `key_sentences[i]` | `key_sentence` | `content = text`，`sort_order = index`，`context_before/after` 从原文推导 |
| `vocabulary[i]` | `vocabulary` | `content = word_or_phrase`，`sort_order = index` |
| `grammar_notes[i]` | `grammar_note` | `content = title + "\n" + explanation + "\n" + example_sentence`，`sort_order = index` |

**映射时的通用规则：**

1. 所有映射出的 `ArticleSegment` 必须设置 `ai_generated = True`、`teacher_confirmed = False`。
2. `lesson_brief_draft` 不映射为 segment——它是聚合文本，仅用于简报展示。
3. `paragraph_ref` 用于将 segment 关联到对应段落（前端可按 `paragraph_ref` 分组展示）。
4. 段落切分的 `teacher_confirmed=False` 意味着老师可能调整切分边界——后端写入 segment 前应先让老师确认。

---

## 3. 所有输出为何必须 `teacher_confirmed = False`

### 3.1 设计原则（产品设计文档 §4）

> AI 不替老师选择教材或决定课堂教学内容。AI 生成内容必须可由老师修改或拒绝。

### 3.2 实现约束

`ArticleAssistant` 层强制执行此约束：

- **所有子模型的 `teacher_confirmed` 默认值均为 `False`**。`_build_result()` 在构建每个 `KeySentenceCandidate`、`VocabularyCandidate`、`GrammarNote`、`LessonBriefDraft` 和 `ParagraphInfo` 时，硬编码 `teacher_confirmed=False`，不存在将其设为 `True` 的代码路径。
- **`global_pending_confirmation` 恒为 `True`**。`_build_result()` 在构建 `ArticleAnalysisResult` 时硬编码 `global_pending_confirmation=True`。此字段非可选——任何读取方均可通过检查此字段判断整个结果是否仍为待确认草稿。
- **后端写入 ArticleSegment 时，必须检查 `teacher_confirmed` 标记**。任何写入数据库的代码路径都不得跳过此检查。

### 3.3 老师确认工作流

```
老师粘贴文章 → analyze() → 展示草稿（全部 teacher_confirmed=false）
                                ↓
                          老师编辑/勾选/删除
                                ↓
                  PUT /articles/{id}/segments（只提交 teacher_confirmed=true 的项）
                                ↓
                          写入正式 ArticleSegment
```

老师确认哪些、拒绝哪些由前端 UI 决定；后端只应接受 `teacher_confirmed = true` 的 segment。

---

## 4. 建议未来后端 API

### 4.1 端点

```
POST /api/v1/teaching/articles/{article_id}/analysis
```

**角色**：`teacher`（仅限自己班级的文章）。

### 4.2 请求

```json
{
  "grade_label": "八年级",
  "lesson_objectives": "掌握一般过去时"
}
```

`body` 不在此请求中传递——后端从 `article_id` 对应的 Article 记录中读取 `body` 字段。`grade_label` 与 `lesson_objectives` 均为可选。

### 4.3 成功响应（200）

```json
{
  "article_id": "a001-0001-0001-0000",
  "status": "draft",
  "paragraphs": [
    {
      "index": 1,
      "text": "Last week I went to the theatre.",
      "teacher_confirmed": false
    }
  ],
  "key_sentences": [
    {
      "index": 1,
      "text": "Last week I went to the theatre.",
      "paragraph_ref": 1,
      "reason": "含过去时态，是本课核心语法结构",
      "teacher_confirmed": false
    }
  ],
  "vocabulary": [
    {
      "index": 1,
      "word_or_phrase": "theatre",
      "part_of_speech": "noun",
      "definition_hint": "剧院；英式拼写 theatre（美式 theater）",
      "paragraph_ref": 1,
      "teacher_confirmed": false
    }
  ],
  "grammar_notes": [
    {
      "index": 1,
      "title": "一般过去时",
      "explanation": "描述过去发生的事情，动词用过去式。",
      "example_sentence": "Last week I went to the theatre.",
      "paragraph_ref": 1,
      "teacher_confirmed": false
    }
  ],
  "lesson_brief_draft": {
    "summary": "本节课学习了英语文章...",
    "key_vocabulary_review": ["theatre", "angrily"],
    "key_sentences_review": ["Last week I went to the theatre."],
    "parent_draft": "尊敬的家长：您好！本周英语课...",
    "teacher_confirmed": false
  },
  "global_pending_confirmation": true,
  "generated_at": "2026-07-26T10:00:00Z"
}
```

### 4.4 无模型配置错误响应（503）

```json
{
  "error": "AI_MODEL_NOT_CONFIGURED",
  "message": "未检测到已激活的 AI 模型配置。请在 设置 > 模型目录 中激活一个模型后重试。在模型未配置期间，老师仍可手动编辑文章片段和教学重点。"
}
```

HTTP 503（Service Unavailable），因为这是临时可恢复状态——模型配置后即可恢复。

### 4.5 LLM 格式异常错误响应（502）

```json
{
  "error": "AI_RESPONSE_INVALID",
  "message": "AI 返回的内容不是有效的 JSON 格式：Expecting value: line 1 column 1 (char 0)。请重试或手动编辑教学重点。"
}
```

HTTP 502（Bad Gateway），因为上游 AI 返回了不可解析的响应。

### 4.6 后端实现伪代码

```python
async def post_article_analysis(article_id: str, request: AnalysisRequest):
    # 1. 鉴权：teacher，本班文章
    article = await get_article(article_id)
    check_teacher_of_class(article.class_id)

    # 2. 调用 ArticleAssistant
    from deeptutor.teaching.article_assistant import ArticleAssistant, ArticleAnalysisInput
    assistant = ArticleAssistant()
    try:
        result = await assistant.analyze(ArticleAnalysisInput(
            body=article.body,
            grade_label=request.grade_label,
            lesson_objectives=request.lesson_objectives,
        ))
    except NoModelConfiguredError:
        raise HTTPException(503, detail={...})
    except ArticleAnalysisError as e:
        raise HTTPException(502, detail={...})

    # 3. 不写入数据库——仅返回 JSON 给前端展示
    return to_response(result, article_id)
```

**注意**：此端点只返回草稿 JSON，不将任何 segment 写入数据库。老师在前端编辑并确认后，通过现有的 `PUT /articles/{article_id}/segments` 提交选中的 segment。

---

## 5. 老师确认后的写入规则

### 5.1 允许写入的条件

老师通过 `PUT /api/v1/teaching/articles/{article_id}/segments` 提交 segment 时，后端必须校验：

1. **请求中的 segment 若 `ai_generated = true`，则 `teacher_confirmed` 必须为 `true`**。不允许 `ai_generated=true, teacher_confirmed=false` 的组合写入数据库。
2. **AI 草稿中的 `lesson_brief_draft` 不写入 ArticleSegment 表**。它是聚合展示数据，不属于片段表。
3. **老师可以拒绝任意 AI 草稿项**——前端不提交即不写入。老师也可以完全手工创建 segment（`ai_generated=false`），此时 `teacher_confirmed` 由前端直接设为 `true`。

### 5.2 字段写入对照

| ArticleAnalysisResult 子项 | 写入 ArticleSegment 的字段 |
| --- | --- |
| `ParagraphInfo` → `segment_type = "paragraph"` | `content = text`，`sort_order = index`，`ai_generated = true`，`teacher_confirmed = true` |
| `KeySentenceCandidate` → `segment_type = "key_sentence"` | `content = text`，`sort_order = index`，`ai_generated = true`，`teacher_confirmed = true` |
| `VocabularyCandidate` → `segment_type = "vocabulary"` | `content = word_or_phrase`，`sort_order = index`，`ai_generated = true`，`teacher_confirmed = true` |
| `GrammarNote` → `segment_type = "grammar_note"` | `content = title + "\n" + explanation + "\n" + example_sentence`，`sort_order = index`，`ai_generated = true`，`teacher_confirmed = true` |
| `LessonBriefDraft` | **不写入 segment 表**——老师编辑后存入简报专用存储 |

### 5.3 安全约束

1. **不暴露模型密钥**：`ArticleAssistant` 不持有 API Key；LLM 调用通过 `deeptutor.services.llm.complete` 内部解析配置。API 响应中不包含任何 `api_key` 字段。
2. **不得自动发布 AI 结果**：`analyze()` 的返回值为纯数据对象，无副作用——不写数据库、不发送通知、不更新课堂状态。只有老师通过独立 API（`PUT .../segments`）提交确认后的数据，才能写入持久存储。
3. **`global_pending_confirmation` 作为前端总开关**：前端在展示分析结果时应检查此字段；在 `true` 时，所有"确认并写入"按钮应明确标注"以下内容由 AI 生成，请逐项确认后保存"。

---

## 6. 测试覆盖

`deeptutor/teaching/tests/test_article_assistant.py` 含 30 项测试，分类如下：

| 测试类 | 数量 | 覆盖内容 |
| --- | --- | --- |
| `TestArticleAnalysisInput` | 4 | 空 body 拒绝、最简输入、完整输入、未知字段拒绝 |
| `TestParagraphSplitting` | 6 | 双换行切分、单段落、长文本降级、pending flag、序号递增 |
| `TestNoModelConfiguredError` | 3 | 错误消息中文指引、`_check_model_available` 抛出、`analyze()` 抛出 |
| `TestSuccessfulAnalysis` | 4 | 完整结构、global pending 恒 True、全部 confirmed=False、便捷函数 |
| `TestParagraphRefClamping` | 2 | 引用超出上限 clamp、引用 0 或负数 clamp |
| `TestMalformedLLMResponse` | 6 | 纯文本拒绝、code block 提取、前缀文本提取、字段缺失、类型错误、嵌套缺失 |
| `TestResultModelValidation` | 2 | 默认值、未知字段拒绝 |
| `TestBuildResult` | 2 | 空数据结果完整性、序号递增 |
| `TestNoApiKeyExposure` | 1 | 实例不持有 api_key/secret |

测试使用 mock LLM 替身，不调用真实 API。

---

## 7. 修订记录

| 日期 | 变更 |
| --- | --- |
| 2026-07-26 | 初版：ArticleAssistant 交接说明、API 建议、写入规则、安全约束 |
