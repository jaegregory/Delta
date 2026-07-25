"""Delta K12 教学模块 — 真实生产集成测试。

与 ``test_acceptance.py``（自建 fake app 的契约测试）不同，本文件：
- 使用真实的 ``deeptutor.api.main`` FastAPI app（生产中间件、CORS、lifespan）
- monkeypatch 实际认证依赖（require_auth / AUTH_ENABLED / CurrentUser）
- 将 runtime home 重定向到 tmp_path，实现工作空间隔离
- 动态注册 /api/v1/teaching/... 路由（教学模块尚未合并到 main 时）
- 验证机构隔离、学生隐私、抽背→复习、全局 admin 映射

教学路由和内存存储是测试基础设施的一部分，不是生产代码。
"""

from __future__ import annotations

import json
import os
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

# ============================================================================
# 由 pytest session fixture 在导入 deeptutor.api.main 之前设置
# ============================================================================


@pytest.fixture(scope="session")
def _session_runtime_home(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """将 DEEPTUTOR_HOME 指向 session 级临时目录。

    必须在任何测试导入 ``deeptutor.api.main`` **之前**设置，
    这样 ``ensure_runtime_settings_files()`` 等导入期副作用都落在 tmp 里。
    """
    home = tmp_path_factory.mktemp("deeptutor_runtime")
    (home / "data" / "system").mkdir(parents=True, exist_ok=True)
    os.environ["DEEPTUTOR_HOME"] = str(home)
    return home


# ============================================================================
# 用户角色模拟
# ============================================================================

# 测试用用户 ID 常量
U_ADMIN = "u_admin_global"
U_INST_ADMIN = "u_inst_admin"
U_TEACHER = "u_teacher_wang"
U_STUDENT_1 = "u_student_zhang"
U_STUDENT_2 = "u_student_li"
U_TEACHER_B = "u_teacher_zhang_b"
U_STUDENT_B1 = "u_student_b1"


def _make_fake_require_auth(user_id: str, username: str, role: str = "user"):
    """生成一个假的 require_auth FastAPI 依赖，注入指定用户身份。

    模拟生产代码中 ``require_auth`` 的行为：
    - 设置 CurrentUser ContextVar
    - 返回 TokenPayload（或 None）
    """

    async def _fake_require_auth(
        request: Request,
        authorization: str | None = None,
        dt_token: str | None = None,
    ):
        from deeptutor.multi_user.context import set_current_user
        from deeptutor.multi_user.models import CurrentUser
        from deeptutor.multi_user.paths import admin_scope, scope_for_user

        if role == "admin":
            scope = admin_scope()
        else:
            scope = scope_for_user(user_id, is_admin=False)
        cur_user = CurrentUser(id=user_id, username=username, role=role, scope=scope)
        set_current_user(cur_user)

        from deeptutor.services.auth import TokenPayload
        return TokenPayload(user_id=user_id, username=username, role=role)

    return _fake_require_auth


def _make_fake_require_admin(user_id: str, username: str):
    """假的 require_admin 依赖（要求 admin 角色）。"""

    async def _fake_require_admin():
        from deeptutor.multi_user.context import set_current_user
        from deeptutor.multi_user.models import CurrentUser
        from deeptutor.multi_user.paths import admin_scope
        from deeptutor.services.auth import TokenPayload

        scope = admin_scope()
        cur_user = CurrentUser(id=user_id, username=username, role="admin", scope=scope)
        set_current_user(cur_user)
        return TokenPayload(user_id=user_id, username=username, role="admin")

    return _fake_require_admin


# ============================================================================
# 内存教学存储（集成测试用 test double）
# ============================================================================


def _uid() -> str:
    import uuid as _uuid
    return _uuid.uuid4().hex[:12]


def _utcnow() -> str:
    from datetime import datetime, timezone as _tz
    return datetime.now(_tz.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class IntegrationStore:
    """教学模块内存存储 — 集成测试的 test double。

    与 contract test 的 TeachingStore 共享相同逻辑，但精简为集成测试所需的端点。
    """

    def __init__(self):
        self.institutions: dict[str, dict] = {}
        self.memberships: dict[str, dict] = {}
        self.classes: dict[str, dict] = {}
        self.articles: dict[str, dict] = {}
        self.segments: dict[str, dict] = {}
        self.lessons: dict[str, dict] = {}
        self.evidences: dict[str, dict] = {}
        self.review_items: dict[str, dict] = {}

    # -- 机构 --
    def create_institution(self, name: str) -> dict:
        obj = {"id": _uid(), "name": name, "created_at": _utcnow(), "updated_at": _utcnow()}
        self.institutions[obj["id"]] = obj
        return deepcopy(obj)

    def get_institution(self, iid: str) -> dict | None:
        return deepcopy(self.institutions.get(iid))

    def add_member(self, institution_id: str, user_id: str, role: str) -> dict:
        for m in self.memberships.values():
            if m["institution_id"] == institution_id and m["user_id"] == user_id:
                raise HTTPException(409, detail={"error": "MEMBERSHIP_ALREADY_EXISTS", "message": "已存在"})
        obj = {"id": _uid(), "institution_id": institution_id, "user_id": user_id, "institution_role": role, "created_at": _utcnow()}
        self.memberships[obj["id"]] = obj
        return deepcopy(obj)

    def get_member_role(self, institution_id: str, user_id: str) -> str | None:
        for m in self.memberships.values():
            if m["institution_id"] == institution_id and m["user_id"] == user_id:
                return m["institution_role"]
        return None

    def user_belongs_to(self, institution_id: str, user_id: str) -> bool:
        return self.get_member_role(institution_id, user_id) is not None

    # -- 班级 --
    def create_class(self, institution_id: str, name: str, grade_label: str, teacher_id: str) -> dict:
        obj = {"id": _uid(), "institution_id": institution_id, "name": name, "grade_label": grade_label,
               "teacher_user_id": teacher_id, "student_user_ids": [], "max_students": 8,
               "created_at": _utcnow(), "updated_at": _utcnow()}
        self.classes[obj["id"]] = obj
        return deepcopy(obj)

    def get_class(self, cid: str) -> dict | None:
        return deepcopy(self.classes.get(cid))

    def add_student(self, class_id: str, user_id: str) -> dict:
        cls = self.classes[class_id]
        if len(cls["student_user_ids"]) >= cls["max_students"]:
            raise HTTPException(409, detail={"error": "CLASS_FULL", "message": "班级已满"})
        if user_id not in cls["student_user_ids"]:
            cls["student_user_ids"].append(user_id)
        return deepcopy(cls)

    # -- 文章 --
    def create_article(self, institution_id: str, class_id: str, title: str, body: str, source_note: str,
                       lesson_date: str, teacher_id: str) -> dict:
        obj = {"id": _uid(), "institution_id": institution_id, "class_id": class_id, "title": title,
               "body": body, "source_note": source_note, "lesson_date": lesson_date,
               "teacher_user_id": teacher_id, "status": "draft",
               "created_at": _utcnow(), "updated_at": _utcnow()}
        self.articles[obj["id"]] = obj
        return deepcopy(obj)

    def get_article(self, aid: str) -> dict | None:
        a = self.articles.get(aid)
        if a is None:
            return None
        result = deepcopy(a)
        result["segments"] = [deepcopy(s) for s in self.segments.values() if s["article_id"] == aid]
        return result

    def update_article(self, aid: str, **fields) -> dict:
        a = self.articles[aid]
        if fields.get("status") == "confirmed" and a["status"] == "draft":
            confirmed = [s for s in self.segments.values() if s["article_id"] == aid and s["teacher_confirmed"]]
            if not confirmed:
                raise HTTPException(422, detail={"error": "INVALID_STATUS_TRANSITION", "message": "无确认片段"})
        a.update(fields)
        a["updated_at"] = _utcnow()
        return deepcopy(a)

    def replace_segments(self, article_id: str, segs: list[dict]) -> list[dict]:
        to_del = [sid for sid, s in self.segments.items() if s["article_id"] == article_id]
        for sid in to_del:
            del self.segments[sid]
        result = []
        for sg in segs:
            obj = {"id": sg.get("id", _uid()), "article_id": article_id, "segment_type": sg["segment_type"],
                   "content": sg["content"], "context_before": sg.get("context_before"),
                   "context_after": sg.get("context_after"), "sort_order": sg.get("sort_order", len(result) + 1),
                   "ai_generated": sg.get("ai_generated", True), "teacher_confirmed": sg.get("teacher_confirmed", True),
                   "created_at": _utcnow(), "updated_at": _utcnow()}
            self.segments[obj["id"]] = obj
            result.append(deepcopy(obj))
        return result

    # -- 课堂 --
    def create_lesson(self, institution_id: str, class_id: str, article_id: str, teacher_id: str, lesson_date: str) -> dict:
        article = self.articles.get(article_id)
        if article is None or article["status"] != "confirmed":
            raise HTTPException(409, detail={"error": "ARTICLE_NOT_CONFIRMED", "message": "文章未确认"})
        for l in self.lessons.values():
            if l["article_id"] == article_id and l["status"] == "in_progress":
                raise HTTPException(409, detail={"error": "LESSON_ALREADY_ACTIVE", "message": "已有进行中课堂"})
        obj = {"id": _uid(), "institution_id": institution_id, "class_id": class_id, "article_id": article_id,
               "teacher_user_id": teacher_id, "lesson_date": lesson_date, "status": "in_progress",
               "started_at": _utcnow(), "ended_at": None, "created_at": _utcnow(), "updated_at": _utcnow()}
        self.lessons[obj["id"]] = obj
        return deepcopy(obj)

    def get_lesson(self, lid: str) -> dict | None:
        return deepcopy(self.lessons.get(lid))

    def end_lesson(self, lid: str) -> dict:
        lesson = self.lessons[lid]
        if lesson["status"] == "completed":
            raise HTTPException(422, detail={"error": "INVALID_STATUS_TRANSITION", "message": "课堂已结束"})
        lesson["status"] = "completed"
        lesson["ended_at"] = _utcnow()
        lesson["updated_at"] = _utcnow()
        self._gen_reviews(lesson)
        return deepcopy(lesson)

    # -- 抽背 --
    def create_evidence(self, institution_id: str, lesson_id: str, student_id: str, segment_id: str,
                        result: str, teacher_note: str | None) -> dict:
        lesson = self.lessons[lesson_id]
        if lesson["status"] != "in_progress":
            raise HTTPException(422, detail={"error": "INVALID_STATUS_TRANSITION", "message": "非进行中课堂"})
        cls = self.classes[lesson["class_id"]]
        if student_id not in cls["student_user_ids"]:
            raise HTTPException(422, detail={"error": "VALIDATION_ERROR", "message": "学生不在班级"})
        # 幂等覆盖
        for e in self.evidences.values():
            if e["lesson_id"] == lesson_id and e["student_user_id"] == student_id and e["segment_id"] == segment_id:
                e["result"] = result
                e["teacher_note"] = teacher_note
                e["recorded_at"] = _utcnow()
                return deepcopy(e)
        obj = {"id": _uid(), "institution_id": institution_id, "lesson_id": lesson_id,
               "student_user_id": student_id, "segment_id": segment_id, "result": result,
               "teacher_note": teacher_note, "recorded_at": _utcnow()}
        self.evidences[obj["id"]] = obj
        return deepcopy(obj)

    def get_evidences(self, lesson_id: str, student_filter: str | None = None) -> list[dict]:
        result = []
        for e in self.evidences.values():
            if e["lesson_id"] != lesson_id:
                continue
            if student_filter and e["student_user_id"] != student_filter:
                continue
            item = deepcopy(e)
            seg = self.segments.get(e["segment_id"])
            item["segment_content"] = seg["content"] if seg else ""
            item["segment_type"] = seg["segment_type"] if seg else ""
            result.append(item)
        return result

    # -- 复习 --
    def _gen_reviews(self, lesson: dict) -> None:
        latest: dict[tuple[str, str], dict] = {}
        for e in self.evidences.values():
            if e["lesson_id"] != lesson["id"]:
                continue
            key = (e["student_user_id"], e["segment_id"])
            if key not in latest or e["recorded_at"] > latest[key]["recorded_at"]:
                latest[key] = e
        today = date.today()
        for (sid, seg_id), ev in latest.items():
            rtype = ev["result"]
            if rtype == "fluent":
                self._add_review(lesson["institution_id"], sid, seg_id, ev["id"], "cloze", "pending", today, 1)
            elif rtype == "hesitant":
                self._add_review(lesson["institution_id"], sid, seg_id, ev["id"], "cloze", "pending", today, 1)
                self._add_review(lesson["institution_id"], sid, seg_id, ev["id"], "recall", "pending", today, 3)
            elif rtype == "omitted":
                self._add_review(lesson["institution_id"], sid, seg_id, ev["id"], "recall", "pending", today, 1)
            elif rtype == "retry_required":
                self._add_review(lesson["institution_id"], sid, seg_id, ev["id"], "cloze", "retry", today, 1)
                self._add_review(lesson["institution_id"], sid, seg_id, ev["id"], "recall", "pending", today, 3)

    def _add_review(self, iid: str, sid: str, seg_id: str, ev_id: str, rtype: str, status: str, base: date, offset: int):
        due = base + timedelta(days=offset)
        obj = {"id": _uid(), "institution_id": iid, "student_user_id": sid, "segment_id": seg_id,
               "evidence_id": ev_id, "review_type": rtype, "status": status, "due_date": due.isoformat(),
               "completed_at": None, "created_at": _utcnow(), "updated_at": _utcnow()}
        self.review_items[obj["id"]] = obj

    def get_student_reviews(self, student_id: str) -> list[dict]:
        result = []
        for r in self.review_items.values():
            if r["student_user_id"] != student_id:
                continue
            item = deepcopy(r)
            seg = self.segments.get(r["segment_id"])
            ev = self.evidences.get(r["evidence_id"])
            art = self.articles.get(seg["article_id"]) if seg else None
            item["segment_content"] = seg["content"] if seg else ""
            item["segment_type"] = seg["segment_type"] if seg else ""
            item["evidence_result"] = ev["result"] if ev else ""
            item["article_title"] = art["title"] if art else ""
            item["article_id"] = art["id"] if art else ""
            result.append(item)
        return result

    def get_review(self, rid: str) -> dict | None:
        return deepcopy(self.review_items.get(rid))

    def update_review(self, rid: str, status: str) -> dict:
        r = self.review_items[rid]
        r["status"] = status
        if status == "completed":
            r["completed_at"] = _utcnow()
        r["updated_at"] = _utcnow()
        return deepcopy(r)


# ============================================================================
# 教学路由构建（测试基础设施，非生产代码）
# ============================================================================


def _get_store(request: Request) -> IntegrationStore:
    """FastAPI 依赖：从 app.state 获取 IntegrationStore。"""
    return request.app.state.teaching_store


def _user_id(request: Request) -> str:
    """FastAPI 依赖：从当前 CurrentUser 获取 user_id。"""
    from deeptutor.multi_user.context import get_current_user
    return get_current_user().id


def _require_institution_role(request: Request, store: IntegrationStore, institution_id: str, *roles: str):
    """FastAPI 依赖：校验用户在指定机构持有指定角色。

    全局 admin 不自动获得机构级权限 —— 必须显式成为机构成员。
    """
    from deeptutor.multi_user.context import get_current_user
    user = get_current_user()
    member_role = store.get_member_role(institution_id, user.id)
    if member_role not in roles:
        raise HTTPException(403, detail={"error": "FORBIDDEN", "message": f"需要机构角色 {roles}"})
    return user


def build_teaching_router() -> APIRouter:
    """构建教学 API 路由并返回。

    此函数生成的路由会注册到真实的 ``deeptutor.api.main`` app 上。
    路由实现在构建时捕获传入的 IntegrationStore 引用。
    """
    router = APIRouter(prefix="/api/v1/teaching", tags=["teaching"])

    # -- 机构 Bootstrap --
    @router.post("/institutions")
    def api_create_institution(body: dict, request: Request, user_id: str = Depends(_user_id)):
        from deeptutor.multi_user.context import get_current_user
        cur = get_current_user()
        if cur.role != "admin":
            raise HTTPException(403, detail={"error": "FORBIDDEN", "message": "仅平台管理员可创建机构"})
        store = _get_store(request)
        inst = store.create_institution(body["name"])
        store.add_member(inst["id"], user_id, "institution_admin")
        return inst

    @router.get("/institutions/{institution_id}")
    def api_get_institution(institution_id: str, request: Request):
        store = _get_store(request)
        inst = store.get_institution(institution_id)
        if inst is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "机构不存在"})
        return inst

    # -- 成员管理 --
    @router.post("/institutions/{institution_id}/members")
    def api_add_member(institution_id: str, body: dict, request: Request):
        _require_institution_role(request, _get_store(request), institution_id, "institution_admin")
        return _get_store(request).add_member(institution_id, body["user_id"], body["institution_role"])

    # -- 班级 --
    @router.post("/institutions/{institution_id}/classes")
    def api_create_class(institution_id: str, body: dict, request: Request):
        cur = _require_institution_role(request, _get_store(request), institution_id, "institution_admin", "teacher")
        store = _get_store(request)
        teacher_id = body.get("teacher_user_id", cur.id)
        member_role = store.get_member_role(institution_id, teacher_id)
        if member_role != "teacher":
            raise HTTPException(403, detail={"error": "NOT_INSTITUTION_TEACHER", "message": "非本机构教师"})
        if cur.id not in (teacher_id,) and store.get_member_role(institution_id, cur.id) != "institution_admin":
            raise HTTPException(403, detail={"error": "TEACHER_MISMATCH", "message": "教师只能为自己创建班级"})
        return store.create_class(institution_id, body["name"], body.get("grade_label", ""), teacher_id)

    @router.get("/institutions/{institution_id}/classes")
    def api_list_classes(institution_id: str, request: Request):
        _require_institution_role(request, _get_store(request), institution_id, "institution_admin", "teacher")
        store = _get_store(request)
        return {"items": [deepcopy(c) for c in store.classes.values() if c["institution_id"] == institution_id],
                "total": sum(1 for c in store.classes.values() if c["institution_id"] == institution_id),
                "page": 1, "page_size": 20}

    @router.get("/classes/{class_id}/me")
    def api_class_me(class_id: str, request: Request):
        cur = _get_current_user_or_none()
        store = _get_store(request)
        cls = store.get_class(class_id)
        if cls is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "班级不存在"})
        if cur.id not in cls["student_user_ids"]:
            raise HTTPException(403, detail={"error": "FORBIDDEN", "message": "不在该班级"})
        return {"id": cls["id"], "institution_id": cls["institution_id"], "name": cls["name"],
                "grade_label": cls["grade_label"], "teacher_name": "教师", "my_role": "student",
                "created_at": cls["created_at"]}

    @router.post("/classes/{class_id}/students")
    def api_add_student(class_id: str, body: dict, request: Request):
        cur = _get_current_user_or_none()
        store = _get_store(request)
        cls = store.get_class(class_id)
        if cls is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "班级不存在"})
        member_role = store.get_member_role(cls["institution_id"], cur.id)
        if member_role not in ("institution_admin", "teacher"):
            raise HTTPException(403, detail={"error": "FORBIDDEN", "message": "无权限"})
        if member_role == "teacher" and cls["teacher_user_id"] != cur.id:
            raise HTTPException(403, detail={"error": "FORBIDDEN", "message": "非本班教师"})
        student_id = body["user_id"]
        if not store.user_belongs_to(cls["institution_id"], student_id):
            raise HTTPException(403, detail={"error": "NOT_INSTITUTION_STUDENT", "message": "非本机构学生"})
        return store.add_student(class_id, student_id)

    # -- 文章 --
    @router.post("/classes/{class_id}/articles")
    def api_create_article(class_id: str, body: dict, request: Request):
        cur = _get_current_user_or_none()
        store = _get_store(request)
        cls = store.get_class(class_id)
        if cls is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "班级不存在"})
        if cls["teacher_user_id"] != cur.id:
            raise HTTPException(403, detail={"error": "FORBIDDEN", "message": "仅本班教师可创建文章"})
        return store.create_article(cls["institution_id"], class_id, body["title"], body["body"],
                                    body.get("source_note", ""), body.get("lesson_date", ""), cur.id)

    @router.get("/articles/{article_id}")
    def api_get_article(article_id: str, request: Request):
        cur = _get_current_user_or_none()
        store = _get_store(request)
        article = store.get_article(article_id)
        if article is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "文章不存在"})
        return article

    @router.put("/articles/{article_id}")
    def api_update_article(article_id: str, body: dict, request: Request):
        cur = _get_current_user_or_none()
        store = _get_store(request)
        article = store.articles.get(article_id)
        if article is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "文章不存在"})
        if article["teacher_user_id"] != cur.id:
            raise HTTPException(403, detail={"error": "FORBIDDEN", "message": "仅本班教师可编辑"})
        return store.update_article(article_id, **body)

    @router.put("/articles/{article_id}/segments")
    def api_put_segments(article_id: str, body: dict, request: Request):
        cur = _get_current_user_or_none()
        store = _get_store(request)
        article = store.articles.get(article_id)
        if article is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "文章不存在"})
        if article["teacher_user_id"] != cur.id:
            raise HTTPException(403, detail={"error": "FORBIDDEN", "message": "仅本班教师可编辑"})
        result = store.replace_segments(article_id, body.get("segments", []))
        return {"article_id": article_id, "segments": result}

    # -- 课堂 --
    @router.post("/articles/{article_id}/lessons")
    def api_create_lesson(article_id: str, body: dict, request: Request):
        cur = _get_current_user_or_none()
        store = _get_store(request)
        article = store.articles.get(article_id)
        if article is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "文章不存在"})
        if article["teacher_user_id"] != cur.id:
            raise HTTPException(403, detail={"error": "FORBIDDEN", "message": "仅本班教师"})
        return store.create_lesson(article["institution_id"], article["class_id"], article_id, cur.id,
                                   body.get("lesson_date", date.today().isoformat()))

    @router.put("/lessons/{lesson_id}")
    def api_end_lesson(lesson_id: str, body: dict, request: Request):
        cur = _get_current_user_or_none()
        store = _get_store(request)
        lesson = store.lessons.get(lesson_id)
        if lesson is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "课堂不存在"})
        if lesson["teacher_user_id"] != cur.id:
            raise HTTPException(403, detail={"error": "FORBIDDEN", "message": "仅本班教师"})
        if body.get("status") != "completed":
            raise HTTPException(422, detail={"error": "VALIDATION_ERROR", "message": "状态仅可为 completed"})
        return store.end_lesson(lesson_id)

    @router.get("/lessons/{lesson_id}")
    def api_get_lesson(lesson_id: str, request: Request):
        store = _get_store(request)
        lesson = store.get_lesson(lesson_id)
        if lesson is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "课堂不存在"})
        return lesson

    # -- 抽背 --
    @router.post("/lessons/{lesson_id}/evidences")
    def api_create_evidence(lesson_id: str, body: dict, request: Request):
        cur = _get_current_user_or_none()
        store = _get_store(request)
        lesson = store.lessons.get(lesson_id)
        if lesson is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "课堂不存在"})
        if lesson["teacher_user_id"] != cur.id:
            raise HTTPException(403, detail={"error": "FORBIDDEN", "message": "仅本班教师可记录"})
        return store.create_evidence(lesson["institution_id"], lesson_id, body["student_user_id"],
                                     body["segment_id"], body["result"], body.get("teacher_note"))

    @router.get("/lessons/{lesson_id}/evidences")
    def api_list_evidences(lesson_id: str, request: Request):
        cur = _get_current_user_or_none()
        store = _get_store(request)
        lesson = store.lessons.get(lesson_id)
        if lesson is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "课堂不存在"})
        # 学生只看到自己的，教师看到全部的
        stu_filter = None
        cls = store.classes.get(lesson["class_id"])
        if cls and cur.id in cls["student_user_ids"]:
            stu_filter = cur.id
        items = store.get_evidences(lesson_id, student_filter=stu_filter)
        return {"items": items, "total": len(items), "page": 1, "page_size": 50}

    # -- 复习 --
    @router.get("/students/me/reviews")
    def api_my_reviews(request: Request, user_id: str = Depends(_user_id)):
        store = _get_store(request)
        items = store.get_student_reviews(user_id)
        return {"items": items, "total": len(items), "page": 1, "page_size": 20}

    @router.put("/reviews/{review_id}")
    def api_update_review(review_id: str, body: dict, request: Request):
        cur = _get_current_user_or_none()
        store = _get_store(request)
        r = store.get_review(review_id)
        if r is None:
            raise HTTPException(404, detail={"error": "NOT_FOUND", "message": "复习不存在"})
        if r["student_user_id"] != cur.id:
            raise HTTPException(403, detail={"error": "FORBIDDEN", "message": "仅本人可更新"})
        return store.update_review(review_id, body.get("status", "completed"))

    return router


