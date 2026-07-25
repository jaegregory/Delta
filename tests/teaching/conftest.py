"""Delta K12 教学模块验收测试 fixtures。

提供内存级 TeachingStore、角色模拟、FastAPI TestClient 构建器。
所有端点均基于 API 契约 ``2026-07-25-delta-k12-teaching-api-contract.md`` 实现。
"""

from __future__ import annotations

import uuid
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from enum import Enum
from typing import Any, Callable

import pytest
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient


# ============================================================================
# 枚举（与 API 契约一致）
# ============================================================================


class RecitationResult(str, Enum):
    fluent = "fluent"
    hesitant = "hesitant"
    omitted = "omitted"
    retry_required = "retry_required"


class ArticleStatus(str, Enum):
    draft = "draft"
    confirmed = "confirmed"


class LessonStatus(str, Enum):
    in_progress = "in_progress"
    completed = "completed"


class SegmentType(str, Enum):
    paragraph = "paragraph"
    key_sentence = "key_sentence"
    vocabulary = "vocabulary"
    grammar_note = "grammar_note"


class ReviewStatus(str, Enum):
    pending = "pending"
    completed = "completed"
    retry = "retry"


class ReviewType(str, Enum):
    cloze = "cloze"
    recall = "recall"
    reorder = "reorder"
    mixed = "mixed"


class InstitutionRole(str, Enum):
    institution_admin = "institution_admin"
    teacher = "teacher"
    student = "student"


# ============================================================================
# 内存存储
# ============================================================================


