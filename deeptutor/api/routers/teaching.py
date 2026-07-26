"""教学领域 API Router —— 严格匹配 Delta K12 教学 API 契约（31 端点）

契约：docs/specs/2026-07-25-delta-k12-teaching-api-contract.md
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response

from deeptutor.api.routers.auth import require_admin, require_auth
from deeptutor.multi_user.context import get_current_user
from deeptutor.teaching.article_assistant import (
    ArticleAnalysisError,
    NoModelConfiguredError,
    analyze_article,
)
from deeptutor.teaching.models import InstitutionRole, RecitationResult
from deeptutor.teaching.service import TeachingService

from pydantic import BaseModel, Field

router = APIRouter()


def get_teaching_service() -> TeachingService:
    return TeachingService()


# ── 请求体模型 ──────────────────────────────────────────────────────────────


class CreateInstitutionRequest(BaseModel):
    name: str


class UpdateInstitutionRequest(BaseModel):
    name: str


class AddMemberRequest(BaseModel):
    user_id: str
    institution_role: str  # institution_admin | teacher | student


class CreateClassRequest(BaseModel):
    name: str
    grade_label: str = ""
    teacher_user_id: str | None = None  # institution_admin 可指定；teacher 不可传


class UpdateClassRequest(BaseModel):
    name: str | None = None
    grade_label: str | None = None


class AddStudentRequest(BaseModel):
    user_id: str


class CreateArticleRequest(BaseModel):
    title: str
    body: str = ""
    source_note: str = ""
    lesson_date: str = ""


class UpdateArticleRequest(BaseModel):
    title: str | None = None
    body: str | None = None
    source_note: str | None = None
    status: str | None = None  # draft | confirmed


class ArticleAnalysisRequest(BaseModel):
    """文章 AI 分析的可选教学上下文。正文从已保存文章读取。"""

    grade_label: str | None = None
    lesson_objectives: str | None = None


class BatchSegmentsRequest(BaseModel):
    segments: list[dict] = Field(default_factory=list)


class CreateLessonRequest(BaseModel):
    lesson_date: str = ""


class UpdateLessonRequest(BaseModel):
    status: str  # "completed"


class RecordEvidenceRequest(BaseModel):
    student_user_id: str
    segment_id: str
    result: str  # fluent | hesitant | omitted | retry_required
    teacher_note: str | None = None


class CompleteReviewRequest(BaseModel):
    status: str  # "completed"


# ── 工具 ────────────────────────────────────────────────────────────────────

def _handle_error(e: Exception) -> HTTPException:
    msg = str(e)
    if "NOT_FOUND" in msg:
        return HTTPException(404, detail={"error": "NOT_FOUND", "message": msg})
    if "FORBIDDEN" in msg or "NOT_CLASS_MEMBER" in msg or "NOT_INSTITUTION" in msg:
        return HTTPException(403, detail={"error": msg.split(":")[0] if ":" not in msg else msg.split(":")[0], "message": msg.split(":", 1)[1] if ":" in msg else msg})
    if "MEMBERSHIP_ALREADY_EXISTS" in msg:
        return HTTPException(409, detail={"error": "MEMBERSHIP_ALREADY_EXISTS", "message": msg.split(":", 1)[1] if ":" in msg else msg})
    if "MEMBER_IS_SOLE_TEACHER" in msg:
        return HTTPException(409, detail={"error": "MEMBER_IS_SOLE_TEACHER", "message": msg.split(":", 1)[1] if ":" in msg else msg})
    if "CLASS_FULL" in msg:
        return HTTPException(409, detail={"error": "CLASS_FULL", "message": msg})
    if "ARTICLE_NOT_CONFIRMED" in msg:
        return HTTPException(409, detail={"error": "ARTICLE_NOT_CONFIRMED", "message": msg})
    if "LESSON_ALREADY_ACTIVE" in msg:
        return HTTPException(409, detail={"error": "LESSON_ALREADY_ACTIVE", "message": msg})
    if "INVALID_STATUS_TRANSITION" in msg:
        return HTTPException(422, detail={"error": "INVALID_STATUS_TRANSITION", "message": msg})
    if "VALIDATION_ERROR" in msg:
        return HTTPException(400, detail={"error": "VALIDATION_ERROR", "message": msg.split(":", 1)[1] if ":" in msg else msg})
    if "PermissionError" in type(e).__name__:
        return HTTPException(403, detail={"error": "FORBIDDEN", "message": msg})
    return HTTPException(400, detail={"error": "VALIDATION_ERROR", "message": msg})


def _paginated_response(result) -> dict:
    """将 PaginatedResponse 转为可 JSON 序列化的 dict"""
    if hasattr(result, "model_dump"):
        return result.model_dump(mode="json")
    # result is already a PaginatedResponse with items as list of dicts/models
    items_raw = result.items
    items_out = []
    for item in items_raw:
        if hasattr(item, "model_dump"):
            items_out.append(item.model_dump(mode="json"))
        else:
            items_out.append(item)
    return {
        "items": items_out,
        "total": result.total,
        "page": result.page,
        "page_size": result.page_size,
    }


# ═════════════════════════════════════════════════════════════════════════════
# §3.0 机构 Bootstrap（platform_admin 专属）
# ═════════════════════════════════════════════════════════════════════════════


@router.post("/institutions", status_code=201)
async def create_institution(
    body: CreateInstitutionRequest,
    svc: TeachingService = Depends(get_teaching_service),
    _admin=Depends(require_admin),
):
    """platform_admin 创建机构，自动成为 institution_admin"""
    user = get_current_user()
    try:
        inst = svc.create_institution(name=body.name, platform_admin_user_id=user.id)
        return inst.model_dump(mode="json")
    except Exception as e:
        raise _handle_error(e) from e


@router.get("/me/context")
async def get_my_teaching_context(
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """返回当前用户的机构成员关系和可见班级摘要。"""
    user = get_current_user()
    try:
        return svc.get_user_teaching_context(user.id)
    except Exception as e:
        raise _handle_error(e) from e


# ═════════════════════════════════════════════════════════════════════════════
# §3.1 机构与成员管理
# ═════════════════════════════════════════════════════════════════════════════


@router.get("/institutions/{institution_id}")
async def get_institution(
    institution_id: str,
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """任何机构成员可查看机构信息"""
    user = get_current_user()
    try:
        inst = svc.get_institution(institution_id, user.id)
        return inst.model_dump(mode="json")
    except Exception as e:
        raise _handle_error(e) from e


@router.put("/institutions/{institution_id}")
async def update_institution(
    institution_id: str,
    body: UpdateInstitutionRequest,
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """institution_admin 更新机构名称"""
    user = get_current_user()
    try:
        inst = svc.update_institution(institution_id, body.name, user.id)
        return inst.model_dump(mode="json")
    except Exception as e:
        raise _handle_error(e) from e


@router.post("/institutions/{institution_id}/members", status_code=201)
async def add_member(
    institution_id: str,
    body: AddMemberRequest,
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """institution_admin 向机构添加成员"""
    user = get_current_user()
    try:
        role = InstitutionRole(body.institution_role)
    except ValueError:
        raise HTTPException(400, detail={"error": "VALIDATION_ERROR", "message": "invalid institution_role"})
    try:
        m = svc.add_member(institution_id, body.user_id, role, user.id)
        return m.model_dump(mode="json")
    except Exception as e:
        raise _handle_error(e) from e


@router.delete("/institutions/{institution_id}/members/{member_user_id}", status_code=204)
async def remove_member(
    institution_id: str,
    member_user_id: str,
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """institution_admin 移除机构成员"""
    user = get_current_user()
    try:
        svc.remove_member(institution_id, member_user_id, user.id)
        return Response(status_code=204)
    except Exception as e:
        raise _handle_error(e) from e


@router.get("/institutions/{institution_id}/members")
async def list_members(
    institution_id: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    institution_role: str | None = Query(default=None),
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """查询机构成员列表"""
    user = get_current_user()
    try:
        result = svc.list_members(
            institution_id, user.id,
            institution_role=institution_role, page=page, page_size=page_size,
        )
        return _paginated_response(result)
    except Exception as e:
        raise _handle_error(e) from e


# ═════════════════════════════════════════════════════════════════════════════
# §3.2 班级
# ═════════════════════════════════════════════════════════════════════════════


@router.post("/institutions/{institution_id}/classes", status_code=201)
async def create_class(
    institution_id: str,
    body: CreateClassRequest,
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """创建班级"""
    user = get_current_user()
    try:
        # teacher 不可传 teacher_user_id（契约 §3.2）
        cls = svc.create_class(
            institution_id, body.name, user.id,
            grade_label=body.grade_label,
            teacher_user_id=body.teacher_user_id,
        )
        return cls.model_dump(mode="json")
    except Exception as e:
        raise _handle_error(e) from e


@router.get("/institutions/{institution_id}/classes")
async def list_classes(
    institution_id: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """列出机构班级"""
    user = get_current_user()
    try:
        result = svc.list_classes(institution_id, user.id, page=page, page_size=page_size)
        return _paginated_response(result)
    except Exception as e:
        raise _handle_error(e) from e


@router.get("/classes/{class_id}")
async def get_class(
    class_id: str,
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """班级详情（institution_admin / teacher）"""
    user = get_current_user()
    try:
        cls = svc.get_class(class_id, user.id)
        return cls.model_dump(mode="json")
    except Exception as e:
        raise _handle_error(e) from e


@router.get("/classes/{class_id}/me")
async def get_my_class(
    class_id: str,
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """学生视角的班级最小信息"""
    user = get_current_user()
    try:
        info = svc.get_class_for_student(class_id, user.id)
        return info
    except Exception as e:
        raise _handle_error(e) from e


@router.put("/classes/{class_id}")
async def update_class(
    class_id: str,
    body: UpdateClassRequest,
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """更新班级名称/年级"""
    user = get_current_user()
    try:
        cls = svc.update_class(
            class_id, user.id,
            name=body.name, grade_label=body.grade_label,
        )
        return cls.model_dump(mode="json")
    except Exception as e:
        raise _handle_error(e) from e


@router.post("/classes/{class_id}/students")
async def add_student(
    class_id: str,
    body: AddStudentRequest,
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """添加学生到班级"""
    user = get_current_user()
    try:
        cls = svc.add_student_to_class(class_id, body.user_id, user.id)
        return cls.model_dump(mode="json")
    except Exception as e:
        raise _handle_error(e) from e


@router.delete("/classes/{class_id}/students/{student_user_id}")
async def remove_student(
    class_id: str,
    student_user_id: str,
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """从班级移除学生"""
    user = get_current_user()
    try:
        cls = svc.remove_student_from_class(class_id, student_user_id, user.id)
        return cls.model_dump(mode="json")
    except Exception as e:
        raise _handle_error(e) from e


# ═════════════════════════════════════════════════════════════════════════════
# §3.3 文章单元
# ═════════════════════════════════════════════════════════════════════════════


@router.post("/classes/{class_id}/articles", status_code=201)
async def create_article(
    class_id: str,
    body: CreateArticleRequest,
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """teacher 创建文章"""
    user = get_current_user()
    try:
        article = svc.create_article(
            class_id, body.title, body.body, user.id,
            source_note=body.source_note, lesson_date=body.lesson_date,
        )
        return article.model_dump(mode="json")
    except Exception as e:
        raise _handle_error(e) from e


@router.get("/classes/{class_id}/articles")
async def list_articles(
    class_id: str,
    status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """列出班级文章（不返回 body 全文）"""
    user = get_current_user()
    try:
        result = svc.list_articles(
            class_id, user.id, status=status, page=page, page_size=page_size,
        )
        return _paginated_response(result)
    except Exception as e:
        raise _handle_error(e) from e


@router.get("/articles/{article_id}")
async def get_article(
    article_id: str,
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """文章详情（含教学片段）"""
    user = get_current_user()
    try:
        article_data = svc.get_article(article_id, user.id)
        return article_data
    except Exception as e:
        raise _handle_error(e) from e


@router.post("/articles/{article_id}/analysis")
async def analyze_article_draft(
    article_id: str,
    body: ArticleAnalysisRequest,
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """为任课教师生成文章教学草稿；结果只返回给前端，不写入正式课堂记录。"""
    user = get_current_user()
    try:
        article_data = svc.get_article(article_id, user.id)
        if article_data["teacher_user_id"] != user.id:
            raise PermissionError("FORBIDDEN")

        result = await analyze_article(
            body=article_data["body"],
            grade_label=body.grade_label,
            lesson_objectives=body.lesson_objectives,
        )
        return {
            "article_id": article_id,
            "status": article_data["status"],
            **result.model_dump(mode="json"),
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
    except NoModelConfiguredError as e:
        raise HTTPException(
            503,
            detail={"error": "AI_MODEL_NOT_CONFIGURED", "message": str(e)},
        ) from e
    except ArticleAnalysisError as e:
        raise HTTPException(
            502,
            detail={"error": "AI_RESPONSE_INVALID", "message": str(e)},
        ) from e
    except Exception as e:
        raise _handle_error(e) from e


@router.put("/articles/{article_id}")
async def update_article(
    article_id: str,
    body: UpdateArticleRequest,
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """teacher 编辑文章"""
    user = get_current_user()
    try:
        updates = {k: v for k, v in body.model_dump(exclude_none=True).items()}
        article = svc.update_article(article_id, user.id, **updates)
        return article.model_dump(mode="json")
    except Exception as e:
        raise _handle_error(e) from e


@router.put("/articles/{article_id}/segments")
async def update_segments(
    article_id: str,
    body: BatchSegmentsRequest,
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """批量替换文章片段"""
    user = get_current_user()
    try:
        result = svc.update_segments(article_id, user.id, body.segments)
        return result
    except Exception as e:
        raise _handle_error(e) from e


# ═════════════════════════════════════════════════════════════════════════════
# §3.5 课堂
# ═════════════════════════════════════════════════════════════════════════════


@router.post("/articles/{article_id}/lessons", status_code=201)
async def create_lesson(
    article_id: str,
    body: CreateLessonRequest,
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """teacher 启动课堂"""
    user = get_current_user()
    try:
        lesson = svc.create_lesson(article_id, user.id, lesson_date=body.lesson_date)
        return lesson.model_dump(mode="json")
    except Exception as e:
        raise _handle_error(e) from e


@router.get("/lessons/{lesson_id}")
async def get_lesson(
    lesson_id: str,
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """课堂详情"""
    user = get_current_user()
    try:
        lesson = svc.get_lesson(lesson_id, user.id)
        return lesson.model_dump(mode="json")
    except Exception as e:
        raise _handle_error(e) from e


@router.put("/lessons/{lesson_id}")
async def update_lesson(
    lesson_id: str,
    body: UpdateLessonRequest,
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """结束课堂"""
    user = get_current_user()
    try:
        if body.status == "completed":
            lesson = svc.end_lesson(lesson_id, user.id)
        else:
            raise HTTPException(400, detail={"error": "VALIDATION_ERROR", "message": "status must be 'completed'"})
        return lesson.model_dump(mode="json")
    except Exception as e:
        raise _handle_error(e) from e


@router.get("/classes/{class_id}/lessons")
async def list_class_lessons(
    class_id: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """班级课堂列表"""
    user = get_current_user()
    try:
        result = svc.list_class_lessons(class_id, user.id, page=page, page_size=page_size)
        return _paginated_response(result)
    except Exception as e:
        raise _handle_error(e) from e


@router.get("/lessons/{lesson_id}/status")
async def get_lesson_status(
    lesson_id: str,
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """课堂控制台学生检查状态（仅 teacher）"""
    user = get_current_user()
    try:
        result = svc.get_lesson_status(lesson_id, user.id)
        return result
    except Exception as e:
        raise _handle_error(e) from e


# ═════════════════════════════════════════════════════════════════════════════
# §3.6 抽背证据
# ═════════════════════════════════════════════════════════════════════════════


@router.post("/lessons/{lesson_id}/evidences", status_code=201)
async def record_evidence(
    lesson_id: str,
    body: RecordEvidenceRequest,
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """记录一次当面抽背结果"""
    user = get_current_user()
    try:
        ev = svc.record_evidence(
            lesson_id, body.student_user_id, body.segment_id,
            body.result, user.id, teacher_note=body.teacher_note,
        )
        return ev.model_dump(mode="json")
    except Exception as e:
        raise _handle_error(e) from e


@router.get("/lessons/{lesson_id}/evidences")
async def list_evidences(
    lesson_id: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    student_user_id: str | None = Query(default=None),
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """列出课堂抽背证据"""
    user = get_current_user()
    try:
        result = svc.list_evidences(
            lesson_id, user.id,
            student_user_id=student_user_id, page=page, page_size=page_size,
        )
        return _paginated_response(result)
    except Exception as e:
        raise _handle_error(e) from e


@router.get("/evidences/{evidence_id}")
async def get_evidence(
    evidence_id: str,
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """单条证据详情"""
    user = get_current_user()
    try:
        ev = svc.get_evidence(evidence_id, user.id)
        return ev.model_dump(mode="json")
    except Exception as e:
        raise _handle_error(e) from e


# ═════════════════════════════════════════════════════════════════════════════
# §3.7 复习项目
# ═════════════════════════════════════════════════════════════════════════════


@router.get("/students/me/reviews")
async def my_reviews(
    status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """学生获取自己的复习任务"""
    user = get_current_user()
    try:
        result = svc.get_student_reviews(
            user.id, status=status, page=page, page_size=page_size,
        )
        return _paginated_response(result)
    except Exception as e:
        raise _handle_error(e) from e


@router.get("/classes/{class_id}/reviews")
async def class_reviews(
    class_id: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """teacher 查看班级全部复习项目"""
    user = get_current_user()
    try:
        result = svc.get_class_reviews(class_id, user.id, page=page, page_size=page_size)
        return _paginated_response(result)
    except Exception as e:
        raise _handle_error(e) from e


@router.put("/reviews/{review_id}")
async def complete_review(
    review_id: str,
    body: CompleteReviewRequest,
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """学生提交复习完成"""
    user = get_current_user()
    try:
        if body.status != "completed":
            raise HTTPException(400, detail={"error": "VALIDATION_ERROR", "message": "status must be 'completed'"})
        ri = svc.complete_review(review_id, user.id)
        return ri.model_dump(mode="json")
    except Exception as e:
        raise _handle_error(e) from e


# ═════════════════════════════════════════════════════════════════════════════
# §3.8 课后简报
# ═════════════════════════════════════════════════════════════════════════════


@router.get("/lessons/{lesson_id}/brief")
async def lesson_brief(
    lesson_id: str,
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """课后简报（仅 teacher）"""
    user = get_current_user()
    try:
        brief = svc.get_lesson_brief(lesson_id, user.id)
        return brief
    except Exception as e:
        raise _handle_error(e) from e


# ═════════════════════════════════════════════════════════════════════════════
# §3.9 抽背建议
# ═════════════════════════════════════════════════════════════════════════════


@router.get("/lessons/{lesson_id}/suggestions")
async def lesson_suggestions(
    lesson_id: str,
    strategy: str = Query(default="unchecked_first"),
    svc: TeachingService = Depends(get_teaching_service),
    _auth=Depends(require_auth),
):
    """抽背建议（仅 teacher）"""
    user = get_current_user()
    try:
        result = svc.get_suggestions(lesson_id, user.id, strategy=strategy)
        return result
    except Exception as e:
        raise _handle_error(e) from e
