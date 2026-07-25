"""教学领域（Teaching Domain）—— Delta K12 英语小班教学后端

模块：
    models             — Pydantic 数据模型（严格匹配 API 契约）
    storage            — JSON 文件持久化
    service            — 业务逻辑层（含机构角色权限）
    article_assistant  — AI 文章分析辅助（草拟关键句/词汇/语法/简报）
"""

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
    analyze_article,
)
from deeptutor.teaching.models import (
    Article,
    ArticleSegment,
    ArticleStatus,
    Class,
    ClassMinimal,
    Institution,
    InstitutionMembership,
    InstitutionRole,
    Lesson,
    LessonBrief,
    LessonStatus,
    PaginatedResponse,
    ProblemSegment,
    RecitationEvidence,
    RecitationResult,
    RecitationSuggestion,
    ReviewItem,
    ReviewStatus,
    ReviewType,
    SegmentType,
    StudentCheckStatus,
    StudentLessonSummary,
    SuggestionResponse,
    SuggestionStrategy,
)

__all__ = [
    # --- 教学领域数据模型 ---
    "Article",
    "ArticleSegment",
    "ArticleStatus",
    "Class",
    "ClassMinimal",
    "Institution",
    "InstitutionMembership",
    "InstitutionRole",
    "Lesson",
    "LessonBrief",
    "LessonStatus",
    "PaginatedResponse",
    "ProblemSegment",
    "RecitationEvidence",
    "RecitationResult",
    "RecitationSuggestion",
    "ReviewItem",
    "ReviewStatus",
    "ReviewType",
    "SegmentType",
    "StudentCheckStatus",
    "StudentLessonSummary",
    "SuggestionResponse",
    "SuggestionStrategy",
    # --- AI 文章辅助 ---
    "ArticleAnalysisError",
    "ArticleAnalysisInput",
    "ArticleAnalysisResult",
    "ArticleAssistant",
    "GrammarNote",
    "KeySentenceCandidate",
    "LessonBriefDraft",
    "NoModelConfiguredError",
    "ParagraphInfo",
    "VocabularyCandidate",
    "analyze_article",
]