def _uid() -> str:
    """生成短 UUID 便于测试可读。"""
    return uuid.uuid4().hex[:12]


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class TeachingStore:
    """教学模块全部实体的内存存储，用于验收测试。"""

    institutions: dict[str, dict] = field(default_factory=dict)
    memberships: dict[str, dict] = field(default_factory=dict)
    classes: dict[str, dict] = field(default_factory=dict)
    articles: dict[str, dict] = field(default_factory=dict)
    segments: dict[str, dict] = field(default_factory=dict)
    lessons: dict[str, dict] = field(default_factory=dict)
    evidences: dict[str, dict] = field(default_factory=dict)
    review_items: dict[str, dict] = field(default_factory=dict)

    # ---- 机构 ----

    def create_institution(self, name: str) -> dict:
        obj = {"id": _uid(), "name": name, "created_at": _utcnow(), "updated_at": _utcnow()}
        self.institutions[obj["id"]] = obj
        return deepcopy(obj)

    def get_institution(self, inst_id: str) -> dict | None:
        return deepcopy(self.institutions.get(inst_id))

    # ---- 成员关系 ----

    def add_member(self, institution_id: str, user_id: str, institution_role: str) -> dict:
        # 同一机构同一用户不可重复
        for m in self.memberships.values():
            if m["institution_id"] == institution_id and m["user_id"] == user_id:
                raise HTTPException(409, detail={"error": "MEMBERSHIP_ALREADY_EXISTS", "message": "该用户已是本机构成员"})
        obj = {
            "id": _uid(),
            "institution_id": institution_id,
            "user_id": user_id,
            "institution_role": institution_role,
            "created_at": _utcnow(),
        }
        self.memberships[obj["id"]] = obj
        return deepcopy(obj)

    def get_member_role(self, institution_id: str, user_id: str) -> str | None:
        for m in self.memberships.values():
            if m["institution_id"] == institution_id and m["user_id"] == user_id:
                return m["institution_role"]
        return None

    def get_institution_members(self, institution_id: str) -> list[dict]:
        return [deepcopy(m) for m in self.memberships.values() if m["institution_id"] == institution_id]

    def user_belongs_to_institution(self, institution_id: str, user_id: str) -> bool:
        return self.get_member_role(institution_id, user_id) is not None

    # ---- 班级 ----

    def create_class(self, institution_id: str, name: str, grade_label: str, teacher_user_id: str) -> dict:
        obj = {
            "id": _uid(),
            "institution_id": institution_id,
            "name": name,
            "grade_label": grade_label,
            "teacher_user_id": teacher_user_id,
            "student_user_ids": [],
            "max_students": 8,
            "created_at": _utcnow(),
            "updated_at": _utcnow(),
        }
        self.classes[obj["id"]] = obj
        return deepcopy(obj)

    def get_class(self, class_id: str) -> dict | None:
        return deepcopy(self.classes.get(class_id))

    def add_student(self, class_id: str, user_id: str) -> dict:
        cls = self.classes.get(class_id)
        if cls is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "班级不存在"})
        if len(cls["student_user_ids"]) >= cls["max_students"]:
            raise HTTPException(409, detail={"error": "CLASS_FULL", "message": f"班级已达最大人数 {cls['max_students']} 人"})
        if user_id not in cls["student_user_ids"]:
            cls["student_user_ids"].append(user_id)
            cls["updated_at"] = _utcnow()
        return deepcopy(cls)

    def get_institution_classes(self, institution_id: str) -> list[dict]:
        return [deepcopy(c) for c in self.classes.values() if c["institution_id"] == institution_id]

    def get_teacher_classes(self, teacher_user_id: str) -> list[dict]:
        return [deepcopy(c) for c in self.classes.values() if c["teacher_user_id"] == teacher_user_id]

    def is_student_in_class(self, class_id: str, user_id: str) -> bool:
        cls = self.classes.get(class_id)
        return cls is not None and user_id in cls["student_user_ids"]

    def is_teacher_of_class(self, class_id: str, user_id: str) -> bool:
        cls = self.classes.get(class_id)
        return cls is not None and cls["teacher_user_id"] == user_id

    # ---- 文章 ----

    def create_article(self, institution_id: str, class_id: str, title: str, body: str, source_note: str, lesson_date: str, teacher_user_id: str) -> dict:
        obj = {
            "id": _uid(),
            "institution_id": institution_id,
            "class_id": class_id,
            "title": title,
            "body": body,
            "source_note": source_note,
            "lesson_date": lesson_date,
            "teacher_user_id": teacher_user_id,
            "status": "draft",
            "created_at": _utcnow(),
            "updated_at": _utcnow(),
        }
        self.articles[obj["id"]] = obj
        return deepcopy(obj)

    def get_article(self, article_id: str) -> dict | None:
        article = self.articles.get(article_id)
        if article is None:
            return None
        result = deepcopy(article)
        # 附带 segments
        result["segments"] = [deepcopy(s) for s in self.segments.values() if s["article_id"] == article_id]
        return result

    def update_article(self, article_id: str, **fields) -> dict:
        article = self.articles.get(article_id)
        if article is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "文章不存在"})
        # status 从 draft 切到 confirmed 时检查至少有一个 teacher_confirmed segment
        if fields.get("status") == "confirmed" and article["status"] == "draft":
            confirmed = [s for s in self.segments.values() if s["article_id"] == article_id and s["teacher_confirmed"]]
            if not confirmed:
                raise HTTPException(422, detail={"error": "INVALID_STATUS_TRANSITION", "message": "确认前须至少有一个教师确认的片段"})
        article.update(fields)
        article["updated_at"] = _utcnow()
        return deepcopy(article)

    def replace_segments(self, article_id: str, segments_data: list[dict]) -> list[dict]:
        # 删除旧片段
        to_remove = [sid for sid, s in self.segments.items() if s["article_id"] == article_id]
        for sid in to_remove:
            del self.segments[sid]
        # 插入新片段
        result = []
        for seg in segments_data:
            obj = {
                "id": seg.get("id", _uid()),
                "article_id": article_id,
                "segment_type": seg["segment_type"],
                "content": seg["content"],
                "context_before": seg.get("context_before"),
                "context_after": seg.get("context_after"),
                "sort_order": seg.get("sort_order", len(result) + 1),
                "ai_generated": seg.get("ai_generated", True),
                "teacher_confirmed": seg.get("teacher_confirmed", True),
                "created_at": _utcnow(),
                "updated_at": _utcnow(),
            }
            self.segments[obj["id"]] = obj
            result.append(deepcopy(obj))
        return result

    def get_class_articles(self, class_id: str) -> list[dict]:
        return [
            {
                "id": a["id"],
                "class_id": a["class_id"],
                "title": a["title"],
                "body_preview": a["body"][:120],
                "source_note": a["source_note"],
                "lesson_date": a["lesson_date"],
                "status": a["status"],
                "created_at": a["created_at"],
            }
            for a in self.articles.values()
            if a["class_id"] == class_id
        ]

    # ---- 课堂 ----

    def create_lesson(self, institution_id: str, class_id: str, article_id: str, teacher_user_id: str, lesson_date: str) -> dict:
        # 检查文章为 confirmed
        article = self.articles.get(article_id)
        if article is None or article["status"] != "confirmed":
            raise HTTPException(409, detail={"error": "ARTICLE_NOT_CONFIRMED", "message": "文章未确认，不能启动课堂"})
        # 检查同一文章无进行中课堂
        for l in self.lessons.values():
            if l["article_id"] == article_id and l["status"] == "in_progress":
                raise HTTPException(409, detail={"error": "LESSON_ALREADY_ACTIVE", "message": "该文章已有进行中的课堂"})
        obj = {
            "id": _uid(),
            "institution_id": institution_id,
            "class_id": class_id,
            "article_id": article_id,
            "teacher_user_id": teacher_user_id,
            "lesson_date": lesson_date,
            "status": "in_progress",
            "started_at": _utcnow(),
            "ended_at": None,
            "created_at": _utcnow(),
            "updated_at": _utcnow(),
        }
        self.lessons[obj["id"]] = obj
        return deepcopy(obj)

    def get_lesson(self, lesson_id: str) -> dict | None:
        return deepcopy(self.lessons.get(lesson_id))

    def update_lesson(self, lesson_id: str, **fields) -> dict:
        lesson = self.lessons.get(lesson_id)
        if lesson is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "课堂不存在"})
        if fields.get("status") == "completed" and lesson["status"] == "in_progress":
            fields["ended_at"] = _utcnow()
            # 课后生成复习项目
            self._generate_review_items(lesson)
        lesson.update(fields)
        lesson["updated_at"] = _utcnow()
        return deepcopy(lesson)

    def get_class_lessons(self, class_id: str) -> list[dict]:
        return [deepcopy(l) for l in self.lessons.values() if l["class_id"] == class_id]

    def get_lesson_status(self, lesson_id: str) -> dict:
        lesson = self.lessons.get(lesson_id)
        if lesson is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "课堂不存在"})
        cls = self.classes.get(lesson["class_id"])
        segments_list = [s for s in self.segments.values() if s["article_id"] == lesson["article_id"]]
        total_segments = len(segments_list)
        # 按学生汇总
        student_statuses = []
        for student_id in (cls["student_user_ids"] if cls else []):
            student_evidences = [e for e in self.evidences.values() if e["lesson_id"] == lesson_id and e["student_user_id"] == student_id]
            checked_count = len(student_evidences)
            last_result = student_evidences[-1]["result"] if student_evidences else None
            needs_retry = any(e["result"] == "retry_required" for e in student_evidences)
            student_statuses.append({
                "student_user_id": student_id,
                "student_name": f"学生{student_id}",
                "checked_count": checked_count,
                "total_segments": total_segments,
                "last_result": last_result,
                "needs_retry": needs_retry,
            })
        return {
            "lesson_id": lesson_id,
            "lesson_status": lesson["status"],
            "total_segments": total_segments,
            "student_statuses": student_statuses,
        }

    # ---- 抽背证据 ----

    def create_evidence(self, institution_id: str, lesson_id: str, student_user_id: str, segment_id: str, result: str, teacher_note: str | None = None) -> dict:
        lesson = self.lessons.get(lesson_id)
        if lesson is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "课堂不存在"})
        if lesson["status"] != "in_progress":
            raise HTTPException(422, detail={"error": "INVALID_STATUS_TRANSITION", "message": "课堂已结束，无法记录新证据"})
        # 学生须在本班
        cls = self.classes.get(lesson["class_id"])
        if cls is None or student_user_id not in cls["student_user_ids"]:
            raise HTTPException(422, detail={"error": "VALIDATION_ERROR", "message": "学生不在该班级"})
        # 同一课堂+学生+片段 → 覆盖（幂等）
        for eid, e in self.evidences.items():
            if e["lesson_id"] == lesson_id and e["student_user_id"] == student_user_id and e["segment_id"] == segment_id:
                e["result"] = result
                e["teacher_note"] = teacher_note
                e["recorded_at"] = _utcnow()
                return deepcopy(e)
        obj = {
            "id": _uid(),
            "institution_id": institution_id,
            "lesson_id": lesson_id,
            "student_user_id": student_user_id,
            "segment_id": segment_id,
            "result": result,
            "teacher_note": teacher_note,
            "recorded_at": _utcnow(),
        }
        self.evidences[obj["id"]] = obj
        return deepcopy(obj)

    def get_lesson_evidences(self, lesson_id: str, student_user_id: str | None = None) -> list[dict]:
        result = []
        for e in self.evidences.values():
            if e["lesson_id"] != lesson_id:
                continue
            if student_user_id is not None and e["student_user_id"] != student_user_id:
                continue
            item = deepcopy(e)
            # 附带 segment 信息
            seg = self.segments.get(e["segment_id"])
            item["student_name"] = f"学生{e['student_user_id']}"
            item["segment_content"] = seg["content"] if seg else ""
            item["segment_type"] = seg["segment_type"] if seg else ""
            result.append(item)
        return result

    def get_evidence(self, evidence_id: str) -> dict | None:
        return deepcopy(self.evidences.get(evidence_id))

    # ---- 复习项目 ----

    def _generate_review_items(self, lesson: dict) -> None:
        """课堂结束时根据抽背证据生成复习项目。"""
        # 收集每个学生每个片段的最新证据
        latest: dict[tuple[str, str], dict] = {}
        for e in self.evidences.values():
            if e["lesson_id"] != lesson["id"]:
                continue
            key = (e["student_user_id"], e["segment_id"])
            if key not in latest or e["recorded_at"] > latest[key]["recorded_at"]:
                latest[key] = e

        today = date.today()
        for (student_id, segment_id), evidence in latest.items():
            result = evidence["result"]
            if result == "fluent":
                # 次日 cloze
                self._add_review_item(lesson["institution_id"], student_id, segment_id, evidence["id"], "cloze", "pending", today, 1)
            elif result == "hesitant":
                # 次日 cloze + 第3天 recall
                self._add_review_item(lesson["institution_id"], student_id, segment_id, evidence["id"], "cloze", "pending", today, 1)
                self._add_review_item(lesson["institution_id"], student_id, segment_id, evidence["id"], "recall", "pending", today, 3)
            elif result == "omitted":
                # 次日 recall
                self._add_review_item(lesson["institution_id"], student_id, segment_id, evidence["id"], "recall", "pending", today, 1)
            elif result == "retry_required":
                # 次日 cloze (retry) + 第3天 recall
                self._add_review_item(lesson["institution_id"], student_id, segment_id, evidence["id"], "cloze", "retry", today, 1)
                self._add_review_item(lesson["institution_id"], student_id, segment_id, evidence["id"], "recall", "pending", today, 3)

    def _add_review_item(self, institution_id: str, student_user_id: str, segment_id: str, evidence_id: str, review_type: str, status: str, base_date: date, offset_days: int) -> dict:
        from datetime import timedelta
        due = base_date + timedelta(days=offset_days)
        obj = {
            "id": _uid(),
            "institution_id": institution_id,
            "student_user_id": student_user_id,
            "segment_id": segment_id,
            "evidence_id": evidence_id,
            "review_type": review_type,
            "status": status,
            "due_date": due.isoformat(),
            "completed_at": None,
            "created_at": _utcnow(),
            "updated_at": _utcnow(),
        }
        self.review_items[obj["id"]] = obj
        return deepcopy(obj)

    def get_student_reviews(self, student_user_id: str, status_filter: str | None = None) -> list[dict]:
        result = []
        for r in self.review_items.values():
            if r["student_user_id"] != student_user_id:
                continue
            if status_filter and r["status"] != status_filter:
                continue
            item = deepcopy(r)
            seg = self.segments.get(r["segment_id"])
            ev = self.evidences.get(r["evidence_id"])
            art = None
            if seg:
                item["segment_content"] = seg["content"]
                item["segment_type"] = seg["segment_type"]
                art = self.articles.get(seg["article_id"])
            if ev:
                item["evidence_result"] = ev["result"]
            if art:
                item["article_title"] = art["title"]
                item["article_id"] = art["id"]
            result.append(item)
        return result

    def get_review(self, review_id: str) -> dict | None:
        return deepcopy(self.review_items.get(review_id))

    def update_review(self, review_id: str, **fields) -> dict:
        r = self.review_items.get(review_id)
        if r is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "复习项目不存在"})
        if "status" in fields and fields["status"] != "completed":
            raise HTTPException(422, detail={"error": "VALIDATION_ERROR", "message": "学生只能将状态设为 completed"})
        r.update(fields)
        if fields.get("status") == "completed":
            r["completed_at"] = _utcnow()
        r["updated_at"] = _utcnow()
        return deepcopy(r)

    def get_lesson_brief(self, lesson_id: str) -> dict:
        lesson = self.lessons.get(lesson_id)
        if lesson is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "课堂不存在"})
        cls = self.classes.get(lesson["class_id"])
        article = self.articles.get(lesson["article_id"])
        evidences_list = [e for e in self.evidences.values() if e["lesson_id"] == lesson_id]
        # 被检查的学生
        checked_student_ids = set(e["student_user_id"] for e in evidences_list)
        all_student_ids = set(cls["student_user_ids"]) if cls else set()
        unchecked = list(all_student_ids - checked_student_ids)
        # 结果分布
        dist = {"fluent": 0, "hesitant": 0, "omitted": 0, "retry_required": 0}
        for e in evidences_list:
            if e["result"] in dist:
                dist[e["result"]] += 1
        # 问题段落 top
        segment_retry: dict[str, int] = {}
        for e in evidences_list:
            if e["result"] == "retry_required":
                segment_retry[e["segment_id"]] = segment_retry.get(e["segment_id"], 0) + 1
        top_problems = []
        for seg_id, cnt in sorted(segment_retry.items(), key=lambda x: -x[1])[:5]:
            seg = self.segments.get(seg_id)
            top_problems.append({"segment_id": seg_id, "content": seg["content"] if seg else "", "retry_count": cnt})
        # 学生概况
        student_summaries = []
        for sid in all_student_ids:
            stu_evs = [e for e in evidences_list if e["student_user_id"] == sid]
            stu_reviews = [r for r in self.review_items.values() if r["student_user_id"] == sid and r["evidence_id"] in [e["id"] for e in stu_evs]]
            student_summaries.append({
                "student_user_id": sid,
                "student_name": f"学生{sid}",
                "evidences_recorded": len(stu_evs),
                "pending_review_count": sum(1 for r in stu_reviews if r["status"] == "pending"),
                "retry_review_count": sum(1 for r in stu_reviews if r["status"] == "retry"),
            })
        return {
            "lesson_id": lesson_id,
            "class_id": lesson["class_id"],
            "article_title": article["title"] if article else "",
            "lesson_date": lesson["lesson_date"],
            "checked_student_count": len(checked_student_ids),
            "unchecked_student_ids": unchecked,
            "total_evidences": len(evidences_list),
            "result_distribution": dist,
            "top_problem_segments": top_problems,
            "student_summaries": student_summaries,
            "parent_draft": "尊敬的家长：您好！...",
            "generated_at": _utcnow(),
        }


