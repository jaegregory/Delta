"""教学领域（Teaching Domain）—— Delta K12 英语小班教学后端

模块：
    models   — Pydantic 数据模型（严格匹配 API 契约）
    storage  — JSON 文件持久化
    service  — 业务逻辑层（含机构角色权限）
"""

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
]