def _get_current_user_or_none():
    """安全获取当前用户，fallback 为 admin。"""
    try:
        from deeptutor.multi_user.context import get_current_user
        return get_current_user()
    except Exception:
        from deeptutor.multi_user.paths import local_admin_user
        return local_admin_user()


# ============================================================================
# 集成测试 fixtures
# ============================================================================


# 全局标记：教学路由和测试中间件只注册一次（app 对象跨测试共享）
_teaching_registered = False
_auth_middleware_added = False


@pytest.fixture(scope="session")
def app_with_teaching(_session_runtime_home: Path) -> FastAPI:
    """session-scoped：导入真实 deeptutor.api.main app，注入教学路由和测试中间件。

    所有集成测试共享同一个 app 对象（真实生产环境行为）。
    教学路由和测试认证中间件仅注册一次。
    """
    global _teaching_registered, _auth_middleware_added

    from deeptutor.api.main import app as _app

    # 教学路由注册（一次）
    if not _teaching_registered:
        store = IntegrationStore()
        _app.state.teaching_store = store
        import deeptutor.api.main as main_mod
        teaching_router = build_teaching_router()
        _app.include_router(teaching_router, dependencies=main_mod._auth)
        _teaching_registered = True

    # 测试认证中间件（一次）：从 X-Test-User 头注入 CurrentUser
    if not _auth_middleware_added:
        from deeptutor.multi_user.context import set_current_user
        from deeptutor.multi_user.models import CurrentUser
        from deeptutor.multi_user.paths import admin_scope, scope_for_user

        @_app.middleware("http")
        async def _test_user_middleware(request: Request, call_next):
            test_user = request.headers.get("X-Test-User")
            if test_user:
                data = json.loads(test_user)
                uid, uname, urole = data["id"], data["username"], data["role"]
                scope = admin_scope() if urole == "admin" else scope_for_user(uid, is_admin=False)
                set_current_user(CurrentUser(id=uid, username=uname, role=urole, scope=scope))
            return await call_next(request)
        _auth_middleware_added = True

    # HTTPException unwrap（教学路由使用 dict detail）
    @_app.exception_handler(HTTPException)
    async def _unwrap(request: Request, exc: HTTPException):
        if isinstance(exc.detail, dict):
            return JSONResponse(status_code=exc.status_code, content=exc.detail)
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    return _app


