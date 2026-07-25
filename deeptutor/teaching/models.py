"""教学领域数据模型 —— Delta K12 初中英语小班，严格匹配 API 契约

契约：docs/specs/2026-07-25-delta-k12-teaching-api-contract.md

命名约定：
- 字段名与契约 JSON 字段完全一致（snake_case 自动映射）
- ID 格式：UUID v4 字符串
- 时间格式：ISO 8601 UTC 字符串
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
import uuid

from pydantic import BaseModel, ConfigDict, Field


# ═════════════════════════════════════════════════════════════════════════════
# 工具函数
# ═════════════════════════════════════════════════════════════════════════════


def _new_uuid() -> str:
    """生成 UUID v4 字符串"""
    return str(uuid.uuid4())


def _utc_now() -> str:
    """返回 ISO 8601 UTC 时间字符串"""
    return datetime.now(timezone.utc).isoformat()


# ═════════════════════════════════════════════════════════════════════════════
# 枚举（严格对应契约 §1.6–§1.12）
# ═════════════════════════════════════════════════════════════════════════════


class InstitutionRole(str, Enum):
    """机构角色（契约 §1.12）"""
    INSTITUTION_ADMIN = "institution_admin"
    TEACHER = "teacher"
    STUDENT = "student"


class RecitationResult(str, Enum):
    """抽背结果（契约 §1.6）"""
    FLUENT = "fluent"
    HESITANT = "hesitant"
    OMITTED = "omitted"
    RETRY_REQUIRED = "retry_required"


class SegmentType(str, Enum):
    """文章片段类型（契约 §1.7）"""
    PARAGRAPH = "paragraph"
    KEY_SENTENCE = "key_sentence"
    VOCABULARY = "vocabulary"
    GRAMMAR_NOTE = "grammar_note"


class LessonStatus(str, Enum):
    """课堂状态（契约 §1.8）"""
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


class ReviewStatus(str, Enum):
    """复习项目状态（契约 §1.9）"""
    PENDING = "pending"
    COMPLETED = "completed"
    RETRY = "retry"


class ReviewType(str, Enum):
    """复习类型（契约 §1.10）"""
    CLOZE = "cloze"
    RECALL = "recall"
    REORDER = "reorder"
    MIXED = "mixed"


class SuggestionStrategy(str, Enum):
    """抽背建议策略（契约 §1.11）"""
    UNCHECKED_FIRST = "unchecked_first"
    RETRY_FIRST = "retry_first"
    RANDOM = "random"


class ArticleStatus(str, Enum):
    """文章确认状态"""
    DRAFT = "draft"
    CONFIRMED = "confirmed"


# ═════════════════════════════════════════════════════════════════════════════
# 数据模型（严格对应契约 §2）
# ═════════════════════════════════════════════════════════════════════════════


class Institution(BaseModel):
    """机构（契约 §2.1）—— 无 owner_id，成员关系由 InstitutionMembership 管理"""

    model_config = ConfigDict(extra="ignore")

    id: str = Field(default_factory=_new_uuid)
    name: str
    created_at: str = Field(default_factory=_utc_now)
    updated_at: str = Field(default_factory=_utc_now)


class InstitutionMembership(BaseModel):
    """机构成员关系（契约 §2.2）—— 将全局用户绑定到机构的角色"""

    model_config = ConfigDict(extra="ignore")

    id: str = Field(default_factory=_new_uuid)
    institution_id: str
    user_id: str
    institution_role: InstitutionRole
    created_at: str = Field(default_factory=_utc_now)


class Class(BaseModel):
    """班级（契约 §2.3）"""

    model_config = ConfigDict(extra="ignore")

    id: str = Field(default_factory=_new_uuid)
    institution_id: str
    name: str
    grade_label: str = ""
    teacher_user_id: str = ""
    student_user_ids: list[str] = Field(default_factory=list)
    max_students: int = 8
    created_at: str = Field(default_factory=_utc_now)
    updated_at: str = Field(default_factory=_utc_now)


class Article(BaseModel):
    """文章单元（契约 §2.4）"""

    model_config = ConfigDict(extra="ignore")

    id: str = Field(default_factory=_new_uuid)
    institution_id: str
    class_id: str
    title: str
    body: str = ""
    source_note: str = ""
    lesson_date: str = ""
    teacher_user_id: str
    status: ArticleStatus = ArticleStatus.DRAFT
    created_at: str = Field(default_factory=_utc_now)
    updated_at: str = Field(default_factory=_utc_now)


class ArticleSegment(BaseModel):
    """文章片段（契约 §2.5）"""

    model_config = ConfigDict(extra="ignore")

    id: str = Field(default_factory=_new_uuid)
    article_id: str
    segment_type: SegmentType = SegmentType.PARAGRAPH
    content: str
    context_before: str | None = None
    context_after: str | None = None
    sort_order: int = 0
    ai_generated: bool = False
    teacher_confirmed: bool = False
    created_at: str = Field(default_factory=_utc_now)
    updated_at: str = Field(default_factory=_utc_now)


class Lesson(BaseModel):
    """课堂（契约 §2.6）"""

    model_config = ConfigDict(extra="ignore")

    id: str = Field(default_factory=_new_uuid)
    institution_id: str
    class_id: str
    article_id: str
    teacher_user_id: str
    lesson_date: str = ""
    status: LessonStatus = LessonStatus.IN_PROGRESS
    started_at: str | None = None
    ended_at: str | None = None
    created_at: str = Field(default_factory=_utc_now)
    updated_at: str = Field(default_factory=_utc_now)


class RecitationEvidence(BaseModel):
    """抽背证据（契约 §2.7）"""

    model_config = ConfigDict(extra="ignore")

    id: str = Field(default_factory=_new_uuid)
    institution_id: str
    lesson_id: str
    student_user_id: str
    segment_id: str
    result: RecitationResult
    teacher_note: str | None = None
    recorded_at: str = Field(default_factory=_utc_now)


class ReviewItem(BaseModel):
    """复习项目（契约 §2.8）"""

    model_config = ConfigDict(extra="ignore")

    id: str = Field(default_factory=_new_uuid)
    institution_id: str
    student_user_id: str
    segment_id: str
    evidence_id: str
    review_type: ReviewType = ReviewType.RECALL
    status: ReviewStatus = ReviewStatus.PENDING
    due_date: str = ""
    completed_at: str | None = None
    created_at: str = Field(default_factory=_utc_now)
    updated_at: str = Field(default_factory=_utc_now)


# ═════════════════════════════════════════════════════════════════════════════
# 分页响应
# ═════════════════════════════════════════════════════════════════════════════


class PaginatedResponse(BaseModel):
    """分页列表响应包装（契约 §1.3）"""

    items: list
    total: int
    page: int
    page_size: int


# ═════════════════════════════════════════════════════════════════════════════
# 聚合/只读模型（契约 §2.9–§2.11）
# ═════════════════════════════════════════════════════════════════════════════


class StudentCheckStatus(BaseModel):
    """课堂学生检查状态（契约 §2.9）"""

    student_user_id: str
    student_name: str
    checked_count: int
    total_segments: int
    last_result: str | None = None
    needs_retry: bool = False


class ProblemSegment(BaseModel):
    """问题段落（契约 §2.10 top_problem_segments）"""

    segment_id: str
    content: str
    retry_count: int


class StudentLessonSummary(BaseModel):
    """每生课堂概况（契约 §2.10 student_summaries）"""

    student_user_id: str
    student_name: str
    evidences_recorded: int
    pending_review_count: int
    retry_review_count: int


class LessonBrief(BaseModel):
    """课后简报（契约 §2.10，只读聚合）"""

    lesson_id: str
    class_id: str
    article_title: str
    lesson_date: str
    checked_student_count: int
    unchecked_student_ids: list[str]
    total_evidences: int
    result_distribution: dict[str, int] = Field(default_factory=dict)
    top_problem_segments: list[ProblemSegment] = Field(default_factory=list)
    student_summaries: list[StudentLessonSummary] = Field(default_factory=list)
    parent_draft: str = ""
    generated_at: str = Field(default_factory=_utc_now)


class ClassMinimal(BaseModel):
    """班级最小信息（契约 §2.11，学生视角）"""

    id: str
    institution_id: str
    name: str
    grade_label: str
    teacher_name: str
    my_role: str = "student"
    created_at: str = ""


class RecitationSuggestion(BaseModel):
    """抽背建议（契约 §3.9）"""

    student_user_id: str
    student_name: str
    segment_id: str
    segment_content: str
    segment_type: str
    reason: str


class SuggestionResponse(BaseModel):
    """抽背建议响应（契约 §3.9）"""

    suggestions: list[RecitationSuggestion]
    strategy: str
    total_remaining: int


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