# ============================================================================
# 认证模拟
# ============================================================================

def _resolve_owner_from_path(store: TeachingStore, path_params: dict, user: dict, roles: tuple[str, ...]) -> bool:
    """根据路径参数解析资源所有权，判断用户是否有权访问。

    按优先级依次检查 institution_id → class_id → lesson_id → article_id → evidence_id → review_id。
    """
    # 1) 机构级别：用户属于该机构且角色匹配
    inst_id = path_params.get("institution_id")
    if inst_id and user.get("institution_id") == inst_id:
        if user.get("institution_role", "") in roles:
            return True

    # 2) 班级级别
    class_id = path_params.get("class_id")
    if class_id:
        cls = store.classes.get(class_id)
        if cls:
            if cls["teacher_user_id"] == user["id"] and "teacher" in roles:
                return True
            if user["id"] in cls["student_user_ids"] and "student" in roles:
                return True

    # 3) 课堂级别
    lesson_id = path_params.get("lesson_id")
    if lesson_id:
        lesson = store.lessons.get(lesson_id)
        if lesson:
            if lesson["teacher_user_id"] == user["id"] and "teacher" in roles:
                return True
            cls = store.classes.get(lesson["class_id"])
            if cls and user["id"] in cls["student_user_ids"] and "student" in roles:
                return True

    # 4) 文章级别 — 通过 article → class 解析
    article_id = path_params.get("article_id")
    if article_id:
        article = store.articles.get(article_id)
        if article:
            cls = store.classes.get(article["class_id"])
            if cls:
                if cls["teacher_user_id"] == user["id"] and "teacher" in roles:
                    return True
                if user["id"] in cls["student_user_ids"] and "student" in roles:
                    return True

    # 5) 证据级别 — 通过 evidence → lesson → class 解析
    evidence_id = path_params.get("evidence_id")
    if evidence_id:
        ev = store.evidences.get(evidence_id)
        if ev:
            lesson = store.lessons.get(ev["lesson_id"])
            if lesson:
                if lesson["teacher_user_id"] == user["id"] and "teacher" in roles:
                    return True
                cls = store.classes.get(lesson["class_id"])
                if cls and user["id"] in cls["student_user_ids"] and "student" in roles:
                    return True

    # 6) 复习级别
    review_id = path_params.get("review_id")
    if review_id:
        r = store.review_items.get(review_id)
        if r and r["student_user_id"] == user["id"] and "student" in roles:
            return True

    # 7) 无实体 ID 的"me"端点 — 仅要求用户持有匹配角色（数据范围由端点内部限制）
    has_entity_id = any(k in path_params for k in ("institution_id", "class_id", "lesson_id", "article_id", "evidence_id", "review_id"))
    if not has_entity_id and user.get("institution_role", "") in roles:
        return True

    return False