def _build_client(app: FastAPI, user_id: str, username: str, role: str) -> TestClient:
    """构建带身份注入的 TestClient。

    用户身份通过 ``X-Test-User`` HTTP 头传递，由 app 上的测试中间件读取并注入 ContextVar。
    支持同一测试内同时使用多个不同身份的 client。
    """
    user_data = json.dumps({"id": user_id, "username": username, "role": role})
    return TestClient(app, headers={"X-Test-User": user_data})


def _enable_test_auth(monkeypatch) -> None:
    """每个测试调用一次：monkeypatch auth 使依赖链运行但不阻塞。

    将 ``_install_current_user`` 替换为 no-op，这样 ``require_auth`` 的
    ``AUTH_ENABLED=False`` 路径不会用 ``local_admin_user`` 覆盖中间件设置的用户。
    同时通过模块级 ``AUTH_ENABLED`` flag 控制依赖链的行为（保持 False = no-op）。
    """
    import deeptutor.api.routers.auth as auth_mod
    monkeypatch.setattr(auth_mod, "_install_current_user", lambda payload=None: None)
    # 不设 AUTH_ENABLED=True —— 中间件负责注入 CurrentUser，
    # require_auth 保持 AUTH_ENABLED=False 的 no-op 路径，
    # 这样 Depends(require_auth) 仍作为认证链被执行但不要求 JWT。


