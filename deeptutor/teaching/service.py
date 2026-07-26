"""教学领域业务逻辑层 —— 机构角色权限 + CRUD + 抽背→复习闭环

权限模型（契约 §4）：
- platform_admin (role=="admin"): 创建机构
- institution_admin: 管理成员、班级
- teacher: 管理自己班级的文章、课堂、抽背证据
- student: 查看自己的文章、复习任务

隔离规则（契约 §4.3）：
- 所有数据按 institution_id 隔离
- 学生无法读取其他学生的数据
- institution_admin 不读取 body / teacher_note
"""

from __future__ import annotations

from datetime import datetime, timezone
import uuid
from typing import Any

from .models import (
    Article,
    ArticleSegment,
    ArticleStatus,
    Class,
    Institution,
    InstitutionMembership,
    InstitutionRole,
    Lesson,
    LessonBrief,
    LessonStatus,
    PaginatedResponse,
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
)
from .storage import TeachingStore


def _uid() -> str:
    return str(uuid.uuid4())


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _paginate(items: list, page: int, page_size: int) -> PaginatedResponse:
    total = len(items)
    start = (page - 1) * page_size
    end = start + page_size
    return PaginatedResponse(
        items=items[start:end],
        total=total,
        page=page,
        page_size=page_size,
    )


