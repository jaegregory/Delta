"""教学 API 生产集成测试 —— 使用真实 FastAPI app + 真实 auth 依赖 + 真实 TeachingStore

完全自包含：通过 dependency_overrides 注入 authenticated user + isolated TeachingStore。
使用请求头驱动的单一 auth override，同一测试内 admin / teacher / student 可共存。
fixture teardown 时完整还原 dependency_overrides 防污染。
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import Header
from fastapi.testclient import TestClient

from deeptutor.api.main import app
from deeptutor.api.routers.auth import require_auth

PREFIX = "/api/v1/teaching"

# ── 自定义请求头（与 require_auth 的 Header/Coookie 参数不冲突） ───────────
_HDR_ROLE = "x-test-role"
_HDR_USER_ID = "x-test-user-id"
_HDR_USERNAME = "x-test-username"

# ── 常量 ────────────────────────────────────────────────────────────────────
_ADMIN_ID = "test-admin"
_ADMIN_USERNAME = "admin"
_TEACHER_ID = "test-teacher"
_STUDENT1_ID = "test-student1"
_STUDENT2_ID = "test-student2"


# ═════════════════════════════════════════════════════════════════════════════
# 单一请求头驱动的 auth override（同时支持 admin / teacher / student）
# ═════════════════════════════════════════════════════════════════════════════


def _build_header_driven_auth_override():
    """构造单个 require_auth override：从 X-Test-* 请求头读取身份。

    返回的真实 TokenPayload 使 require_admin 的 payload 非 None，避免 403。
    """
    from deeptutor.multi_user.context import set_current_user
    from deeptutor.multi_user.models import CurrentUser
    from deeptutor.multi_user.paths import admin_scope, scope_for_user
    from deeptutor.services.auth import TokenPayload

    async def _override(
        authorization: str | None = Header(default=None, alias="Authorization"),
        dt_token: str | None = Header(default=None, alias="Cookie"),
        x_test_role: str = Header(default="admin", alias=_HDR_ROLE),
        x_test_user_id: str = Header(default=_ADMIN_ID, alias=_HDR_USER_ID),
        x_test_username: str = Header(default=_ADMIN_USERNAME, alias=_HDR_USERNAME),
    ):
        is_admin = x_test_role == "admin"
        scope = admin_scope() if is_admin else scope_for_user(x_test_user_id, is_admin=False)
        user = CurrentUser(id=x_test_user_id, username=x_test_username, role=x_test_role, scope=scope)
        set_current_user(user)
        return TokenPayload(username=x_test_username, role=x_test_role, user_id=x_test_user_id)

    return _override


def _install_auth_override() -> object:
    """在 app 上安装单一 header-driven auth override，返回旧值供还原。"""
    orig = app.dependency_overrides.get(require_auth)
    app.dependency_overrides[require_auth] = _build_header_driven_auth_override()
    return orig


def _uninstall_auth_override(orig: object | None) -> None:
    """还原 require_auth 的 dependency_override。"""
    if orig is not None:
        app.dependency_overrides[require_auth] = orig
    else:
        app.dependency_overrides.pop(require_auth, None)


def _install_store_override(tmp_path: Path) -> object:
    """安装 TeachingStore override，返回旧值供还原。"""
    from deeptutor.api.routers.teaching import get_teaching_service
    from deeptutor.teaching.service import TeachingService
    from deeptutor.teaching.storage import TeachingStore

    def _store_override():
        return TeachingService(TeachingStore(root=tmp_path / "teaching_data"))

    orig = app.dependency_overrides.get(get_teaching_service)
    app.dependency_overrides[get_teaching_service] = _store_override
    return orig


def _uninstall_store_override(orig: object | None) -> None:
    """还原 get_teaching_service 的 dependency_override。"""
    from deeptutor.api.routers.teaching import get_teaching_service

    if orig is not None:
        app.dependency_overrides[get_teaching_service] = orig
    else:
        app.dependency_overrides.pop(get_teaching_service, None)


_DEFAULT_ADMIN_HEADERS = {
    _HDR_ROLE: "admin",
    _HDR_USER_ID: _ADMIN_ID,
    _HDR_USERNAME: _ADMIN_USERNAME,
}

_DEFAULT_TEACHER_HEADERS = {
    _HDR_ROLE: "user",
    _HDR_USER_ID: _TEACHER_ID,
    _HDR_USERNAME: "TeacherWang",
}


@pytest.fixture
def client_admin(tmp_path: Path) -> TestClient:
    """admin 身份 TestClient。携带 X-Test-Role: admin 头，共享 tmp_path store。"""
    orig_auth = _install_auth_override()
    orig_svc = _install_store_override(tmp_path)
    try:
        yield TestClient(app, headers=_DEFAULT_ADMIN_HEADERS)
    finally:
        _uninstall_auth_override(orig_auth)
        _uninstall_store_override(orig_svc)


@pytest.fixture
def client_teacher(tmp_path: Path) -> TestClient:
    """teacher 身份 TestClient。携带 X-Test-Role: user 头，共享 tmp_path store。"""
    orig_auth = _install_auth_override()
    orig_svc = _install_store_override(tmp_path)
    try:
        yield TestClient(app, headers=_DEFAULT_TEACHER_HEADERS)
    finally:
        _uninstall_auth_override(orig_auth)
        _uninstall_store_override(orig_svc)


# ═════════════════════════════════════════════════════════════════════════════
# 测试类
# ═════════════════════════════════════════════════════════════════════════════


class TestProductionIntegration:
    """完整生命周期的生产集成测试。

    每个测试通过 fixture 获得独立的认证身份和隔离的 TeachingStore。
    """

    @staticmethod
    def _post(client, path, json_data=None):
        return client.post(f"{PREFIX}{path}", json=json_data or {})

    @staticmethod
    def _get(client, path, params=None):
        return client.get(f"{PREFIX}{path}", params=params)

    @staticmethod
    def _put(client, path, json_data=None):
        return client.put(f"{PREFIX}{path}", json=json_data or {})

    @staticmethod
    def _delete(client, path):
        return client.delete(f"{PREFIX}{path}")

    # ── helpers ────────────────────────────────────────────────────────────

    def _setup_admin_inst_class(self, client_admin):
        """admin 创建机构 + 添加 teacher/student 成员 + 创建班级。返回 id 字典。"""
        resp = self._post(client_admin, "/institutions", {"name": "阳光英语"})
        assert resp.status_code == 201, resp.text
        inst_id = resp.json()["id"]

        self._post(client_admin, f"/institutions/{inst_id}/members",
                   {"user_id": _TEACHER_ID, "institution_role": "teacher"})
        self._post(client_admin, f"/institutions/{inst_id}/members",
                   {"user_id": _STUDENT1_ID, "institution_role": "student"})
        self._post(client_admin, f"/institutions/{inst_id}/members",
                   {"user_id": _STUDENT2_ID, "institution_role": "student"})

        resp = self._post(client_admin, f"/institutions/{inst_id}/classes", {
            "name": "初二英语A班", "grade_label": "八年级",
            "teacher_user_id": _TEACHER_ID,
        })
        assert resp.status_code == 201, resp.text
        class_id = resp.json()["id"]
        return {"inst_id": inst_id, "class_id": class_id}

    def _setup_full_chain(self, client_admin, client_teacher):
        """完整链路：机构→班级→学生→文章→segments→确认→课堂。返回 ID 字典。"""
        ids = self._setup_admin_inst_class(client_admin)

        self._post(client_teacher, f"/classes/{ids['class_id']}/students",
                   {"user_id": _STUDENT1_ID})
        self._post(client_teacher, f"/classes/{ids['class_id']}/students",
                   {"user_id": _STUDENT2_ID})

        resp = self._post(client_teacher, f"/classes/{ids['class_id']}/articles", {
            "title": "Lesson 1: A Private Conversation",
            "body": "Last week I went to the theatre. I had a very good seat.",
            "source_note": "新概念英语第二册第1课",
            "lesson_date": "2026-07-26",
        })
        assert resp.status_code == 201, resp.text
        article_id = resp.json()["id"]

        self._put(client_teacher, f"/articles/{article_id}/segments", {"segments": [
            {"id": "seg-a", "content": "Last week I went to the theatre.",
             "segment_type": "paragraph", "sort_order": 1, "teacher_confirmed": True},
            {"id": "seg-b", "content": "I had a very good seat.",
             "segment_type": "key_sentence", "sort_order": 2, "teacher_confirmed": True},
        ]})
        self._put(client_teacher, f"/articles/{article_id}", {"status": "confirmed"})

        resp = self._post(client_teacher, f"/articles/{article_id}/lessons",
                          {"lesson_date": "2026-07-26"})
        assert resp.status_code == 201, resp.text
        ids["article_id"] = article_id
        ids["lesson_id"] = resp.json()["id"]
        return ids

    # ══════════════════════════════════════════════════════════════════════
    # Bootstrap
    # ══════════════════════════════════════════════════════════════════════

    def test_admin_create_institution_becomes_member(self, client_admin):
        resp = self._post(client_admin, "/institutions", {"name": "阳光英语"})
        assert resp.status_code == 201, resp.text
        assert resp.json()["name"] == "阳光英语"

        resp = self._get(client_admin, f"/institutions/{resp.json()['id']}/members")
        assert resp.status_code == 200
        members = resp.json()["items"]
        assert any(m["institution_role"] == "institution_admin" for m in members)

    def test_current_user_context_lists_only_visible_classes(
        self, client_admin, client_teacher
    ):
        ids = self._setup_admin_inst_class(client_admin)
        self._post(client_admin, f"/classes/{ids['class_id']}/students", {
            "user_id": _STUDENT1_ID,
        })

        admin_context = self._get(client_admin, "/me/context")
        assert admin_context.status_code == 200, admin_context.text
        admin_data = admin_context.json()
        assert len(admin_data["memberships"]) == 1
        assert admin_data["memberships"][0]["institution_role"] == "institution_admin"
        assert [item["id"] for item in admin_data["classes"]] == [ids["class_id"]]
        assert admin_data["classes"][0]["student_count"] == 1

        teacher_context = self._get(client_teacher, "/me/context")
        assert teacher_context.status_code == 200, teacher_context.text
        teacher_data = teacher_context.json()
        assert teacher_data["memberships"][0]["institution_role"] == "teacher"
        assert [item["id"] for item in teacher_data["classes"]] == [ids["class_id"]]
        assert teacher_data["classes"][0]["student_count"] == 1
        assert "student_user_ids" not in teacher_data["classes"][0]

    def test_current_user_context_is_empty_without_membership(self, client_teacher):
        response = self._get(client_teacher, "/me/context")
        assert response.status_code == 200, response.text
        assert response.json() == {"memberships": [], "classes": []}

    def test_article_analysis_is_teacher_only_and_draft_only(
        self, client_admin, client_teacher, monkeypatch
    ):
        ids = self._setup_full_chain(client_admin, client_teacher)
        from deeptutor.api.routers import teaching as teaching_router
        from deeptutor.teaching.article_assistant import (
            ArticleAnalysisResult,
            ParagraphInfo,
        )

        async def fake_analyze_article(**kwargs):
            return ArticleAnalysisResult(
                paragraphs=[ParagraphInfo(index=1, text=kwargs["body"])]
            )

        monkeypatch.setattr(teaching_router, "analyze_article", fake_analyze_article)
        response = self._post(
            client_teacher,
            f"/articles/{ids['article_id']}/analysis",
            {"grade_label": "八年级", "lesson_objectives": "掌握过去时"},
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["article_id"] == ids["article_id"]
        assert data["global_pending_confirmation"] is True
        assert all(not item["teacher_confirmed"] for item in data["paragraphs"])
        assert "generated_at" in data

        forbidden = self._post(
            client_admin,
            f"/articles/{ids['article_id']}/analysis",
            {},
        )
        assert forbidden.status_code == 403, forbidden.text

    def test_article_analysis_maps_missing_model_to_503(
        self, client_admin, client_teacher, monkeypatch
    ):
        ids = self._setup_full_chain(client_admin, client_teacher)
        from deeptutor.api.routers import teaching as teaching_router
        from deeptutor.teaching.article_assistant import NoModelConfiguredError

        async def missing_model(**kwargs):
            raise NoModelConfiguredError()

        monkeypatch.setattr(teaching_router, "analyze_article", missing_model)
        response = self._post(
            client_teacher,
            f"/articles/{ids['article_id']}/analysis",
            {},
        )
        assert response.status_code == 503, response.text
        assert response.json()["detail"]["error"] == "AI_MODEL_NOT_CONFIGURED"

    # ══════════════════════════════════════════════════════════════════════
    # Membership
    # ══════════════════════════════════════════════════════════════════════

    def test_list_members_paginated(self, client_admin):
        resp = self._post(client_admin, "/institutions", {"name": "测试"})
        inst_id = resp.json()["id"]
        self._post(client_admin, f"/institutions/{inst_id}/members",
                   {"user_id": "u_t", "institution_role": "teacher"})

        resp = self._get(client_admin, f"/institutions/{inst_id}/members?page=1&page_size=50")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 2
        for key in ("items", "total", "page", "page_size"):
            assert key in data

    def test_duplicate_membership_409(self, client_admin):
        resp = self._post(client_admin, "/institutions", {"name": "测试"})
        inst_id = resp.json()["id"]
        self._post(client_admin, f"/institutions/{inst_id}/members",
                   {"user_id": "u_t", "institution_role": "teacher"})
        resp = self._post(client_admin, f"/institutions/{inst_id}/members",
                          {"user_id": "u_t", "institution_role": "teacher"})
        assert resp.status_code == 409, resp.text

    def test_remove_member_204(self, client_admin):
        resp = self._post(client_admin, "/institutions", {"name": "测试"})
        inst_id = resp.json()["id"]
        self._post(client_admin, f"/institutions/{inst_id}/members",
                   {"user_id": "u_t", "institution_role": "teacher"})
        resp = self._delete(client_admin, f"/institutions/{inst_id}/members/u_t")
        assert resp.status_code == 204

    # ══════════════════════════════════════════════════════════════════════
    # Institution CRUD
    # ══════════════════════════════════════════════════════════════════════

    def test_get_institution(self, client_admin):
        resp = self._post(client_admin, "/institutions", {"name": "测试"})
        inst_id = resp.json()["id"]
        resp = self._get(client_admin, f"/institutions/{inst_id}")
        assert resp.status_code == 200
        assert resp.json()["id"] == inst_id

    def test_update_institution_name(self, client_admin):
        resp = self._post(client_admin, "/institutions", {"name": "旧名称"})
        inst_id = resp.json()["id"]
        resp = self._put(client_admin, f"/institutions/{inst_id}", {"name": "新名称"})
        assert resp.status_code == 200
        assert resp.json()["name"] == "新名称"

    # ══════════════════════════════════════════════════════════════════════
    # Class management
    # ══════════════════════════════════════════════════════════════════════

    def test_class_capacity_limit(self, client_admin):
        resp = self._post(client_admin, "/institutions", {"name": "测试"})
        inst_id = resp.json()["id"]
        self._post(client_admin, f"/institutions/{inst_id}/members",
                   {"user_id": _TEACHER_ID, "institution_role": "teacher"})
        for i in range(10):
            self._post(client_admin, f"/institutions/{inst_id}/members",
                       {"user_id": f"u_s{i}", "institution_role": "student"})

        resp = self._post(client_admin, f"/institutions/{inst_id}/classes", {
            "name": "小班", "grade_label": "七年级", "teacher_user_id": _TEACHER_ID,
        })
        class_id = resp.json()["id"]
        for i in range(8):
            resp = self._post(client_admin, f"/classes/{class_id}/students",
                              {"user_id": f"u_s{i}"})
            assert resp.status_code == 200, f"student {i}: {resp.text}"
        resp = self._post(client_admin, f"/classes/{class_id}/students",
                          {"user_id": "u_s8"})
        assert resp.status_code == 409, resp.text

    def test_remove_student(self, client_admin):
        resp = self._post(client_admin, "/institutions", {"name": "测试"})
        inst_id = resp.json()["id"]
        self._post(client_admin, f"/institutions/{inst_id}/members",
                   {"user_id": _TEACHER_ID, "institution_role": "teacher"})
        self._post(client_admin, f"/institutions/{inst_id}/members",
                   {"user_id": "u_s1", "institution_role": "student"})

        resp = self._post(client_admin, f"/institutions/{inst_id}/classes", {
            "name": "A班", "grade_label": "八年级", "teacher_user_id": _TEACHER_ID,
        })
        class_id = resp.json()["id"]
        self._post(client_admin, f"/classes/{class_id}/students", {"user_id": "u_s1"})
        resp = self._delete(client_admin, f"/classes/{class_id}/students/u_s1")
        assert resp.status_code == 200
        assert "u_s1" not in resp.json()["student_user_ids"]

    def test_get_class_detail(self, client_admin, client_teacher):
        ids = self._setup_admin_inst_class(client_admin)
        resp = self._get(client_teacher, f"/classes/{ids['class_id']}")
        assert resp.status_code == 200
        assert resp.json()["name"] == "初二英语A班"

    def test_update_class_name(self, client_admin, client_teacher):
        ids = self._setup_admin_inst_class(client_admin)
        resp = self._put(client_teacher, f"/classes/{ids['class_id']}", {"name": "新班名"})
        assert resp.status_code == 200
        assert resp.json()["name"] == "新班名"

    # ══════════════════════════════════════════════════════════════════════
    # Full lifecycle
    # ══════════════════════════════════════════════════════════════════════

    def test_full_teaching_lifecycle(self, client_admin, client_teacher):
        ids = self._setup_full_chain(client_admin, client_teacher)

        resp = self._get(client_teacher, f"/articles/{ids['article_id']}")
        assert resp.status_code == 200
        article = resp.json()
        assert len(article["segments"]) == 2
        assert article["status"] == "confirmed"
        seg_ids = [s["id"] for s in article["segments"]]

        resp = self._post(client_teacher, f"/lessons/{ids['lesson_id']}/evidences", {
            "student_user_id": _STUDENT1_ID, "segment_id": seg_ids[0],
            "result": "hesitant", "teacher_note": "提示后完成",
        })
        assert resp.status_code == 201
        ev1 = resp.json()
        assert ev1["result"] == "hesitant"

        self._post(client_teacher, f"/lessons/{ids['lesson_id']}/evidences", {
            "student_user_id": _STUDENT2_ID, "segment_id": seg_ids[0],
            "result": "fluent",
        })

        resp = self._get(client_teacher, f"/lessons/{ids['lesson_id']}/evidences")
        assert resp.status_code == 200
        assert resp.json()["total"] >= 2

        resp = self._get(client_teacher, f"/evidences/{ev1['id']}")
        assert resp.status_code == 200

        resp = self._get(client_teacher, f"/lessons/{ids['lesson_id']}/status")
        assert resp.status_code == 200
        assert "student_statuses" in resp.json()

        resp = self._put(client_teacher, f"/lessons/{ids['lesson_id']}",
                         {"status": "completed"})
        assert resp.status_code == 200
        assert resp.json()["status"] == "completed"

        for path in [
            "/students/me/reviews",
            f"/classes/{ids['class_id']}/reviews",
        ]:
            assert self._get(client_teacher, path).status_code == 200

        resp = self._get(client_teacher, f"/lessons/{ids['lesson_id']}/brief")
        assert resp.status_code == 200
        assert resp.json()["total_evidences"] >= 2

        resp = self._get(client_teacher, f"/lessons/{ids['lesson_id']}/suggestions",
                         {"strategy": "unchecked_first"})
        assert resp.status_code == 200

        resp = self._get(client_teacher, f"/classes/{ids['class_id']}/lessons")
        assert resp.status_code == 200
        assert resp.json()["total"] >= 1

    # ══════════════════════════════════════════════════════════════════════
    # Article status enforcement
    # ══════════════════════════════════════════════════════════════════════

    def test_cannot_start_lesson_on_draft(self, client_admin, client_teacher):
        ids = self._setup_admin_inst_class(client_admin)
        self._post(client_teacher, f"/classes/{ids['class_id']}/students",
                   {"user_id": _STUDENT1_ID})
        resp = self._post(client_teacher, f"/classes/{ids['class_id']}/articles",
                          {"title": "Draft", "body": "content"})
        article_id = resp.json()["id"]
        resp = self._post(client_teacher, f"/articles/{article_id}/lessons",
                          {"lesson_date": "2026-07-26"})
        assert resp.status_code == 409

    def test_cannot_confirm_without_confirmed_segment(self, client_admin, client_teacher):
        ids = self._setup_admin_inst_class(client_admin)
        self._post(client_teacher, f"/classes/{ids['class_id']}/students",
                   {"user_id": _STUDENT1_ID})
        resp = self._post(client_teacher, f"/classes/{ids['class_id']}/articles",
                          {"title": "Article", "body": "content"})
        article_id = resp.json()["id"]
        resp = self._put(client_teacher, f"/articles/{article_id}", {"status": "confirmed"})
        assert resp.status_code == 400

    def test_cannot_duplicate_active_lesson(self, client_admin, client_teacher):
        ids = self._setup_admin_inst_class(client_admin)
        self._post(client_teacher, f"/classes/{ids['class_id']}/students",
                   {"user_id": _STUDENT1_ID})
        resp = self._post(client_teacher, f"/classes/{ids['class_id']}/articles",
                          {"title": "Article", "body": "content"})
        article_id = resp.json()["id"]
        self._put(client_teacher, f"/articles/{article_id}/segments", {"segments": [
            {"id": "s1", "content": "test", "segment_type": "paragraph",
             "sort_order": 1, "teacher_confirmed": True},
        ]})
        self._put(client_teacher, f"/articles/{article_id}", {"status": "confirmed"})
        assert self._post(client_teacher, f"/articles/{article_id}/lessons",
                          {"lesson_date": "2026-07-26"}).status_code == 201
        assert self._post(client_teacher, f"/articles/{article_id}/lessons",
                          {"lesson_date": "2026-07-26"}).status_code == 409

    # ══════════════════════════════════════════════════════════════════════
    # Evidence
    # ══════════════════════════════════════════════════════════════════════

    def test_evidence_upsert(self, client_admin, client_teacher):
        ids = self._setup_full_chain(client_admin, client_teacher)
        resp = self._get(client_teacher, f"/articles/{ids['article_id']}")
        seg_id = resp.json()["segments"][0]["id"]

        self._post(client_teacher, f"/lessons/{ids['lesson_id']}/evidences", {
            "student_user_id": _STUDENT1_ID, "segment_id": seg_id,
            "result": "hesitant", "teacher_note": "first",
        })
        resp = self._post(client_teacher, f"/lessons/{ids['lesson_id']}/evidences", {
            "student_user_id": _STUDENT1_ID, "segment_id": seg_id,
            "result": "fluent", "teacher_note": "second",
        })
        assert resp.status_code == 201
        assert resp.json()["result"] == "fluent"

    def test_invalid_result_rejected(self, client_admin, client_teacher):
        ids = self._setup_full_chain(client_admin, client_teacher)
        resp = self._get(client_teacher, f"/articles/{ids['article_id']}")
        seg_id = resp.json()["segments"][0]["id"]
        resp = self._post(client_teacher, f"/lessons/{ids['lesson_id']}/evidences", {
            "student_user_id": _STUDENT1_ID, "segment_id": seg_id,
            "result": "INVALID",
        })
        assert resp.status_code in (400, 422), resp.text

    # ══════════════════════════════════════════════════════════════════════
    # Review, preview, pagination, 404
    # ══════════════════════════════════════════════════════════════════════

    def test_review_lifecycle(self, client_admin, client_teacher):
        ids = self._setup_full_chain(client_admin, client_teacher)
        resp = self._get(client_teacher, f"/articles/{ids['article_id']}")
        seg_id = resp.json()["segments"][0]["id"]
        self._post(client_teacher, f"/lessons/{ids['lesson_id']}/evidences", {
            "student_user_id": _STUDENT1_ID, "segment_id": seg_id,
            "result": "hesitant",
        })
        self._put(client_teacher, f"/lessons/{ids['lesson_id']}",
                  {"status": "completed"})
        assert self._get(client_teacher, "/students/me/reviews").status_code == 200

    def test_article_list_preview(self, client_admin, client_teacher):
        ids = self._setup_admin_inst_class(client_admin)
        self._post(client_teacher, f"/classes/{ids['class_id']}/students",
                   {"user_id": _STUDENT1_ID})
        self._post(client_teacher, f"/classes/{ids['class_id']}/articles",
                   {"title": "Test", "body": "A" * 200})
        resp = self._get(client_teacher, f"/classes/{ids['class_id']}/articles")
        assert resp.status_code == 200
        items = resp.json()["items"]
        assert len(items) >= 1
        assert "body_preview" in items[0]
        assert "body" not in items[0]
        assert len(items[0]["body_preview"]) <= 120

    def test_pagination_format(self, client_admin):
        resp = self._post(client_admin, "/institutions", {"name": "测试"})
        inst_id = resp.json()["id"]
        resp = self._get(client_admin, f"/institutions/{inst_id}/members?page=1&page_size=10")
        assert resp.status_code == 200
        data = resp.json()
        for key in ("items", "total", "page", "page_size"):
            assert key in data
        assert data["page"] == 1
        assert data["page_size"] == 10

    def test_404_on_nonexistent(self, client_admin):
        none_id = "00000000-0000-0000-0000-000000000000"
        assert self._get(client_admin, f"/classes/{none_id}").status_code == 404
        assert self._get(client_admin, f"/articles/{none_id}").status_code == 404
        assert self._get(client_admin, f"/lessons/{none_id}").status_code == 404
        assert self._get(client_admin, f"/evidences/{none_id}").status_code == 404