def require_role(*roles: str) -> Callable:
    """FastAPI Depends：要求当前用户持有指定角色之一。

    roles 格式：
    - "platform_admin"  → 全局 admin
    - "institution_admin" → 指定 institution 的机构管理员
    - "teacher"           → 指定 institution 的教师
    - "student"           → 指定 institution 的学生
    """
    def checker(request: Request) -> dict:
        user = request.app.state.test_user
        if user is None:
            raise HTTPException(401, detail={"error": "UNAUTHORIZED", "message": "未登录"})
        # platform_admin 仅由全局 admin 角色判定
        if "platform_admin" in roles and user["role"] == "admin":
            return user
        # 其他角色通过路径参数解析资源所有权
        if _resolve_owner_from_path(request.app.state.store, request.path_params, user, roles):
            return user
        raise HTTPException(403, detail={"error": "FORBIDDEN", "message": "无权限"})
    return checker


# ============================================================================
# FastAPI 测试应用构建器
# ============================================================================


def build_teaching_app(store: TeachingStore) -> FastAPI:
    """构建含教学端点的 FastAPI 测试应用。

    每个 TestClient 应有自己独立的 app 实例，通过 app.state.test_user 区分用户身份。
    """
    app = FastAPI(title="Delta Teaching API (Test)")
    app.state.store = store
    app.state.test_user = None  # 由 _make_client 在创建 TestClient 前注入

    # 让 HTTPException 的 detail dict 直接成为响应体（去掉 Starlette 的 {"detail": {...}} 包裹层）
    @app.exception_handler(HTTPException)
    async def _unwrap_http_exception(request: Request, exc: HTTPException):
        if isinstance(exc.detail, dict):
            return JSONResponse(status_code=exc.status_code, content=exc.detail)
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    # ---- 机构 Bootstrap ----

    @app.post("/api/v1/teaching/institutions")
    def api_create_institution(body: dict, user: dict = Depends(require_role("platform_admin"))):
        return store.create_institution(body["name"])

    @app.get("/api/v1/teaching/institutions/{institution_id}")
    def api_get_institution(institution_id: str, user: dict = Depends(require_role("institution_admin", "teacher", "student"))):
        inst = store.get_institution(institution_id)
        if inst is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "机构不存在"})
        return inst

    # ---- 成员管理 ----

    @app.post("/api/v1/teaching/institutions/{institution_id}/members")
    def api_add_member(institution_id: str, body: dict, user: dict = Depends(require_role("institution_admin"))):
        return store.add_member(institution_id, body["user_id"], body["institution_role"])

    @app.get("/api/v1/teaching/institutions/{institution_id}/members")
    def api_list_members(institution_id: str, user: dict = Depends(require_role("institution_admin", "teacher"))):
        items = store.get_institution_members(institution_id)
        return {"items": items, "total": len(items), "page": 1, "page_size": 50}

    # ---- 班级 ----

    @app.post("/api/v1/teaching/institutions/{institution_id}/classes")
    def api_create_class(institution_id: str, body: dict, user: dict = Depends(require_role("institution_admin", "teacher"))):
        teacher_id = body.get("teacher_user_id", user["id"])
        # 教师只能为自己创建班级
        if user.get("institution_role") == "teacher" and teacher_id != user["id"]:
            raise HTTPException(403, detail={"error": "TEACHER_MISMATCH", "message": "教师只能为自己创建班级"})
        # 校验 teacher 必须是本机构 teacher 角色
        member_role = store.get_member_role(institution_id, teacher_id)
        if member_role != "teacher":
            raise HTTPException(403, detail={"error": "NOT_INSTITUTION_TEACHER", "message": "指定用户不是本机构的教师成员"})
        return store.create_class(institution_id, body["name"], body.get("grade_label", ""), teacher_id)

    @app.get("/api/v1/teaching/institutions/{institution_id}/classes")
    def api_list_institution_classes(institution_id: str, user: dict = Depends(require_role("institution_admin", "teacher"))):
        if user.get("institution_role") == "teacher":
            items = [c for c in store.get_institution_classes(institution_id) if c["teacher_user_id"] == user["id"]]
        else:
            items = store.get_institution_classes(institution_id)
        return {"items": items, "total": len(items), "page": 1, "page_size": 20}

    @app.get("/api/v1/teaching/classes/{class_id}")
    def api_get_class(class_id: str, user: dict = Depends(require_role("institution_admin", "teacher"))):
        cls = store.get_class(class_id)
        if cls is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "班级不存在"})
        return cls

    @app.get("/api/v1/teaching/classes/{class_id}/me")
    def api_get_class_me(class_id: str, user: dict = Depends(require_role("student"))):
        cls = store.get_class(class_id)
        if cls is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "班级不存在"})
        # 返回学生视角最小信息
        teacher_name = f"教师{cls['teacher_user_id']}"
        return {
            "id": cls["id"],
            "institution_id": cls["institution_id"],
            "name": cls["name"],
            "grade_label": cls["grade_label"],
            "teacher_name": teacher_name,
            "my_role": "student",
            "created_at": cls["created_at"],
        }

    @app.post("/api/v1/teaching/classes/{class_id}/students")
    def api_add_student(class_id: str, body: dict, user: dict = Depends(require_role("institution_admin", "teacher"))):
        cls = store.get_class(class_id)
        if cls is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "班级不存在"})
        # 校验跨机构
        student_id = body["user_id"]
        if not store.user_belongs_to_institution(cls["institution_id"], student_id):
            raise HTTPException(403, detail={"error": "NOT_INSTITUTION_STUDENT", "message": "指定用户不是本机构的学生成员"})
        return store.add_student(class_id, student_id)

    # ---- 文章 ----

    @app.post("/api/v1/teaching/classes/{class_id}/articles")
    def api_create_article(class_id: str, body: dict, user: dict = Depends(require_role("teacher"))):
        cls = store.get_class(class_id)
        if cls is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "班级不存在"})
        return store.create_article(
            institution_id=cls["institution_id"],
            class_id=class_id,
            title=body["title"],
            body=body["body"],
            source_note=body.get("source_note", ""),
            lesson_date=body.get("lesson_date", date.today().isoformat()),
            teacher_user_id=user["id"],
        )

    @app.get("/api/v1/teaching/classes/{class_id}/articles")
    def api_list_articles(class_id: str, user: dict = Depends(require_role("teacher", "student"))):
        articles = store.get_class_articles(class_id)
        if user.get("institution_role") == "student":
            articles = [a for a in articles if a["status"] == "confirmed"]
        return {"items": articles, "total": len(articles), "page": 1, "page_size": 20}

    @app.get("/api/v1/teaching/articles/{article_id}")
    def api_get_article(article_id: str, user: dict = Depends(require_role("teacher", "student"))):
        article = store.get_article(article_id)
        if article is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "文章不存在"})
        if user.get("institution_role") == "student" and article["status"] != "confirmed":
            raise HTTPException(403, detail={"error": "FORBIDDEN", "message": "文章未确认"})
        return article

    @app.put("/api/v1/teaching/articles/{article_id}")
    def api_update_article(article_id: str, body: dict, user: dict = Depends(require_role("teacher"))):
        return store.update_article(article_id, **body)

    @app.put("/api/v1/teaching/articles/{article_id}/segments")
    def api_replace_segments(article_id: str, body: dict, user: dict = Depends(require_role("teacher"))):
        segments_data = body.get("segments", [])
        result = store.replace_segments(article_id, segments_data)
        return {"article_id": article_id, "segments": result}

    # ---- 课堂 ----

    @app.post("/api/v1/teaching/articles/{article_id}/lessons")
    def api_create_lesson(article_id: str, body: dict, user: dict = Depends(require_role("teacher"))):
        article = store.articles.get(article_id)
        if article is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "文章不存在"})
        return store.create_lesson(
            institution_id=article["institution_id"],
            class_id=article["class_id"],
            article_id=article_id,
            teacher_user_id=user["id"],
            lesson_date=body.get("lesson_date", date.today().isoformat()),
        )

    @app.get("/api/v1/teaching/lessons/{lesson_id}")
    def api_get_lesson(lesson_id: str, user: dict = Depends(require_role("teacher", "student"))):
        lesson = store.get_lesson(lesson_id)
        if lesson is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "课堂不存在"})
        return lesson

    @app.put("/api/v1/teaching/lessons/{lesson_id}")
    def api_update_lesson(lesson_id: str, body: dict, user: dict = Depends(require_role("teacher"))):
        return store.update_lesson(lesson_id, **body)

    @app.get("/api/v1/teaching/classes/{class_id}/lessons")
    def api_list_class_lessons(class_id: str, user: dict = Depends(require_role("teacher", "student"))):
        return {"items": store.get_class_lessons(class_id), "total": len(store.get_class_lessons(class_id)), "page": 1, "page_size": 20}

    @app.get("/api/v1/teaching/lessons/{lesson_id}/status")
    def api_get_lesson_status(lesson_id: str, user: dict = Depends(require_role("teacher"))):
        return store.get_lesson_status(lesson_id)

    # ---- 抽背证据 ----

    @app.post("/api/v1/teaching/lessons/{lesson_id}/evidences")
    def api_create_evidence(lesson_id: str, body: dict, user: dict = Depends(require_role("teacher"))):
        lesson = store.get_lesson(lesson_id)
        if lesson is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "课堂不存在"})
        # 校验 result 枚举
        valid_results = {"fluent", "hesitant", "omitted", "retry_required"}
        if body["result"] not in valid_results:
            raise HTTPException(422, detail={"error": "VALIDATION_ERROR", "message": f"result 须为 {valid_results} 之一"})
        # 校验 teacher_note 长度
        note = body.get("teacher_note")
        if note and len(note) > 500:
            raise HTTPException(422, detail={"error": "VALIDATION_ERROR", "message": "备注不超过 500 字符"})
        return store.create_evidence(
            institution_id=lesson["institution_id"],
            lesson_id=lesson_id,
            student_user_id=body["student_user_id"],
            segment_id=body["segment_id"],
            result=body["result"],
            teacher_note=note,
        )

    @app.get("/api/v1/teaching/lessons/{lesson_id}/evidences")
    def api_list_evidences(lesson_id: str, user: dict = Depends(require_role("teacher", "student"))):
        filter_student = None
        if user.get("institution_role") == "student":
            filter_student = user["id"]
        items = store.get_lesson_evidences(lesson_id, student_user_id=filter_student)
        return {"items": items, "total": len(items), "page": 1, "page_size": 50}

    @app.get("/api/v1/teaching/evidences/{evidence_id}")
    def api_get_evidence(evidence_id: str, user: dict = Depends(require_role("teacher", "student"))):
        ev = store.get_evidence(evidence_id)
        if ev is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "证据不存在"})
        if user.get("institution_role") == "student" and ev["student_user_id"] != user["id"]:
            raise HTTPException(403, detail={"error": "FORBIDDEN", "message": "无权查看其他学生的证据"})
        return ev

    # ---- 复习项目 ----

    @app.get("/api/v1/teaching/students/me/reviews")
    def api_get_my_reviews(status: str | None = None, user: dict = Depends(require_role("student"))):
        items = store.get_student_reviews(user["id"], status_filter=status)
        return {"items": items, "total": len(items), "page": 1, "page_size": 20}

    @app.get("/api/v1/teaching/classes/{class_id}/reviews")
    def api_get_class_reviews(class_id: str, user: dict = Depends(require_role("teacher"))):
        cls = store.get_class(class_id)
        if cls is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "班级不存在"})
        items = [r for r in store.review_items.values() if r["institution_id"] == cls["institution_id"]]
        return {"items": items, "total": len(items), "page": 1, "page_size": 20}

    @app.put("/api/v1/teaching/reviews/{review_id}")
    def api_update_review(review_id: str, body: dict, user: dict = Depends(require_role("student"))):
        r = store.get_review(review_id)
        if r is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "复习项目不存在"})
        if r["student_user_id"] != user["id"]:
            raise HTTPException(403, detail={"error": "FORBIDDEN", "message": "只能更新自己的复习项目"})
        return store.update_review(review_id, **body)

    # ---- 课后简报 ----

    @app.get("/api/v1/teaching/lessons/{lesson_id}/brief")
    def api_get_lesson_brief(lesson_id: str, user: dict = Depends(require_role("teacher"))):
        return store.get_lesson_brief(lesson_id)

    # ---- 抽背建议 ----

    @app.get("/api/v1/teaching/lessons/{lesson_id}/suggestions")
    def api_get_suggestions(lesson_id: str, strategy: str = "unchecked_first", user: dict = Depends(require_role("teacher"))):
        lesson = store.lessons.get(lesson_id)
        if lesson is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "课堂不存在"})
        return {"suggestions": [], "strategy": strategy, "total_remaining": 0}

    return app