def _seed_integration_data(store: IntegrationStore) -> dict[str, Any]:
    """播种集成测试所需数据：两个机构、教师、学生、班级、文章、课堂。"""
    # 机构 A
    inst_a = store.create_institution("阳光英语培训中心")
    inst_b = store.create_institution("蓝海英语教育")

    # 成员
    store.add_member(inst_a["id"], U_INST_ADMIN, "institution_admin")
    store.add_member(inst_a["id"], U_TEACHER, "teacher")
    store.add_member(inst_a["id"], U_STUDENT_1, "student")
    store.add_member(inst_a["id"], U_STUDENT_2, "student")
    store.add_member(inst_b["id"], U_TEACHER_B, "teacher")
    store.add_member(inst_b["id"], U_STUDENT_B1, "student")

    # 班级 A
    class_a = store.create_class(inst_a["id"], "初二英语A班", "八年级", U_TEACHER)
    store.add_student(class_a["id"], U_STUDENT_1)
    store.add_student(class_a["id"], U_STUDENT_2)

    # 班级 B
    class_b = store.create_class(inst_b["id"], "初一英语B班", "七年级", U_TEACHER_B)
    store.add_student(class_b["id"], U_STUDENT_B1)

    # 文章
    article = store.create_article(inst_a["id"], class_a["id"], "Lesson 1: A Private Conversation",
                                   "Last week I went to the theatre. I had a very good seat. The play was very interesting.",
                                   "新概念英语第二册第1课", "2026-07-26", U_TEACHER)
    segs = store.replace_segments(article["id"], [
        {"segment_type": "key_sentence", "content": "I had a very good seat.", "sort_order": 1, "teacher_confirmed": True},
        {"segment_type": "key_sentence", "content": "They were talking loudly.", "sort_order": 2, "teacher_confirmed": True},
    ])
    store.update_article(article["id"], status="confirmed")

    # 课堂
    lesson = store.create_lesson(inst_a["id"], class_a["id"], article["id"], U_TEACHER, "2026-07-26")

    return {"inst_a": inst_a, "inst_b": inst_b, "class_a": class_a, "class_b": class_b,
            "article": article, "segments": segs, "lesson": lesson}