class TeachingService:
    """教学领域业务逻辑"""

    def __init__(self, store: TeachingStore | None = None) -> None:
        self._store = store or TeachingStore()

    # ── 权限检查 ──────────────────────────────────────────────────────────

    def _require_membership(
        self, institution_id: str, user_id: str
    ) -> InstitutionMembership:
        m = self._store.get_membership(institution_id, user_id)
        if m is None:
            raise PermissionError("NOT_INSTITUTION_MEMBER")
        return m

    def _require_role(
        self, institution_id: str, user_id: str, *roles: InstitutionRole
    ) -> InstitutionMembership:
        m = self._require_membership(institution_id, user_id)
        if m.institution_role not in roles:
            raise PermissionError("FORBIDDEN")
        return m

    def _check_class_access(self, class_id: str, user_id: str) -> Class:
        """验证 user 有权限操作该班级：teacher 本人 或 institution_admin"""
        cls = self._store.load_class(class_id)
        if cls is None:
            raise ValueError("NOT_FOUND")
        if cls.teacher_user_id == user_id:
            return cls
        # institution_admin 也可操作本机构任意班级
        m = self._store.get_membership(cls.institution_id, user_id)
        if m and m.institution_role == InstitutionRole.INSTITUTION_ADMIN:
            return cls
        raise PermissionError("FORBIDDEN")
        return cls  # unreachable but satisfies type checker

    def _check_class_ownership(self, class_id: str, teacher_user_id: str) -> Class:
        cls = self._store.load_class(class_id)
        if cls is None:
            raise ValueError("NOT_FOUND")
        if cls.teacher_user_id != teacher_user_id:
            # institution_admin can also act on any class
            m = self._store.get_membership(cls.institution_id, teacher_user_id)
            if m and m.institution_role == InstitutionRole.INSTITUTION_ADMIN:
                return cls
            raise PermissionError("FORBIDDEN")
        return cls

    # ── Institution ────────────────────────────────────────────────────────

    def create_institution(
        self, name: str, platform_admin_user_id: str
    ) -> Institution:
        """platform_admin 创建机构，自动将自己设为 institution_admin 成员"""
        inst = Institution(id=_uid(), name=name)
        now = _now()
        inst.created_at = now
        inst.updated_at = now
        self._store.save_institution(inst)

        # 自动添加创建者为 institution_admin
        membership = InstitutionMembership(
            id=_uid(),
            institution_id=inst.id,
            user_id=platform_admin_user_id,
            institution_role=InstitutionRole.INSTITUTION_ADMIN,
            created_at=now,
        )
        self._store.save_membership(membership)
        return inst

    def get_institution(self, institution_id: str, user_id: str) -> Institution:
        """任何机构成员可读"""
        self._require_membership(institution_id, user_id)
        inst = self._store.load_institution(institution_id)
        if inst is None:
            raise ValueError("NOT_FOUND")
        return inst

    def update_institution(
        self, institution_id: str, name: str, user_id: str
    ) -> Institution:
        """仅 institution_admin 可更新"""
        self._require_role(institution_id, user_id, InstitutionRole.INSTITUTION_ADMIN)
        inst = self._store.load_institution(institution_id)
        if inst is None:
            raise ValueError("NOT_FOUND")
        inst.name = name
        inst.updated_at = _now()
        self._store.save_institution(inst)
        return inst

    # ── InstitutionMembership ──────────────────────────────────────────────

    def add_member(
        self,
        institution_id: str,
        user_id: str,
        institution_role: InstitutionRole,
        actor_user_id: str,
    ) -> InstitutionMembership:
        """institution_admin 添加机构成员"""
        self._require_role(institution_id, actor_user_id, InstitutionRole.INSTITUTION_ADMIN)
        if self._store.membership_exists(institution_id, user_id):
            existing = self._store.get_membership(institution_id, user_id)
            raise ValueError(
                f"MEMBERSHIP_ALREADY_EXISTS:该用户已是本机构成员（角色: {existing.institution_role.value}）"
            )
        m = InstitutionMembership(
            id=_uid(),
            institution_id=institution_id,
            user_id=user_id,
            institution_role=institution_role,
            created_at=_now(),
        )
        self._store.save_membership(m)
        return m

    def remove_member(
        self, institution_id: str, user_id: str, actor_user_id: str
    ) -> None:
        """institution_admin 移除成员。若该成员是某班级唯一老师则拒绝。"""
        self._require_role(institution_id, actor_user_id, InstitutionRole.INSTITUTION_ADMIN)
        if not self._store.membership_exists(institution_id, user_id):
            raise ValueError("NOT_FOUND")

        # 检查是否是某班级的唯一老师
        m = self._store.get_membership(institution_id, user_id)
        if m and m.institution_role == InstitutionRole.TEACHER:
            sole_classes = []
            for cls in self._store.list_classes(institution_id):
                if cls.teacher_user_id == user_id:
                    sole_classes.append(cls.name)
            if sole_classes:
                raise ValueError(
                    f"MEMBER_IS_SOLE_TEACHER:该教师是班级「{sole_classes[0]}」的唯一任课老师，请先转移或解散班级"
                )

        self._store.delete_membership(institution_id, user_id)

    def list_members(
        self, institution_id: str, user_id: str, *,
        institution_role: str | None = None,
        page: int = 1, page_size: int = 50,
    ) -> PaginatedResponse:
        """查询机构成员列表。teacher 可只读查看。"""
        self._require_role(
            institution_id, user_id,
            InstitutionRole.INSTITUTION_ADMIN, InstitutionRole.TEACHER,
        )
        members = self._store.list_memberships(institution_id)
        if institution_role is not None:
            members = [m for m in members if m.institution_role.value == institution_role]

        def _member_dict(m: InstitutionMembership) -> dict:
            return {
                "id": m.id,
                "institution_id": m.institution_id,
                "user_id": m.user_id,
                "user_name": f"User_{m.user_id[:8]}",  # teacher 只能看到基本信息
                "institution_role": m.institution_role.value,
                "created_at": m.created_at,
            }

        return _paginate([_member_dict(m) for m in members], page, page_size)

    # ── Class ──────────────────────────────────────────────────────────────

    def create_class(
        self,
        institution_id: str,
        name: str,
        actor_user_id: str,
        *,
        grade_label: str = "",
        teacher_user_id: str | None = None,
    ) -> Class:
        """创建班级。institution_admin 可指定 teacher；teacher 自动绑定自己。"""
        membership = self._require_role(
            institution_id, actor_user_id,
            InstitutionRole.INSTITUTION_ADMIN, InstitutionRole.TEACHER,
        )

        if membership.institution_role == InstitutionRole.TEACHER:
            # teacher 只能为自己创建班级
            teacher_user_id = actor_user_id
        else:
            # institution_admin 必须指定 teacher_user_id，且该 user 必须是本机构 teacher
            if teacher_user_id is None:
                raise ValueError("VALIDATION_ERROR:teacher_user_id is required")
            teacher_mem = self._store.get_membership(institution_id, teacher_user_id)
            if teacher_mem is None or teacher_mem.institution_role not in (
                InstitutionRole.TEACHER, InstitutionRole.INSTITUTION_ADMIN,
            ):
                raise PermissionError("NOT_INSTITUTION_TEACHER")

        now = _now()
        cls = Class(
            id=_uid(),
            institution_id=institution_id,
            name=name,
            grade_label=grade_label,
            teacher_user_id=teacher_user_id or "",
            created_at=now,
            updated_at=now,
        )
        self._store.save_class(cls)
        return cls

    def get_class(self, class_id: str, user_id: str) -> Class:
        """班级详情（institution_admin / teacher / 本班学生）"""
        cls = self._store.load_class(class_id)
        if cls is None:
            raise ValueError("NOT_FOUND")
        # student can only access via /classes/{id}/me
        m = self._store.get_membership(cls.institution_id, user_id)
        if m is None:
            raise PermissionError("FORBIDDEN")
        if m.institution_role == InstitutionRole.STUDENT:
            if user_id not in cls.student_user_ids:
                raise PermissionError("NOT_CLASS_MEMBER")
        return cls

    def get_class_for_student(self, class_id: str, student_user_id: str) -> dict:
        """学生视角的班级最小信息（契约 §2.11）"""
        cls = self._store.load_class(class_id)
        if cls is None:
            raise ValueError("NOT_FOUND")
        if student_user_id not in cls.student_user_ids:
            raise PermissionError("NOT_CLASS_MEMBER")
        teacher_name = f"Teacher_{cls.teacher_user_id[:8]}" if cls.teacher_user_id else ""
        return {
            "id": cls.id,
            "institution_id": cls.institution_id,
            "name": cls.name,
            "grade_label": cls.grade_label,
            "teacher_name": teacher_name,
            "my_role": "student",
            "created_at": cls.created_at,
        }

    def list_classes(
        self, institution_id: str, user_id: str, *,
        page: int = 1, page_size: int = 20,
    ) -> PaginatedResponse:
        """列出机构班级。institution_admin 看全部，teacher 只看自己任教。"""
        m = self._require_role(
            institution_id, user_id,
            InstitutionRole.INSTITUTION_ADMIN, InstitutionRole.TEACHER,
        )
        if m.institution_role == InstitutionRole.TEACHER:
            classes = self._store.list_classes_for_teacher(user_id)
            # 过滤本机构
            classes = [c for c in classes if c.institution_id == institution_id]
        else:
            classes = self._store.list_classes(institution_id)
        return _paginate(classes, page, page_size)

    def update_class(
        self, class_id: str, user_id: str, *,
        name: str | None = None,
        grade_label: str | None = None,
    ) -> Class:
        """更新班级名称/年级"""
        cls = self._store.load_class(class_id)
        if cls is None:
            raise ValueError("NOT_FOUND")
        m = self._require_role(cls.institution_id, user_id,
                               InstitutionRole.INSTITUTION_ADMIN, InstitutionRole.TEACHER)
        if m.institution_role == InstitutionRole.TEACHER and cls.teacher_user_id != user_id:
            raise PermissionError("FORBIDDEN")
        if name is not None:
            cls.name = name
        if grade_label is not None:
            cls.grade_label = grade_label
        cls.updated_at = _now()
        self._store.save_class(cls)
        return cls

    def add_student_to_class(
        self, class_id: str, student_user_id: str, actor_user_id: str
    ) -> Class:
        """添加学生到班级"""
        cls = self._store.load_class(class_id)
        if cls is None:
            raise ValueError("NOT_FOUND")
        m = self._require_role(cls.institution_id, actor_user_id,
                               InstitutionRole.INSTITUTION_ADMIN, InstitutionRole.TEACHER)
        if m.institution_role == InstitutionRole.TEACHER and cls.teacher_user_id != actor_user_id:
            raise PermissionError("FORBIDDEN")
        # 学生必须是本机构 student 角色成员
        student_mem = self._store.get_membership(cls.institution_id, student_user_id)
        if student_mem is None or student_mem.institution_role != InstitutionRole.STUDENT:
            raise PermissionError("NOT_INSTITUTION_STUDENT")
        if len(cls.student_user_ids) >= cls.max_students:
            raise ValueError("CLASS_FULL")
        if student_user_id not in cls.student_user_ids:
            cls.student_user_ids = cls.student_user_ids + [student_user_id]
            cls.updated_at = _now()
            self._store.save_class(cls)
        return cls

    def remove_student_from_class(
        self, class_id: str, student_user_id: str, actor_user_id: str
    ) -> Class:
        """从班级移除学生"""
        cls = self._store.load_class(class_id)
        if cls is None:
            raise ValueError("NOT_FOUND")
        m = self._require_role(cls.institution_id, actor_user_id,
                               InstitutionRole.INSTITUTION_ADMIN, InstitutionRole.TEACHER)
        if m.institution_role == InstitutionRole.TEACHER and cls.teacher_user_id != actor_user_id:
            raise PermissionError("FORBIDDEN")
        if student_user_id in cls.student_user_ids:
            cls.student_user_ids = [s for s in cls.student_user_ids if s != student_user_id]
            cls.updated_at = _now()
            self._store.save_class(cls)
        return cls

    # ── Article ────────────────────────────────────────────────────────────

    def create_article(
        self,
        class_id: str,
        title: str,
        body: str,
        teacher_user_id: str,
        *,
        source_note: str = "",
        lesson_date: str = "",
    ) -> Article:
        """teacher 为自己班级创建文章（初始 draft）"""
        cls = self._check_class_ownership(class_id, teacher_user_id)
        now = _now()
        article = Article(
            id=_uid(),
            institution_id=cls.institution_id,
            class_id=class_id,
            title=title,
            body=body,
            source_note=source_note,
            lesson_date=lesson_date,
            teacher_user_id=teacher_user_id,
            status=ArticleStatus.DRAFT,
            created_at=now,
            updated_at=now,
        )
        self._store.save_article(article)
        return article

    def get_article(self, article_id: str, user_id: str) -> dict:
        """获取文章详情含片段。teacher 全量，student 仅已确认文章。"""
        article = self._store.load_article(article_id)
        if article is None:
            raise ValueError("NOT_FOUND")
        m = self._require_membership(article.institution_id, user_id)

        if m.institution_role == InstitutionRole.STUDENT:
            if article.status != ArticleStatus.CONFIRMED:
                raise PermissionError("FORBIDDEN")
            # 验证学生属于该班级
            cls = self._store.load_class(article.class_id)
            if cls is None or user_id not in cls.student_user_ids:
                raise PermissionError("NOT_CLASS_MEMBER")

        segments = self._store.list_segments(article_id)
        seg_dicts = [
            {
                "id": s.id,
                "segment_type": s.segment_type.value,
                "content": s.content,
                "sort_order": s.sort_order,
                "ai_generated": s.ai_generated,
                "teacher_confirmed": s.teacher_confirmed,
                "created_at": s.created_at,
            }
            for s in segments
        ]
        return {
            "id": article.id,
            "institution_id": article.institution_id,
            "class_id": article.class_id,
            "title": article.title,
            "body": article.body,
            "source_note": article.source_note,
            "lesson_date": article.lesson_date,
            "teacher_user_id": article.teacher_user_id,
            "status": article.status.value,
            "segments": seg_dicts,
            "created_at": article.created_at,
            "updated_at": article.updated_at,
        }

    def list_articles(
        self, class_id: str, user_id: str, *,
        status: str | None = None,
        page: int = 1, page_size: int = 20,
    ) -> PaginatedResponse:
        """列出班级文章。teacher 全部，student 仅 confirmed。不返回 body 全文。"""
        cls = self._store.load_class(class_id)
        if cls is None:
            raise ValueError("NOT_FOUND")
        m = self._require_membership(cls.institution_id, user_id)

        if m.institution_role == InstitutionRole.STUDENT:
            if user_id not in cls.student_user_ids:
                raise PermissionError("NOT_CLASS_MEMBER")
            articles = self._store.list_articles(class_id, status="confirmed")
        elif m.institution_role == InstitutionRole.TEACHER:
            if cls.teacher_user_id != user_id:
                raise PermissionError("FORBIDDEN")
            articles = self._store.list_articles(class_id, status=status)
        else:
            articles = self._store.list_articles(class_id, status=status)

        def _preview(a: Article) -> dict:
            body_preview = a.body[:120] if a.body else ""
            return {
                "id": a.id,
                "class_id": a.class_id,
                "title": a.title,
                "body_preview": body_preview,
                "source_note": a.source_note,
                "lesson_date": a.lesson_date,
                "status": a.status.value,
                "created_at": a.created_at,
            }

        return _paginate([_preview(a) for a in articles], page, page_size)

    def update_article(
        self, article_id: str, teacher_user_id: str, **fields
    ) -> Article:
        """teacher 编辑文章。切到 confirmed 时需至少一个 teacher_confirmed segment。"""
        article = self._store.load_article(article_id)
        if article is None:
            raise ValueError("NOT_FOUND")
        if article.teacher_user_id != teacher_user_id:
            raise PermissionError("FORBIDDEN")

        for key, value in fields.items():
            if key == "status":
                article.status = ArticleStatus(value) if isinstance(value, str) else value
            elif hasattr(article, key):
                setattr(article, key, value)

        # 校验：draft → confirmed 必须至少有一个 teacher_confirmed segment
        if article.status == ArticleStatus.CONFIRMED:
            segs = self._store.list_segments(article_id)
            if not any(s.teacher_confirmed for s in segs):
                raise ValueError(
                    "VALIDATION_ERROR:至少需要一个 teacher_confirmed=true 的 segment"
                )

        article.updated_at = _now()
        self._store.save_article(article)
        return article

    def update_segments(
        self, article_id: str, teacher_user_id: str, segments: list[dict]
    ) -> dict:
        """批量替换文章片段"""
        article = self._store.load_article(article_id)
        if article is None:
            raise ValueError("NOT_FOUND")
        if article.teacher_user_id != teacher_user_id:
            raise PermissionError("FORBIDDEN")

        now = _now()
        seg_objects = []
        for seg_data in segments:
            seg = ArticleSegment(
                id=seg_data.get("id", _uid()),
                article_id=article_id,
                segment_type=SegmentType(seg_data.get("segment_type", "paragraph")),
                content=seg_data.get("content", ""),
                context_before=seg_data.get("context_before"),
                context_after=seg_data.get("context_after"),
                sort_order=seg_data.get("sort_order", 0),
                ai_generated=seg_data.get("ai_generated", False),
                teacher_confirmed=seg_data.get("teacher_confirmed", False),
                created_at=now,
                updated_at=now,
            )
            seg_objects.append(seg)

        self._store.replace_segments(article_id, seg_objects)
        return {
            "article_id": article_id,
            "segments": [s.model_dump(mode="json") for s in seg_objects],
        }

    # ── Lesson ─────────────────────────────────────────────────────────────

    def create_lesson(
        self, article_id: str, teacher_user_id: str, lesson_date: str = ""
    ) -> Lesson:
        """为一篇已确认文章启动课堂。一个文章×班级同时只能有一个 in_progress 课堂。"""
        article = self._store.load_article(article_id)
        if article is None:
            raise ValueError("NOT_FOUND")
        if article.teacher_user_id != teacher_user_id:
            raise PermissionError("FORBIDDEN")
        if article.status != ArticleStatus.CONFIRMED:
            raise ValueError("ARTICLE_NOT_CONFIRMED")

        existing = self._store.get_active_lesson(article_id, article.class_id)
        if existing is not None:
            raise ValueError("LESSON_ALREADY_ACTIVE")

        now = _now()
        lesson = Lesson(
            id=_uid(),
            institution_id=article.institution_id,
            class_id=article.class_id,
            article_id=article_id,
            teacher_user_id=teacher_user_id,
            lesson_date=lesson_date,
            status=LessonStatus.IN_PROGRESS,
            started_at=now,
            created_at=now,
            updated_at=now,
        )
        self._store.save_lesson(lesson)
        return lesson

    def get_lesson(self, lesson_id: str, user_id: str) -> Lesson:
        """获取课堂详情。teacher + 本班学生可读。"""
        lesson = self._store.load_lesson(lesson_id)
        if lesson is None:
            raise ValueError("NOT_FOUND")
        m = self._require_membership(lesson.institution_id, user_id)
        if m.institution_role == InstitutionRole.STUDENT:
            cls = self._store.load_class(lesson.class_id)
            if cls is None or user_id not in cls.student_user_ids:
                raise PermissionError("NOT_CLASS_MEMBER")
        return lesson

    def end_lesson(self, lesson_id: str, teacher_user_id: str) -> Lesson:
        """结束课堂。自动为所有抽背证据生成复习项目。"""
        lesson = self._store.load_lesson(lesson_id)
        if lesson is None:
            raise ValueError("NOT_FOUND")
        if lesson.teacher_user_id != teacher_user_id:
            raise PermissionError("FORBIDDEN")
        if lesson.status != LessonStatus.IN_PROGRESS:
            raise ValueError("INVALID_STATUS_TRANSITION")

        lesson.status = LessonStatus.COMPLETED
        lesson.ended_at = _now()
        lesson.updated_at = _now()
        self._store.save_lesson(lesson)

        # 为所有抽背证据生成复习项目
        evidences = self._store.list_evidences(lesson_id)
        for ev in evidences:
            self._create_review_from_evidence(ev, lesson)

        return lesson

    def list_class_lessons(
        self, class_id: str, user_id: str, *,
        page: int = 1, page_size: int = 20,
    ) -> PaginatedResponse:
        """班级课堂列表"""
        cls = self._store.load_class(class_id)
        if cls is None:
            raise ValueError("NOT_FOUND")
        m = self._require_membership(cls.institution_id, user_id)
        if m.institution_role == InstitutionRole.STUDENT and user_id not in cls.student_user_ids:
            raise PermissionError("NOT_CLASS_MEMBER")

        lessons = self._store.list_lessons(class_id)

        def _preview(l: Lesson) -> dict:
            article = self._store.load_article(l.article_id)
            return {
                "id": l.id,
                "class_id": l.class_id,
                "article_id": l.article_id,
                "article_title": article.title if article else "",
                "teacher_user_id": l.teacher_user_id,
                "lesson_date": l.lesson_date,
                "status": l.status.value,
                "started_at": l.started_at,
                "ended_at": l.ended_at,
                "created_at": l.created_at,
            }

        return _paginate([_preview(l) for l in lessons], page, page_size)

    def get_lesson_status(self, lesson_id: str, teacher_user_id: str) -> dict:
        """课堂控制台学生检查状态（仅 teacher）"""
        lesson = self._store.load_lesson(lesson_id)
        if lesson is None:
            raise ValueError("NOT_FOUND")
        if lesson.teacher_user_id != teacher_user_id:
            raise PermissionError("FORBIDDEN")

        cls = self._store.load_class(lesson.class_id)
        if cls is None:
            raise ValueError("NOT_FOUND")

        article = self._store.load_article(lesson.article_id)
        segments = self._store.list_segments(lesson.article_id) if article else []
        total_segments = len(segments)

        student_statuses = []
        for sid in cls.student_user_ids:
            evs = self._store.list_evidences(lesson_id, student_user_id=sid)
            checked_ids = {e.segment_id for e in evs}
            checked_count = len(checked_ids)
            last_ev = evs[-1] if evs else None
            needs_retry = any(
                e.result == RecitationResult.RETRY_REQUIRED for e in evs
            ) if evs else False

            student_statuses.append({
                "student_user_id": sid,
                "student_name": f"Student_{sid[:8]}",
                "checked_count": checked_count,
                "total_segments": total_segments,
                "last_result": last_ev.result.value if last_ev else None,
                "needs_retry": needs_retry,
            })

        return {
            "lesson_id": lesson_id,
            "lesson_status": lesson.status.value,
            "total_segments": total_segments,
            "student_statuses": student_statuses,
        }

    # ── RecitationEvidence ─────────────────────────────────────────────────

    def record_evidence(
        self,
        lesson_id: str,
        student_user_id: str,
        segment_id: str,
        result: str,
        teacher_user_id: str,
        *,
        teacher_note: str | None = None,
    ) -> RecitationEvidence:
        """记录一次当面抽背结果（幂等：同学同课堂同片段覆盖旧记录）"""
        lesson = self._store.load_lesson(lesson_id)
        if lesson is None:
            raise ValueError("NOT_FOUND")
        if lesson.teacher_user_id != teacher_user_id:
            raise PermissionError("FORBIDDEN")
        if lesson.status != LessonStatus.IN_PROGRESS:
            raise ValueError("INVALID_STATUS_TRANSITION")

        cls = self._store.load_class(lesson.class_id)
        if cls is None or student_user_id not in cls.student_user_ids:
            raise ValueError("VALIDATION_ERROR:student not in class")

        rec_result = RecitationResult(result)

        # 幂等：查找已有证据
        existing = self._store.get_existing_evidence(lesson_id, student_user_id, segment_id)
        ev = existing or RecitationEvidence(
            id=_uid(),
            institution_id=lesson.institution_id,
            lesson_id=lesson_id,
            student_user_id=student_user_id,
            segment_id=segment_id,
            result=rec_result,
        )
        if not existing:
            ev = RecitationEvidence(
                id=_uid(),
                institution_id=lesson.institution_id,
                lesson_id=lesson_id,
                student_user_id=student_user_id,
                segment_id=segment_id,
                result=rec_result,
            )
        else:
            ev.result = rec_result

        ev.teacher_note = teacher_note
        ev.recorded_at = _now()
        self._store.save_evidence(ev)

        # 实时生成/更新复习项目
        self._upsert_review_from_evidence(ev, lesson)
        return ev

    def _upsert_review_from_evidence(
        self, ev: RecitationEvidence, lesson: Lesson
    ) -> ReviewItem:
        """根据抽背证据实时更新复习项目"""
        existing_reviews = self._store.get_review_items_for_segment(
            ev.student_user_id, ev.segment_id
        )
        if existing_reviews:
            ri = existing_reviews[0]
            if ev.result == RecitationResult.FLUENT:
                ri.status = ReviewStatus.PENDING
            elif ev.result == RecitationResult.RETRY_REQUIRED:
                ri.status = ReviewStatus.RETRY
            else:
                ri.status = ReviewStatus.PENDING
            ri.evidence_id = ev.id
            ri.review_type = self._pick_review_type(ev.result)
            ri.updated_at = _now()
        else:
            ri = ReviewItem(
                id=_uid(),
                institution_id=lesson.institution_id,
                student_user_id=ev.student_user_id,
                segment_id=ev.segment_id,
                evidence_id=ev.id,
                review_type=self._pick_review_type(ev.result),
                status=ReviewStatus.RETRY if ev.result == RecitationResult.RETRY_REQUIRED else ReviewStatus.PENDING,
                due_date=_now()[:10],  # YYYY-MM-DD, 当日到期
                created_at=_now(),
                updated_at=_now(),
            )
        self._store.save_review_item(ri)
        return ri

    def _create_review_from_evidence(
        self, ev: RecitationEvidence, lesson: Lesson
    ) -> ReviewItem | None:
        """课堂结束时为抽背证据生成复习项目。已存在则跳过。"""
        existing = self._store.get_review_items_for_segment(ev.student_user_id, ev.segment_id)
        if existing:
            return None
        ri = ReviewItem(
            id=_uid(),
            institution_id=lesson.institution_id,
            student_user_id=ev.student_user_id,
            segment_id=ev.segment_id,
            evidence_id=ev.id,
            review_type=self._pick_review_type(ev.result),
            status=ReviewStatus.RETRY if ev.result == RecitationResult.RETRY_REQUIRED else ReviewStatus.PENDING,
            due_date=_now()[:10],
            created_at=_now(),
            updated_at=_now(),
        )
        self._store.save_review_item(ri)
        return ri

    def _pick_review_type(self, result: RecitationResult) -> ReviewType:
        if result == RecitationResult.FLUENT:
            return ReviewType.RECALL
        elif result == RecitationResult.RETRY_REQUIRED:
            return ReviewType.CLOZE
        elif result == RecitationResult.OMITTED:
            return ReviewType.REORDER
        return ReviewType.MIXED

    def list_evidences(
        self, lesson_id: str, user_id: str, *,
        student_user_id: str | None = None,
        page: int = 1, page_size: int = 50,
    ) -> PaginatedResponse:
        """列出课堂抽背证据。teacher 全部，student 仅本人。"""
        lesson = self._store.load_lesson(lesson_id)
        if lesson is None:
            raise ValueError("NOT_FOUND")
        m = self._require_membership(lesson.institution_id, user_id)

        if m.institution_role == InstitutionRole.STUDENT:
            cls = self._store.load_class(lesson.class_id)
            if cls is None or user_id not in cls.student_user_ids:
                raise PermissionError("NOT_CLASS_MEMBER")
            student_user_id = user_id

        all_evs = self._store.list_evidences(lesson_id, student_user_id=student_user_id)

        def _ev_dict(e: RecitationEvidence) -> dict:
            seg = self._store.load_segment(e.segment_id)
            return {
                "id": e.id,
                "institution_id": e.institution_id,
                "lesson_id": e.lesson_id,
                "student_user_id": e.student_user_id,
                "segment_id": e.segment_id,
                "student_name": f"Student_{e.student_user_id[:8]}",
                "segment_content": seg.content if seg else "",
                "segment_type": seg.segment_type.value if seg else "",
                "result": e.result.value,
                "teacher_note": e.teacher_note,
                "recorded_at": e.recorded_at,
            }

        return _paginate([_ev_dict(e) for e in all_evs], page, page_size)

    def get_evidence(self, evidence_id: str, user_id: str) -> RecitationEvidence:
        """单条证据详情"""
        ev = self._store.load_evidence(evidence_id)
        if ev is None:
            raise ValueError("NOT_FOUND")
        m = self._require_membership(ev.institution_id, user_id)
        if m.institution_role == InstitutionRole.STUDENT and ev.student_user_id != user_id:
            raise PermissionError("FORBIDDEN")
        return ev

    # ── ReviewItem ─────────────────────────────────────────────────────────

    def get_student_reviews(
        self, student_user_id: str, *,
        status: str | None = None,
        page: int = 1, page_size: int = 20,
    ) -> PaginatedResponse:
        """学生获取自己的复习任务"""
        reviews = self._store.list_review_items(
            student_user_id=student_user_id, status=status,
        )
        reviews.sort(key=lambda r: r.due_date)

        def _ri_dict(ri: ReviewItem) -> dict:
            ev = self._store.load_evidence(ri.evidence_id)
            seg = self._store.load_segment(ri.segment_id)
            article = None
            if seg:
                article = self._store.load_article(seg.article_id)
            return {
                "id": ri.id,
                "student_user_id": ri.student_user_id,
                "segment_id": ri.segment_id,
                "segment_content": seg.content if seg else "",
                "segment_type": seg.segment_type.value if seg else "",
                "evidence_id": ri.evidence_id,
                "evidence_result": ev.result.value if ev else "",
                "article_title": article.title if article else "",
                "article_id": article.id if article else "",
                "review_type": ri.review_type.value,
                "status": ri.status.value,
                "due_date": ri.due_date,
                "completed_at": ri.completed_at,
                "created_at": ri.created_at,
            }

        return _paginate([_ri_dict(r) for r in reviews], page, page_size)

    def complete_review(self, review_id: str, student_user_id: str) -> ReviewItem:
        """学生提交复习完成"""
        ri = self._store.load_review_item(review_id)
        if ri is None:
            raise ValueError("NOT_FOUND")
        if ri.student_user_id != student_user_id:
            raise PermissionError("FORBIDDEN")
        ri.status = ReviewStatus.COMPLETED
        ri.completed_at = _now()
        ri.updated_at = _now()
        self._store.save_review_item(ri)
        return ri

    def get_class_reviews(
        self, class_id: str, teacher_user_id: str, *,
        page: int = 1, page_size: int = 20,
    ) -> PaginatedResponse:
        """teacher 查看班级全部复习项目汇总"""
        cls = self._store.load_class(class_id)
        if cls is None:
            raise ValueError("NOT_FOUND")
        if cls.teacher_user_id != teacher_user_id:
            raise PermissionError("FORBIDDEN")

        reviews = self._store.list_review_items(class_id=class_id)

        def _ri_dict(ri: ReviewItem) -> dict:
            ev = self._store.load_evidence(ri.evidence_id)
            seg = self._store.load_segment(ri.segment_id)
            return {
                "id": ri.id,
                "student_user_id": ri.student_user_id,
                "segment_id": ri.segment_id,
                "segment_content": seg.content if seg else "",
                "evidence_id": ri.evidence_id,
                "evidence_result": ev.result.value if ev else "",
                "review_type": ri.review_type.value,
                "status": ri.status.value,
                "due_date": ri.due_date,
                "completed_at": ri.completed_at,
                "created_at": ri.created_at,
            }

        return _paginate([_ri_dict(r) for r in reviews], page, page_size)

    # ── LessonBrief ────────────────────────────────────────────────────────

    def get_lesson_brief(self, lesson_id: str, teacher_user_id: str) -> dict:
        """课后简报（仅 teacher）"""
        lesson = self._store.load_lesson(lesson_id)
        if lesson is None:
            raise ValueError("NOT_FOUND")
        if lesson.teacher_user_id != teacher_user_id:
            raise PermissionError("FORBIDDEN")

        cls = self._store.load_class(lesson.class_id)
        article = self._store.load_article(lesson.article_id)
        evs = self._store.list_evidences(lesson_id)

        checked_ids = {e.student_user_id for e in evs}
        unchecked_ids = [s for s in (cls.student_user_ids if cls else []) if s not in checked_ids]

        distribution = {"fluent": 0, "hesitant": 0, "omitted": 0, "retry_required": 0}
        for e in evs:
            val = e.result.value
            if val in distribution:
                distribution[val] += 1

        # Top problem segments
        retry_counts: dict[str, int] = {}
        for e in evs:
            if e.result == RecitationResult.RETRY_REQUIRED:
                retry_counts[e.segment_id] = retry_counts.get(e.segment_id, 0) + 1
        problem_segs = sorted(retry_counts.items(), key=lambda x: -x[1])[:3]
        top_problems = []
        for seg_id, count in problem_segs:
            seg = self._store.load_segment(seg_id)
            top_problems.append({
                "segment_id": seg_id,
                "content": seg.content if seg else "",
                "retry_count": count,
            })

        # Student summaries
        student_summaries = []
        if cls:
            for sid in cls.student_user_ids:
                s_evs = [e for e in evs if e.student_user_id == sid]
                s_reviews = self._store.list_review_items(student_user_id=sid)
                pending = sum(1 for r in s_reviews if r.status == ReviewStatus.PENDING)
                retry = sum(1 for r in s_reviews if r.status == ReviewStatus.RETRY)
                student_summaries.append({
                    "student_user_id": sid,
                    "student_name": f"Student_{sid[:8]}",
                    "evidences_recorded": len(s_evs),
                    "pending_review_count": pending,
                    "retry_review_count": retry,
                })

        return {
            "lesson_id": lesson_id,
            "class_id": lesson.class_id,
            "article_title": article.title if article else "",
            "lesson_date": lesson.lesson_date,
            "checked_student_count": len(checked_ids),
            "unchecked_student_ids": unchecked_ids,
            "total_evidences": len(evs),
            "result_distribution": distribution,
            "top_problem_segments": top_problems,
            "student_summaries": student_summaries,
            "parent_draft": "",
            "generated_at": _now(),
        }

    # ── Suggestions ────────────────────────────────────────────────────────

    def get_suggestions(
        self, lesson_id: str, teacher_user_id: str, strategy: str = "unchecked_first"
    ) -> dict:
        """获取抽背建议（仅 teacher）"""
        lesson = self._store.load_lesson(lesson_id)
        if lesson is None:
            raise ValueError("NOT_FOUND")
        if lesson.teacher_user_id != teacher_user_id:
            raise PermissionError("FORBIDDEN")

        cls = self._store.load_class(lesson.class_id)
        if cls is None:
            raise ValueError("NOT_FOUND")

        segments = self._store.list_segments(lesson.article_id)
        evs = self._store.list_evidences(lesson_id)

        suggestions: list[dict] = []
        remaining = 0

        for sid in cls.student_user_ids:
            for seg in segments:
                existing = [e for e in evs if e.student_user_id == sid and e.segment_id == seg.id]
                if existing:
                    last = existing[0]
                    if last.result == RecitationResult.RETRY_REQUIRED and strategy == "retry_first":
                        suggestions.insert(0, {
                            "student_user_id": sid,
                            "student_name": f"Student_{sid[:8]}",
                            "segment_id": seg.id,
                            "segment_content": seg.content,
                            "segment_type": seg.segment_type.value,
                            "reason": "该学生需要重新背诵",
                        })
                        remaining += 1
                else:
                    if strategy in ("unchecked_first", "random"):
                        suggestions.append({
                            "student_user_id": sid,
                            "student_name": f"Student_{sid[:8]}",
                            "segment_id": seg.id,
                            "segment_content": seg.content,
                            "segment_type": seg.segment_type.value,
                            "reason": "该学生尚未被检查此片段",
                        })
                        remaining += 1

        return {
            "suggestions": suggestions[:10],
            "strategy": strategy,
            "total_remaining": remaining,
        }

    # ── 用户归属查询 ──────────────────────────────────────────────────────

    def get_user_institutions(self, user_id: str) -> list[Institution]:
        """获取某用户所属的全部机构"""
        memberships = self._store.get_user_institutions(user_id)
        result = []
        for m in memberships:
            inst = self._store.load_institution(m.institution_id)
            if inst:
                result.append(inst)
        return result

    def get_user_teaching_context(self, user_id: str) -> dict[str, list[dict[str, Any]]]:
        """返回当前用户可见的机构与班级摘要，不包含学生名单或文章内容。

        这个接口专门给前端启动时发现上下文使用。所有班级都先按成员关系筛选，
        再按机构角色决定可见范围；学生端的 student_count 固定为 0，避免通过
        启动接口推断同班其他学生的信息。
        """
        memberships = self._store.get_user_institutions(user_id)
        membership_rows: list[dict[str, Any]] = []
        class_rows: dict[str, dict[str, Any]] = {}

        for membership in memberships:
            institution = self._store.load_institution(membership.institution_id)
            if institution is None:
                continue

            role = membership.institution_role.value
            membership_rows.append({
                "institution_id": institution.id,
                "institution_name": institution.name,
                "institution_role": role,
            })

            if membership.institution_role == InstitutionRole.INSTITUTION_ADMIN:
                classes = self._store.list_classes(institution.id)
                expose_student_count = True
            elif membership.institution_role == InstitutionRole.TEACHER:
                classes = [
                    cls for cls in self._store.list_classes_for_teacher(user_id)
                    if cls.institution_id == institution.id
                ]
                expose_student_count = True
            else:
                classes = [
                    cls for cls in self._store.get_classes_for_student(user_id)
                    if cls.institution_id == institution.id
                ]
                expose_student_count = False

            for cls in classes:
                class_rows[cls.id] = {
                    "id": cls.id,
                    "institution_id": cls.institution_id,
                    "name": cls.name,
                    "grade_label": cls.grade_label,
                    "my_role": role,
                    "student_count": len(cls.student_user_ids) if expose_student_count else 0,
                }

        return {
            "memberships": membership_rows,
            "classes": list(class_rows.values()),
        }