# ============================================================================
# 种子数据 fixtures
# ============================================================================


@pytest.fixture
def store() -> TeachingStore:
    """空 TeachingStore。"""
    return TeachingStore()


@pytest.fixture
def seed_data(store: TeachingStore) -> dict[str, Any]:
    """创建验收测试所需的完整种子数据。

    返回包含所有实体 ID 的字典。
    """
    # 机构
    inst_a = store.create_institution("阳光英语培训中心")
    inst_b = store.create_institution("蓝海英语教育")

    # 用户 ID（不通过 store 管理，只是 ID 字符串）
    u_admin = "u_admin"
    u_inst_admin_a = "u_inst_admin_a"
    u_teacher_a = "u_teacher_a"
    u_teacher_b = "u_teacher_b"
    stu_ids_a = [f"u_stu_a{i}" for i in range(1, 9)]  # 8 人
    stu_ids_b = ["u_stu_b1"]

    # 机构 A 成员关系
    store.add_member(inst_a["id"], u_inst_admin_a, "institution_admin")
    store.add_member(inst_a["id"], u_teacher_a, "teacher")
    for sid in stu_ids_a:
        store.add_member(inst_a["id"], sid, "student")
    # 机构 B 成员关系
    store.add_member(inst_b["id"], u_teacher_b, "teacher")
    for sid in stu_ids_b:
        store.add_member(inst_b["id"], sid, "student")

    # 班级 A（6 人）
    class_a = store.create_class(inst_a["id"], "初二英语A班", "八年级", u_teacher_a)
    for sid in stu_ids_a[:6]:
        store.add_student(class_a["id"], sid)

    # 班级 B
    class_b = store.create_class(inst_b["id"], "初一英语B班", "七年级", u_teacher_b)
    store.add_student(class_b["id"], stu_ids_b[0])

    # 文章（confirmed）
    article_a1 = store.create_article(
        inst_a["id"], class_a["id"],
        "Lesson 1: A Private Conversation",
        "Last week I went to the theatre. I had a very good seat. The play was very interesting. I did not enjoy it. A young man and a young woman were sitting behind me. They were talking loudly. I got very angry. I could not hear the actors. I turned round. I looked at the man and the woman angrily. They did not pay any attention. In the end, I could not bear it. I turned round again. 'I can't hear a word!' I said angrily. 'It's none of your business,' the young man said rudely. 'This is a private conversation!'",
        "新概念英语第二册第1课，已获授权",
        "2026-07-26",
        u_teacher_a,
    )
    # 添加 8 个 segments 并确认
    seg_data = [
        {"segment_type": "paragraph", "content": "Last week I went to the theatre.", "sort_order": 1},
        {"segment_type": "key_sentence", "content": "I had a very good seat.", "sort_order": 2},
        {"segment_type": "key_sentence", "content": "The play was very interesting.", "sort_order": 3},
        {"segment_type": "key_sentence", "content": "They were talking loudly.", "sort_order": 4},
        {"segment_type": "vocabulary", "content": "theatre", "sort_order": 5},
        {"segment_type": "key_sentence", "content": "I looked at the man and the woman angrily.", "sort_order": 6},
        {"segment_type": "vocabulary", "content": "bear", "sort_order": 7},
        {"segment_type": "key_sentence", "content": "It's none of your business.", "sort_order": 8},
    ]
    store.replace_segments(article_a1["id"], seg_data)
    store.update_article(article_a1["id"], status="confirmed")

    # 课堂 A（in_progress）
    lesson_a1 = store.create_lesson(inst_a["id"], class_a["id"], article_a1["id"], u_teacher_a, "2026-07-26")

    return {
        "inst_a": inst_a,
        "inst_b": inst_b,
        "u_admin": u_admin,
        "u_inst_admin_a": u_inst_admin_a,
        "u_teacher_a": u_teacher_a,
        "u_teacher_b": u_teacher_b,
        "stu_ids_a": stu_ids_a,
        "stu_ids_b": stu_ids_b,
        "class_a": class_a,
        "class_b": class_b,
        "article_a1": article_a1,
        "lesson_a1": lesson_a1,
    }