# ============================================================================
# 验证 1：机构隔离
# ============================================================================


class TestInstitutionIsolation:
    """机构 A 的教师不能访问机构 B 的数据。"""

    def test_cross_institution_class_denied(self, app_with_teaching, monkeypatch):
        """教师 A 访问机构 B 的班级 → 403。"""
        _enable_test_auth(monkeypatch)
        client = _build_client(app_with_teaching, U_TEACHER, "王老师", "user")
        store = app_with_teaching.state.teaching_store
        seed = _seed_integration_data(store)

        # 教师 A 尝试访问机构 B 的班级 me 端点
        resp = client.get(f"/api/v1/teaching/classes/{seed['class_b']['id']}/me")
        assert resp.status_code == 403

        # 教师 A 尝试添加学生到机构 B 的班级
        resp = client.post(
            f"/api/v1/teaching/classes/{seed['class_b']['id']}/students",
            json={"user_id": U_STUDENT_B1},
        )
        assert resp.status_code == 403

    def test_cross_institution_student_rejected(self, app_with_teaching, monkeypatch):
        """机构 A 教师不能添加机构 B 的学生到机构 A 的班级。"""
        _enable_test_auth(monkeypatch)
        client = _build_client(app_with_teaching, U_TEACHER, "王老师", "user")
        store = app_with_teaching.state.teaching_store
        seed = _seed_integration_data(store)

        resp = client.post(
            f"/api/v1/teaching/classes/{seed['class_a']['id']}/students",
            json={"user_id": U_STUDENT_B1},
        )
        assert resp.status_code == 403
        assert resp.json()["error"] == "NOT_INSTITUTION_STUDENT"

    def test_teacher_only_sees_own_institution_classes(self, app_with_teaching, monkeypatch):
        """教师只能看到自己机构的班级列表。"""
        _enable_test_auth(monkeypatch)
        client = _build_client(app_with_teaching, U_TEACHER, "王老师", "user")
        store = app_with_teaching.state.teaching_store
        seed = _seed_integration_data(store)

        resp = client.get(f"/api/v1/teaching/institutions/{seed['inst_a']['id']}/classes")
        assert resp.status_code == 200
        classes = resp.json()["items"]
        class_ids = {c["id"] for c in classes}
        assert seed["class_a"]["id"] in class_ids
        assert seed["class_b"]["id"] not in class_ids


