"""教学领域持久化层 —— 扁平 JSON 文件，机构级隔离

存储结构：
    <root>/teaching/
    ├── institutions.json       # [{Institution}, ...]
    ├── memberships.json        # [{InstitutionMembership}, ...]
    ├── classes.json            # [{Class}, ...]
    ├── articles.json           # [{Article}, ...]
    ├── segments.json           # [{ArticleSegment}, ...]
    ├── lessons.json            # [{Lesson}, ...]
    ├── evidences.json          # [{RecitationEvidence}, ...]
    └── review_items.json       # [{ReviewItem}, ...]

遵循 atomic_write + threading.Lock 模式。
"""

from __future__ import annotations

import json
from pathlib import Path
import threading
from typing import TypeVar

from deeptutor.multi_user.paths import get_admin_path_service
from deeptutor.services.file_io import atomic_write_text as _atomic_write_text

from .models import (
    Article,
    ArticleSegment,
    Class,
    Institution,
    InstitutionMembership,
    Lesson,
    LessonStatus,
    RecitationEvidence,
    ReviewItem,
)

T = TypeVar("T")
_lock = threading.Lock()


class TeachingStore:
    """教学数据 JSON 文件持久化。每个实体一个 JSON 列表文件。"""

    def __init__(self, root: Path | None = None) -> None:
        if root is None:
            # 机构教学数据是教师和学生共同读取的共享数据，不能随当前用户
            # 切换到个人 workspace；个人学习路径仍由各自的 PathService 隔离。
            root = get_admin_path_service().get_workspace_dir() / "teaching"
        self._root = Path(root)
        self._root.mkdir(parents=True, exist_ok=True)

    # ── 底层工具 ──────────────────────────────────────────────────────────

    @staticmethod
    def _validate_id(id_str: str) -> None:
        if any(c in id_str for c in ("/", "\\", "..", ":")):
            raise ValueError(f"Invalid id: {id_str!r}")

    def _read_list(self, filename: str, model_cls: type[T]) -> list[T]:
        path = self._root / filename
        if not path.exists():
            return []
        items = json.loads(path.read_text(encoding="utf-8"))
        return [model_cls.model_validate(item) for item in items]

    def _write_list(self, filename: str, items: list) -> None:
        path = self._root / filename
        data = [item.model_dump(mode="json") if hasattr(item, "model_dump") else item for item in items]
        with _lock:
            text = json.dumps(data, ensure_ascii=False, indent=2)
            _atomic_write_text(path, text)

    def _save_one(self, filename: str, model_cls: type[T], entity) -> None:
        items = self._read_list(filename, model_cls)
        data = entity.model_dump(mode="json")
        replaced = False
        for i, item_json in enumerate(
            json.loads((self._root / filename).read_text(encoding="utf-8")) if (self._root / filename).exists() else "[]"
        ):
            if item_json.get("id") == entity.id:
                items[i] = model_cls.model_validate(data)
                replaced = True
                break
        if not replaced:
            items.append(model_cls.model_validate(data))
        self._write_list(filename, items)

    def _upsert_json_list(self, filename: str, key_field: str, data: dict) -> None:
        """向 JSON 列表文件中 upsert 一条记录（纯 dict 级别，避免 Pydantic 往返）"""
        path = self._root / filename
        existing = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
        for i, item in enumerate(existing):
            if item.get(key_field) == data.get(key_field):
                existing[i] = data
                break
        else:
            existing.append(data)
        with _lock:
            text = json.dumps(existing, ensure_ascii=False, indent=2)
            _atomic_write_text(path, text)

    # ── Institution ────────────────────────────────────────────────────────

    def save_institution(self, inst: Institution) -> None:
        self._upsert_json_list("institutions.json", "id", inst.model_dump(mode="json"))

    def load_institution(self, inst_id: str) -> Institution | None:
        for inst in self._read_list("institutions.json", Institution):
            if inst.id == inst_id:
                return inst
        return None

    def list_institutions(self) -> list[Institution]:
        return self._read_list("institutions.json", Institution)

    def delete_institution(self, inst_id: str) -> None:
        items = self._read_list("institutions.json", Institution)
        self._write_list("institutions.json", [i for i in items if i.id != inst_id])

    # ── InstitutionMembership ─────────────────────────────────────────────

    def save_membership(self, m: InstitutionMembership) -> None:
        self._upsert_json_list("memberships.json", "id", m.model_dump(mode="json"))

    def load_membership(self, membership_id: str) -> InstitutionMembership | None:
        for m in self._read_list("memberships.json", InstitutionMembership):
            if m.id == membership_id:
                return m
        return None

    def list_memberships(self, institution_id: str) -> list[InstitutionMembership]:
        return [
            m for m in self._read_list("memberships.json", InstitutionMembership)
            if m.institution_id == institution_id
        ]

    def get_membership(self, institution_id: str, user_id: str) -> InstitutionMembership | None:
        for m in self._read_list("memberships.json", InstitutionMembership):
            if m.institution_id == institution_id and m.user_id == user_id:
                return m
        return None

    def get_user_institutions(self, user_id: str) -> list[InstitutionMembership]:
        """获取某用户在所有机构的成员关系"""
        return [
            m for m in self._read_list("memberships.json", InstitutionMembership)
            if m.user_id == user_id
        ]

    def delete_membership(self, institution_id: str, user_id: str) -> None:
        items = self._read_list("memberships.json", InstitutionMembership)
        items = [
            m for m in items
            if not (m.institution_id == institution_id and m.user_id == user_id)
        ]
        self._write_list("memberships.json", items)

    def membership_exists(self, institution_id: str, user_id: str) -> bool:
        return self.get_membership(institution_id, user_id) is not None

    # ── Class ─────────────────────────────────────────────────────────────

    def save_class(self, cls: Class) -> None:
        self._upsert_json_list("classes.json", "id", cls.model_dump(mode="json"))

    def load_class(self, class_id: str) -> Class | None:
        for c in self._read_list("classes.json", Class):
            if c.id == class_id:
                return c
        return None

    def list_classes(self, institution_id: str) -> list[Class]:
        return [
            c for c in self._read_list("classes.json", Class)
            if c.institution_id == institution_id
        ]

    def list_classes_for_teacher(self, teacher_user_id: str) -> list[Class]:
        return [
            c for c in self._read_list("classes.json", Class)
            if c.teacher_user_id == teacher_user_id
        ]

    def get_classes_for_student(self, student_user_id: str) -> list[Class]:
        return [
            c for c in self._read_list("classes.json", Class)
            if student_user_id in c.student_user_ids
        ]

    def delete_class(self, class_id: str) -> None:
        items = self._read_list("classes.json", Class)
        self._write_list("classes.json", [c for c in items if c.id != class_id])

    # ── Article ───────────────────────────────────────────────────────────

    def save_article(self, article: Article) -> None:
        self._upsert_json_list("articles.json", "id", article.model_dump(mode="json"))

    def load_article(self, article_id: str) -> Article | None:
        for a in self._read_list("articles.json", Article):
            if a.id == article_id:
                return a
        return None

    def list_articles(self, class_id: str, *, status: str | None = None) -> list[Article]:
        result = [
            a for a in self._read_list("articles.json", Article)
            if a.class_id == class_id
        ]
        if status is not None:
            result = [a for a in result if a.status.value == status]
        return result

    def list_articles_for_teacher(self, teacher_user_id: str) -> list[Article]:
        return [
            a for a in self._read_list("articles.json", Article)
            if a.teacher_user_id == teacher_user_id
        ]

    def delete_article(self, article_id: str) -> None:
        items = self._read_list("articles.json", Article)
        self._write_list("articles.json", [a for a in items if a.id != article_id])

    # ── ArticleSegment ────────────────────────────────────────────────────

    def save_segment(self, seg: ArticleSegment) -> None:
        self._upsert_json_list("segments.json", "id", seg.model_dump(mode="json"))

    def load_segment(self, segment_id: str) -> ArticleSegment | None:
        for s in self._read_list("segments.json", ArticleSegment):
            if s.id == segment_id:
                return s
        return None

    def list_segments(self, article_id: str) -> list[ArticleSegment]:
        segs = [
            s for s in self._read_list("segments.json", ArticleSegment)
            if s.article_id == article_id
        ]
        segs.sort(key=lambda s: s.sort_order)
        return segs

    def replace_segments(self, article_id: str, segments: list[ArticleSegment]) -> None:
        """批量替换一篇文章的全部片段"""
        existing = self._read_list("segments.json", ArticleSegment)
        existing = [s for s in existing if s.article_id != article_id]
        existing.extend(segments)
        self._write_list("segments.json", existing)

    # ── Lesson ────────────────────────────────────────────────────────────

    def save_lesson(self, lesson: Lesson) -> None:
        self._upsert_json_list("lessons.json", "id", lesson.model_dump(mode="json"))

    def load_lesson(self, lesson_id: str) -> Lesson | None:
        for l in self._read_list("lessons.json", Lesson):
            if l.id == lesson_id:
                return l
        return None

    def list_lessons(self, class_id: str) -> list[Lesson]:
        return [
            l for l in self._read_list("lessons.json", Lesson)
            if l.class_id == class_id
        ]

    def get_active_lesson(self, article_id: str, class_id: str) -> Lesson | None:
        """查找某文章×班级的进行中课堂"""
        for l in self._read_list("lessons.json", Lesson):
            if (l.article_id == article_id and l.class_id == class_id
                    and l.status == LessonStatus.IN_PROGRESS):
                return l
        return None

    # ── RecitationEvidence ────────────────────────────────────────────────

    def save_evidence(self, ev: RecitationEvidence) -> None:
        self._upsert_json_list("evidences.json", "id", ev.model_dump(mode="json"))

    def load_evidence(self, evidence_id: str) -> RecitationEvidence | None:
        for e in self._read_list("evidences.json", RecitationEvidence):
            if e.id == evidence_id:
                return e
        return None

    def list_evidences(
        self,
        lesson_id: str,
        *,
        student_user_id: str | None = None,
    ) -> list[RecitationEvidence]:
        result = [
            e for e in self._read_list("evidences.json", RecitationEvidence)
            if e.lesson_id == lesson_id
        ]
        if student_user_id is not None:
            result = [e for e in result if e.student_user_id == student_user_id]
        return result

    def get_existing_evidence(
        self, lesson_id: str, student_user_id: str, segment_id: str
    ) -> RecitationEvidence | None:
        """查找同课堂同学同片段的已有证据（幂等覆盖）"""
        for e in self._read_list("evidences.json", RecitationEvidence):
            if (e.lesson_id == lesson_id and e.student_user_id == student_user_id
                    and e.segment_id == segment_id):
                return e
        return None

    # ── ReviewItem ────────────────────────────────────────────────────────

    def save_review_item(self, ri: ReviewItem) -> None:
        from datetime import datetime, timezone
        ri.updated_at = datetime.now(timezone.utc).isoformat()
        self._upsert_json_list("review_items.json", "id", ri.model_dump(mode="json"))

    def load_review_item(self, review_id: str) -> ReviewItem | None:
        for r in self._read_list("review_items.json", ReviewItem):
            if r.id == review_id:
                return r
        return None

    def list_review_items(
        self,
        *,
        student_user_id: str | None = None,
        class_id: str | None = None,
        status: str | None = None,
    ) -> list[ReviewItem]:
        result = self._read_list("review_items.json", ReviewItem)
        if student_user_id is not None:
            result = [r for r in result if r.student_user_id == student_user_id]
        if class_id is not None:
            # 需要通过 evidence → lesson → class 追溯
            lesson_ids = {
                l.id for l in self._read_list("lessons.json", Lesson)
                if l.class_id == class_id
            }
            if lesson_ids:
                result = [r for r in result if self._evidence_in_lessons(r.evidence_id, lesson_ids)]
        if status is not None:
            result = [r for r in result if r.status.value == status]
        return result

    def _evidence_in_lessons(self, evidence_id: str, lesson_ids: set[str]) -> bool:
        ev = self.load_evidence(evidence_id)
        return ev is not None and ev.lesson_id in lesson_ids

    def get_review_items_for_segment(
        self, student_user_id: str, segment_id: str
    ) -> list[ReviewItem]:
        return [
            r for r in self._read_list("review_items.json", ReviewItem)
            if r.student_user_id == student_user_id and r.segment_id == segment_id
        ]

    # ── 跨实体查询 ────────────────────────────────────────────────────────

    def find_membership_or_none(
        self, institution_id: str, user_id: str
    ) -> InstitutionMembership | None:
        return self.get_membership(institution_id, user_id)