# ============================================================================
# 角色化 TestClient fixtures
# ============================================================================


def _make_client(store: TeachingStore, user: dict | None) -> TestClient:
    """构建带指定用户身份的 TestClient。

    每个 client 有独立的 FastAPI app 实例，通过 app.state.test_user 区分用户，
    避免 fixture 之间通过模块全局变量互相覆盖。
    """
    app = build_teaching_app(store)
    app.state.test_user = user
    return TestClient(app)


@pytest.fixture
def client_admin(store: TeachingStore, seed_data: dict) -> TestClient:
    """以 platform_admin 身份发请求。"""
    return _make_client(store, {"id": seed_data["u_admin"], "role": "admin", "username": "admin"})


@pytest.fixture
def client_inst_admin(store: TeachingStore, seed_data: dict) -> TestClient:
    """以机构 A 管理员身份发请求。"""
    return _make_client(store, {
        "id": seed_data["u_inst_admin_a"],
        "role": "user",
        "username": "李校长",
        "institution_id": seed_data["inst_a"]["id"],
        "institution_role": "institution_admin",
    })


@pytest.fixture
def client_teacher_a(store: TeachingStore, seed_data: dict) -> TestClient:
    """以机构 A 教师（王老师）身份发请求。"""
    return _make_client(store, {
        "id": seed_data["u_teacher_a"],
        "role": "user",
        "username": "王老师",
        "institution_id": seed_data["inst_a"]["id"],
        "institution_role": "teacher",
    })