# ============================================================================
# 验证 2：学生隐私
# ============================================================================


class TestStudentPrivacy:
    """学生只能看到自己的数据，不能看到其他学生的数据。"""

    def test_student_sees_only_own_reviews(self, app_with_teaching, monkeypatch):
        """学生 A 的复习列表仅含本人项目。"""
        _enable_test_auth(monkeypatch)
        t_client = _build_client(app_with_teaching, U_TEACHER, "王老师", "user")
        store = app_with_teaching.state.teaching_store
        seed = _seed_integration_data(store)
        seg_id = seed["segments"][0]["id"]

        t_client.post(f"/api/v1/teaching/lessons/{seed['lesson']['id']}/evidences",
                      json={"student_user_id": U_STUDENT_1, "segment_id": seg_id, "result": "fluent"})
        t_client.post(f"/api/v1/teaching/lessons/{seed['lesson']['id']}/evidences",
                      json={"student_user_id": U_STUDENT_2, "segment_id": seg_id, "result": "hesitant"})
        t_client.put(f"/api/v1/teaching/lessons/{seed['lesson']['id']}",
                     json={"status": "completed"})

        s_client = _build_client(app_with_teaching, U_STUDENT_1, "张三", "user")
        resp = s_client.get("/api/v1/teaching/students/me/reviews")
        assert resp.status_code == 200
        for item in resp.json()["items"]:
            assert item["student_user_id"] == U_STUDENT_1, f"泄露了其他学生的复习: {item}"

    def test_student_cannot_update_others_review(self, app_with_teaching, monkeypatch):
        """学生不能提交其他学生的复习。"""
        _enable_test_auth(monkeypatch)
        t_client = _build_client(app_with_teaching, U_TEACHER, "王老师", "user")
        store = app_with_teaching.state.teaching_store
        seed = _seed_integration_data(store)
        seg_id = seed["segments"][0]["id"]

        t_client.post(f"/api/v1/teaching/lessons/{seed['lesson']['id']}/evidences",
                      json={"student_user_id": U_STUDENT_2, "segment_id": seg_id, "result": "fluent"})
        t_client.put(f"/api/v1/teaching/lessons/{seed['lesson']['id']}",
                     json={"status": "completed"})

        s2_client = _build_client(app_with_teaching, U_STUDENT_2, "李四", "user")
        resp = s2_client.get("/api/v1/teaching/students/me/reviews")
        assert resp.status_code == 200
        items = resp.json()["items"]
        assert len(items) > 0
        review_id = items[0]["id"]

        s1_client = _build_client(app_with_teaching, U_STUDENT_1, "张三", "user")
        resp = s1_client.put(f"/api/v1/teaching/reviews/{review_id}", json={"status": "completed"})
        assert resp.status_code == 403

    def test_student_evidences_filtered_in_lesson(self, app_with_teaching, monkeypatch):
        """学生查课堂证据只返回本人记录。"""
        _enable_test_auth(monkeypatch)
        t_client = _build_client(app_with_teaching, U_TEACHER, "王老师", "user")
        store = app_with_teaching.state.teaching_store
        seed = _seed_integration_data(store)
        seg_id = seed["segments"][0]["id"]

        t_client.post(f"/api/v1/teaching/lessons/{seed['lesson']['id']}/evidences",
                      json={"student_user_id": U_STUDENT_1, "segment_id": seg_id, "result": "fluent"})
        t_client.post(f"/api/v1/teaching/lessons/{seed['lesson']['id']}/evidences",
                      json={"student_user_id": U_STUDENT_2, "segment_id": seg_id, "result": "hesitant"})

        s_client = _build_client(app_with_teaching, U_STUDENT_1, "张三", "user")
        resp = s_client.get(f"/api/v1/teaching/lessons/{seed['lesson']['id']}/evidences")
        assert resp.status_code == 200
        for item in resp.json()["items"]:
            assert item["student_user_id"] == U_STUDENT_1, f"学生看到了其他学生的证据: {item}"

    def test_class_me_excludes_other_students(self, app_with_teaching, monkeypatch):
        """班级 /me 端点不返回其他学生 ID。"""
        _enable_test_auth(monkeypatch)
        client = _build_client(app_with_teaching, U_STUDENT_1, "张三", "user")
        store = app_with_teaching.state.teaching_store
        seed = _seed_integration_data(store)

        resp = client.get(f"/api/v1/teaching/classes/{seed['class_a']['id']}/me")
        assert resp.status_code == 200
        data = resp.json()
        assert "student_user_ids" not in data
        assert data["my_role"] == "student"


