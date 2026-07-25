"""教学 API 生产集成测试 —— 使用真实 FastAPI app + 真实 auth 依赖 + 真实 TeachingStore

完全自包含：通过 dependency_overrides 注入 authenticated user + isolated TeachingStore。
不依赖外部 auth 状态、测试顺序、app.add_middleware 或其他模块的 monkeypatch。
fixture teardown 时完整还原 dependency_overrides 防污染。
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from deeptutor.api.main import app
from deeptutor.api.routers.auth import require_auth

PREFIX = "/api/v1/teaching"

# ── 常量 ────────────────────────────────────────────────────────────────────
_ADMIN_ID = "test-admin"
_ADMIN_USERNAME = "admin"
_TEACHER_ID = "test-teacher"
_STUDENT1_ID = "test-student1"
_STUDENT2_ID = "test-student2"


# ═════════════════════════════════════════════════════════════════════════════
# Fixture: 自包含的认证注入 + 隔离的 TeachingStore
# ═════════════════════════════════════════════════════════════════════════════


def _build_require_auth_override(user_id: str, username: str, role: str):
    """构造 require_auth dependency override，注入指定当前用户。"""
    from deeptutor.multi_user.context import set_current_user
    from deeptutor.multi_user.models import CurrentUser
    from deeptutor.multi_user.paths import admin_scope, scope_for_user

    async def _override(
        authorization: str | None = None,
        dt_token: str | None = None,
    ):
        is_admin = role == "admin"
        scope = admin_scope() if is_admin else scope_for_user(user_id, is_admin=False)
        set_current_user(CurrentUser(id=user_id, username=username, role=role, scope=scope))
        return None

    return _override


def _build_get_teaching_service_override(tmp_path: Path):
    """构造 get_teaching_service dependency override，使用 tmp_path 隔离存储。"""
    from deeptutor.teaching.service import TeachingService
    from deeptutor.teaching.storage import TeachingStore

    def _override():
        return TeachingService(TeachingStore(root=tmp_path / "teaching_data"))

    return _override


@pytest.fixture
def client_admin(tmp_path: Path) -> TestClient:
    """global admin (role=="admin") 身份的 TestClient + 隔离 TeachingStore。"""
    from deeptutor.api.routers.teaching import get_teaching_service

    orig_auth = app.dependency_overrides.get(require_auth)
    orig_svc = app.dependency_overrides.get(get_teaching_service)

    app.dependency_overrides[require_auth] = _build_require_auth_override(
        _ADMIN_ID, _ADMIN_USERNAME, "admin"
    )
    app.dependency_overrides[get_teaching_service] = _build_get_teaching_service_override(tmp_path)

    try:
        yield TestClient(app)
    finally:
        if orig_auth is not None:
            app.dependency_overrides[require_auth] = orig_auth
        else:
            app.dependency_overrides.pop(require_auth, None)
        if orig_svc is not None:
            app.dependency_overrides[get_teaching_service] = orig_svc
        else:
            app.dependency_overrides.pop(get_teaching_service, None)


@pytest.fixture
def client_teacher(tmp_path: Path) -> TestClient:
    """teacher (role=="user") 身份的 TestClient + 隔离 TeachingStore。"""
    from deeptutor.api.routers.teaching import get_teaching_service

    orig_auth = app.dependency_overrides.get(require_auth)
    orig_svc = app.dependency_overrides.get(get_teaching_service)

    app.dependency_overrides[require_auth] = _build_require_auth_override(
        _TEACHER_ID, "王老师", "user"
    )
    app.dependency_overrides[get_teaching_service] = _build_get_teaching_service_override(tmp_path)

    try:
        yield TestClient(app)
    finally:
        if orig_auth is not None:
            app.dependency_overrides[require_auth] = orig_auth
        else:
            app.dependency_overrides.pop(require_auth, None)
        if orig_svc is not None:
            app.dependency_overrides[get_teaching_service] = orig_svc
        else:
            app.dependency_overrides.pop(get_teaching_service, None)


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