@pytest.fixture
def client_teacher_b(store: TeachingStore, seed_data: dict) -> TestClient:
    """以机构 B 教师身份发请求。"""
    return _make_client(store, {
        "id": seed_data["u_teacher_b"],
        "role": "user",
        "username": "张老师",
        "institution_id": seed_data["inst_b"]["id"],
        "institution_role": "teacher",
    })


@pytest.fixture
def client_stu_a1(store: TeachingStore, seed_data: dict) -> TestClient:
    """以机构 A 学生 1（张三）身份发请求。"""
    return _make_client(store, {
        "id": seed_data["stu_ids_a"][0],
        "role": "user",
        "username": "张三",
        "institution_id": seed_data["inst_a"]["id"],
        "institution_role": "student",
    })


@pytest.fixture
def client_stu_a2(store: TeachingStore, seed_data: dict) -> TestClient:
    """以机构 A 学生 2（李四）身份发请求。"""
    return _make_client(store, {
        "id": seed_data["stu_ids_a"][1],
        "role": "user",
        "username": "李四",
        "institution_id": seed_data["inst_a"]["id"],
        "institution_role": "student",
    })


@pytest.fixture
def client_stu_b1(store: TeachingStore, seed_data: dict) -> TestClient:
    """以机构 B 学生 1 身份发请求。"""
    return _make_client(store, {
        "id": seed_data["stu_ids_b"][0],
        "role": "user",
        "username": "赵六",
        "institution_id": seed_data["inst_b"]["id"],
        "institution_role": "student",
    })