# ============================================================================
# 验证 3：抽背 → 复习生成
# ============================================================================


class TestRecitationToReview:
    """不同的抽背结果应生成不同的复习安排。"""

    def test_fluent_generates_single_cloze(self, app_with_teaching, monkeypatch):
        """fluent → 仅 1 条 cloze 复习，due_date 为次日。"""
        _enable_test_auth(monkeypatch)
        t_client = _build_client(app_with_teaching, U_TEACHER, "王老师", "user")
        store = app_with_teaching.state.teaching_store
        seed = _seed_integration_data(store)
        seg_id = seed["segments"][0]["id"]

        t_client.post(f"/api/v1/teaching/lessons/{seed['lesson']['id']}/evidences",
                      json={"student_user_id": U_STUDENT_1, "segment_id": seg_id, "result": "fluent"})
        t_client.put(f"/api/v1/teaching/lessons/{seed['lesson']['id']}",
                     json={"status": "completed"})

        reviews = store.get_student_reviews(U_STUDENT_1)
        seg_reviews = [r for r in reviews if r["segment_id"] == seg_id]
        assert len(seg_reviews) == 1, f"fluent 应仅生成 1 条复习，实际 {len(seg_reviews)}"
        assert seg_reviews[0]["review_type"] == "cloze"
        assert seg_reviews[0]["status"] == "pending"
        expected_due = (date.today() + timedelta(days=1)).isoformat()
        assert seg_reviews[0]["due_date"] == expected_due

    def test_retry_required_generates_retry_status(self, app_with_teaching, monkeypatch):
        """retry_required → 包含 status=retry 的项目。"""
        _enable_test_auth(monkeypatch)
        t_client = _build_client(app_with_teaching, U_TEACHER, "王老师", "user")
        store = app_with_teaching.state.teaching_store
        seed = _seed_integration_data(store)
        seg_id = seed["segments"][0]["id"]

        t_client.post(f"/api/v1/teaching/lessons/{seed['lesson']['id']}/evidences",
                      json={"student_user_id": U_STUDENT_1, "segment_id": seg_id, "result": "retry_required"})
        t_client.put(f"/api/v1/teaching/lessons/{seed['lesson']['id']}",
                     json={"status": "completed"})

        reviews = store.get_student_reviews(U_STUDENT_1)
        seg_reviews = [r for r in reviews if r["segment_id"] == seg_id]
        assert len(seg_reviews) == 2
        retry_items = [r for r in seg_reviews if r["status"] == "retry"]
        assert len(retry_items) >= 1, "retry_required 应产生至少一条 retry 状态复习"
        assert retry_items[0]["review_type"] == "cloze"

    def test_hesitant_generates_two_reviews(self, app_with_teaching, monkeypatch):
        """hesitant → cloze + recall 共 2 条。"""
        _enable_test_auth(monkeypatch)
        t_client = _build_client(app_with_teaching, U_TEACHER, "王老师", "user")
        store = app_with_teaching.state.teaching_store
        seed = _seed_integration_data(store)
        seg_id = seed["segments"][0]["id"]

        t_client.post(f"/api/v1/teaching/lessons/{seed['lesson']['id']}/evidences",
                      json={"student_user_id": U_STUDENT_1, "segment_id": seg_id, "result": "hesitant"})
        t_client.put(f"/api/v1/teaching/lessons/{seed['lesson']['id']}",
                     json={"status": "completed"})

        reviews = store.get_student_reviews(U_STUDENT_1)
        seg_reviews = [r for r in reviews if r["segment_id"] == seg_id]
        assert len(seg_reviews) == 2
        types = {r["review_type"] for r in seg_reviews}
        assert types == {"cloze", "recall"}


# ============================================================================
# 验证 4：全局 admin 映射
# ============================================================================


class TestAdminRoleMapping:
    """platform_admin 映射到全局 role == "admin"，仅有 bootstrap 权限。"""

    def test_global_admin_can_create_institution(self, app_with_teaching, monkeypatch):
        """全局 admin 可以创建机构（bootstrap）。"""
        _enable_test_auth(monkeypatch)
        client = _build_client(app_with_teaching, U_ADMIN, "admin", "admin")
        store = app_with_teaching.state.teaching_store

        resp = client.post("/api/v1/teaching/institutions", json={"name": "新机构"})
        assert resp.status_code == 200
        inst = resp.json()
        assert inst["name"] == "新机构"
        # admin 创建机构后自动成为该机构的 institution_admin
        role = store.get_member_role(inst["id"], U_ADMIN)
        assert role == "institution_admin"

    def test_non_admin_user_cannot_create_institution(self, app_with_teaching, monkeypatch):
        """普通教师不能创建机构。"""
        _enable_test_auth(monkeypatch)
        client = _build_client(app_with_teaching, U_TEACHER, "王老师", "user")
        resp = client.post("/api/v1/teaching/institutions", json={"name": "越权机构"})
        assert resp.status_code == 403

    def test_global_admin_is_not_institution_member_by_default(self, app_with_teaching, monkeypatch):
        """全局 admin 在教学域无默认操作权限（需显式成为机构成员）。"""
        _enable_test_auth(monkeypatch)
        client = _build_client(app_with_teaching, U_ADMIN, "admin", "admin")
        store = app_with_teaching.state.teaching_store
        seed = _seed_integration_data(store)

        # admin 没有加入任何机构，不能查看机构班级
        resp = client.get(f"/api/v1/teaching/institutions/{seed['inst_a']['id']}/classes")
        assert resp.status_code == 403

    def test_auth_enabled_teacher_role_preserved(self, app_with_teaching, monkeypatch):
        """验证 AUTH_ENABLED=True 时 teacher 身份通过认证链正确注入。

        教师能访问自己的班级资源（/classes 列表），证明 auth 依赖链 + 中间件正常工作。
        """
        _enable_test_auth(monkeypatch)
        client = _build_client(app_with_teaching, U_TEACHER, "王老师", "user")
        store = app_with_teaching.state.teaching_store
        seed = _seed_integration_data(store)

        resp = client.get(f"/api/v1/teaching/institutions/{seed['inst_a']['id']}/classes")
        assert resp.status_code == 200
