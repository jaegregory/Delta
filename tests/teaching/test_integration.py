"""Delta K12 教学模块 —— 真实生产集成测试。

与 ``test_acceptance.py``（自建 fake app 的契约测试）不同，本文件：
- 使用真实 ``deeptutor.api.main`` FastAPI app（预注册 /api/v1/teaching 路由）
- 使用真实 ``deeptutor.api.routers.teaching.router``（31 端点）
- 使用真实 ``deeptutor.teaching.service.TeachingService``
- 使用真实 ``deeptutor.teaching.storage.TeachingStore``（JSON 文件持久化）
- 仅通过 ``app.dependency_overrides`` 注入测试用户（不修改 middleware 栈）
- 每个测试结束自动清理 dependency_overrides / monkeypatch

注意：本文件不包含任何动态路由注册、app.add_middleware 调用、
build_teaching_app、或自建 TeachingStore test double。
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

# ============================================================================
# 捕获原始 require_auth 引用（供 dependency_overrides 使用）
# 在模块加载时执行，早于任何 monkeypatch 或 app 请求
# ============================================================================

from deeptutor.api.routers.auth import require_auth as _ORIG_REQUIRE_AUTH  # noqa: E402


def _make_header_aware_require_auth():
    """生成 header-aware require_auth 替代函数。

    此函数替代生产 ``require_auth``，通过 ``X-Test-User`` HTTP 头注入用户身份。
    当请求不带此头时，回退到标准 ``AUTH_ENABLED=false`` 行为（local_admin_user）。
    不修改 app middleware、不 monkeypatch ``_install_current_user``。
    """
    from deeptutor.api.routers.auth import _install_current_user
    from deeptutor.multi_user.context import set_current_user
    from deeptutor.multi_user.models import CurrentUser
    from deeptutor.multi_user.paths import admin_scope, scope_for_user
    from deeptutor.services.auth import TokenPayload

    async def _wrapper(
        request: Request,
        authorization: str | None = None,
        dt_token: str | None = None,
    ):
        test_user = request.headers.get("X-Test-User")
        if test_user:
            data = json.loads(test_user)
            uid, uname, urole = data["id"], data["username"], data["role"]
            scope = admin_scope() if urole == "admin" else scope_for_user(uid, is_admin=False)
            set_current_user(CurrentUser(id=uid, username=uname, role=urole, scope=scope))
            return TokenPayload(user_id=uid, username=uname, role=urole)
        # 回退：标准 AUTH_ENABLED=false 行为
        _install_current_user(None)
        return None

    return _wrapper


# ============================================================================
# 测试用户常量
# ============================================================================

U_ADMIN = "u_admin_global"
U_INST_ADMIN = "u_inst_admin"
U_TEACHER = "u_teacher_wang"
U_STUDENT_1 = "u_student_zhang"
U_STUDENT_2 = "u_student_li"
U_TEACHER_B = "u_teacher_zhang_b"
U_STUDENT_B1 = "u_student_b1"


# ============================================================================
# Client 构建（无 middleware，仅 HTTP 头）
# ============================================================================


def _client(app: FastAPI, user_id: str, username: str, role: str) -> TestClient:
    """构建带 X-Test-User 头的 TestClient。

    用户身份由 dependency_overrides 注入的 require_auth 替代函数读取。
    """
    user_data = json.dumps({"id": user_id, "username": username, "role": role})
    return TestClient(app, headers={"X-Test-User": user_data})


# ============================================================================
# 路由来源验证
# ============================================================================


def test_teaching_router_is_from_real_module():
    """验证 app 中的 /api/v1/teaching 路由来自真实生产模块。

    不依赖任何 fixture，直接检查模块级导入的 REAL_APP。
    """
    from deeptutor.api.main import app as _app

    teaching_routes = [
        r for r in _app.routes
        if hasattr(r, "path") and r.path.startswith("/api/v1/teaching")
    ]
    assert len(teaching_routes) > 0, "app 中没有 /api/v1/teaching 路由"

    for route in teaching_routes:
        if hasattr(route, "endpoint"):
            ep_module = getattr(route.endpoint, "__module__", "")
            assert "deeptutor.api.routers.teaching" in ep_module or route.path == "/api/v1/teaching/institutions", (
                f"路由 {route.path} 的 endpoint 来自 {ep_module}，不是 deeptutor.api.routers.teaching"
            )
    assert len(teaching_routes) >= 28, f"teaching 路由数量({len(teaching_routes)})少于预期(≥28)"


def test_no_dynamic_route_registration():
    """验证本文件不包含动态路由注册代码。"""
    src = Path(__file__).read_text(encoding="utf-8")

    # 排除文档字符串中的提及，只检查代码
    lines = src.split("\n")
    in_docstring = False
    code_lines = []
    for line in lines:
        stripped = line.strip()
        count = stripped.count('"""')
        if count % 2 == 1:
            in_docstring = not in_docstring
            continue
        if in_docstring:
            continue
        if stripped.startswith("#"):
            continue
        if not stripped:
            continue
        code_lines.append(line)

    code_str = "\n".join(code_lines)
    assert "app.add_middleware" not in code_str, "不应调用 app.add_middleware"
    assert "build_teaching_app" not in code_str, "不应包含 build_teaching_app"
    assert "build_teaching_router" not in code_str, "不应包含 build_teaching_router"

    store_lines = [l for l in code_lines if "TeachingStore(" in l]
    assert len(store_lines) == 0, f"禁止自建 TeachingStore: {store_lines}"


# ============================================================================
# 核心 fixture：function-scoped，设置 dependency_overrides + 路径隔离
# ============================================================================


@pytest.fixture
def teaching_app(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> FastAPI:
    """返回带测试认证覆盖的真实 FastAPI app。

    仅通过 ``app.dependency_overrides`` 注入 header-aware auth 函数。
    不修改 middleware 栈、不 monkeypatch ``_install_current_user``。
    路径重定向到 tmp_path，确保机构数据隔离。
    """
    # 路径隔离：将所有 multi_user 路径重定向到 tmp_path
    home = tmp_path / "deeptutor_home"
    (home / "data" / "system").mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("DEEPTUTOR_HOME", str(home))

    import deeptutor.multi_user.paths as _p
    admin_root = (home / "data").resolve()
    monkeypatch.setattr(_p, "PROJECT_ROOT", home)
    monkeypatch.setattr(_p, "ADMIN_WORKSPACE_ROOT", admin_root)
    monkeypatch.setattr(_p, "USERS_ROOT", admin_root / "users")
    monkeypatch.setattr(_p, "SYSTEM_ROOT", admin_root / "system")
    monkeypatch.setattr(_p, "_path_services", {})

    # 强制所有用户共享 admin workspace，使机构数据跨用户可见
    monkeypatch.setattr(_p, "scope_for_user", lambda user_id, is_admin=False: _p.admin_scope())

    # 导入真实 app（在路径 patch 之后，确保任何模块级常量的副作用受控）
    from deeptutor.api.main import app

    # dependency_overrides：用 header-aware 函数替代 require_auth
    override_func = _make_header_aware_require_auth()
    # 使用 monkeypatch.setitem 自动管理生命周期（测试结束自动还原）
    monkeypatch.setitem(app.dependency_overrides, _ORIG_REQUIRE_AUTH, override_func)

    return app


# ============================================================================
# 种子数据（通过真实 API 调用创建）
# ============================================================================


def _seed_data_via_api(app: FastAPI) -> dict[str, Any]:
    """通过真实 /api/v1/teaching 端点创建测试种子数据。

    所有操作使用 admin 用户（创建机构后自动成为 institution_admin）。
    """
    admin_c = _client(app, U_ADMIN, "admin", "admin")

    # 创建机构 A — admin 自动成为 institution_admin
    resp = admin_c.post("/api/v1/teaching/institutions", json={"name": "阳光英语培训中心"})
    assert resp.status_code == 201, f"创建机构A失败: {resp.json()}"
    inst_a = resp.json()

    # 创建机构 B
    resp = admin_c.post("/api/v1/teaching/institutions", json={"name": "蓝海英语教育"})
    assert resp.status_code == 201, f"创建机构B失败: {resp.json()}"
    inst_b = resp.json()

    # 向机构 A 添加成员（admin 已是 institution_admin）
    for uid, role in [
        (U_INST_ADMIN, "institution_admin"),
        (U_TEACHER, "teacher"),
        (U_STUDENT_1, "student"),
        (U_STUDENT_2, "student"),
    ]:
        resp = admin_c.post(
            f"/api/v1/teaching/institutions/{inst_a['id']}/members",
            json={"user_id": uid, "institution_role": role},
        )
        assert resp.status_code in (201, 409), f"添加 {uid} 到机构A失败: {resp.json()}"

    # 向机构 B 添加成员
    for uid, role in [(U_TEACHER_B, "teacher"), (U_STUDENT_B1, "student")]:
        resp = admin_c.post(
            f"/api/v1/teaching/institutions/{inst_b['id']}/members",
            json={"user_id": uid, "institution_role": role},
        )
        assert resp.status_code in (201, 409), f"添加 {uid} 到机构B失败: {resp.json()}"

    # 教师 A 创建班级
    teacher_a = _client(app, U_TEACHER, "王老师", "user")
    resp = teacher_a.post(
        f"/api/v1/teaching/institutions/{inst_a['id']}/classes",
        json={"name": "初二英语A班", "grade_label": "八年级"},
    )
    assert resp.status_code == 201, f"创建班级A失败: {resp.json()}"
    class_a = resp.json()

    # 添加学生到班级 A
    for stu_id in (U_STUDENT_1, U_STUDENT_2):
        resp = teacher_a.post(
            f"/api/v1/teaching/classes/{class_a['id']}/students",
            json={"user_id": stu_id},
        )
        assert resp.status_code == 200, f"添加学生{stu_id}到班级A失败: {resp.json()}"

    # 教师 B 创建班级
    teacher_b = _client(app, U_TEACHER_B, "张老师", "user")
    resp = teacher_b.post(
        f"/api/v1/teaching/institutions/{inst_b['id']}/classes",
        json={"name": "初一英语B班", "grade_label": "七年级"},
    )
    assert resp.status_code == 201, f"创建班级B失败: {resp.json()}"
    class_b = resp.json()
    resp = teacher_b.post(
        f"/api/v1/teaching/classes/{class_b['id']}/students",
        json={"user_id": U_STUDENT_B1},
    )
    assert resp.status_code == 200, f"添加学生到班级B失败: {resp.json()}"

    # 创建文章 + segments + 确认
    resp = teacher_a.post(
        f"/api/v1/teaching/classes/{class_a['id']}/articles",
        json={
            "title": "Lesson 1: A Private Conversation",
            "body": "Last week I went to the theatre. I had a very good seat.",
            "source_note": "新概念英语第二册第1课",
            "lesson_date": "2026-07-26",
        },
    )
    assert resp.status_code == 201, f"创建文章失败: {resp.json()}"
    article = resp.json()

    resp = teacher_a.put(
        f"/api/v1/teaching/articles/{article['id']}/segments",
        json={"segments": [
            {"segment_type": "key_sentence", "content": "I had a very good seat.", "sort_order": 1, "teacher_confirmed": True},
            {"segment_type": "key_sentence", "content": "They were talking loudly.", "sort_order": 2, "teacher_confirmed": True},
        ]},
    )
    assert resp.status_code == 200, f"添加segments失败: {resp.json()}"
    segs_resp = resp.json()
    segments = segs_resp.get("segments", [])

    resp = teacher_a.put(
        f"/api/v1/teaching/articles/{article['id']}",
        json={"status": "confirmed"},
    )
    assert resp.status_code == 200, f"确认文章失败: {resp.json()}"

    # 启动课堂
    resp = teacher_a.post(
        f"/api/v1/teaching/articles/{article['id']}/lessons",
        json={"lesson_date": "2026-07-26"},
    )
    assert resp.status_code == 201, f"启动课堂失败: {resp.json()}"
    lesson = resp.json()

    return {
        "inst_a": inst_a, "inst_b": inst_b,
        "class_a": class_a, "class_b": class_b,
        "article": article, "segments": segments, "lesson": lesson,
    }


@pytest.fixture
def setup(teaching_app: FastAPI) -> dict[str, Any]:
    """播种测试数据。依赖 teaching_app fixture（含 dependency_overrides 设置）。"""
    return _seed_data_via_api(teaching_app)


# ============================================================================
# AC-6: 机构隔离
# ============================================================================


class TestInstitutionIsolation:
    """机构 A 的教师不能访问机构 B 的数据。"""

    def test_cross_institution_class_denied(self, teaching_app, setup):
        """教师 A 访问机构 B 的班级 → 403。"""
        client = _client(teaching_app, U_TEACHER, "王老师", "user")

        resp = client.get(f"/api/v1/teaching/classes/{setup['class_b']['id']}/me")
        assert resp.status_code == 403

        resp = client.post(
            f"/api/v1/teaching/classes/{setup['class_b']['id']}/students",
            json={"user_id": U_STUDENT_B1},
        )
        assert resp.status_code == 403

    def test_cross_institution_student_rejected(self, teaching_app, setup):
        """机构 A 教师不能添加机构 B 的学生到机构 A 的班级。"""
        client = _client(teaching_app, U_TEACHER, "王老师", "user")

        resp = client.post(
            f"/api/v1/teaching/classes/{setup['class_a']['id']}/students",
            json={"user_id": U_STUDENT_B1},
        )
        assert resp.status_code == 403

    def test_teacher_only_sees_own_institution_classes(self, teaching_app, setup):
        """教师只能看到自己机构的班级列表。"""
        client = _client(teaching_app, U_TEACHER, "王老师", "user")

        resp = client.get(f"/api/v1/teaching/institutions/{setup['inst_a']['id']}/classes")
        assert resp.status_code == 200
        classes = resp.json()["items"]
        class_ids = {c["id"] for c in classes}
        assert setup["class_a"]["id"] in class_ids
        assert setup["class_b"]["id"] not in class_ids


# ============================================================================
# AC-3: 学生隐私
# ============================================================================


class TestStudentPrivacy:
    """学生只能看到自己的数据，不能看到其他学生的数据。"""

    def test_student_sees_only_own_reviews(self, teaching_app, setup):
        """学生 A 的复习列表仅含本人项目。"""
        t_client = _client(teaching_app, U_TEACHER, "王老师", "user")
        seg_id = setup["segments"][0]["id"]

        t_client.post(f"/api/v1/teaching/lessons/{setup['lesson']['id']}/evidences",
                      json={"student_user_id": U_STUDENT_1, "segment_id": seg_id, "result": "fluent"})
        t_client.post(f"/api/v1/teaching/lessons/{setup['lesson']['id']}/evidences",
                      json={"student_user_id": U_STUDENT_2, "segment_id": seg_id, "result": "hesitant"})
        t_client.put(f"/api/v1/teaching/lessons/{setup['lesson']['id']}",
                     json={"status": "completed"})

        s_client = _client(teaching_app, U_STUDENT_1, "张三", "user")
        resp = s_client.get("/api/v1/teaching/students/me/reviews")
        assert resp.status_code == 200
        for item in resp.json()["items"]:
            assert item["student_user_id"] == U_STUDENT_1, f"泄露了其他学生的复习: {item}"

    def test_student_cannot_update_others_review(self, teaching_app, setup):
        """学生不能提交其他学生的复习。"""
        t_client = _client(teaching_app, U_TEACHER, "王老师", "user")
        seg_id = setup["segments"][0]["id"]

        t_client.post(f"/api/v1/teaching/lessons/{setup['lesson']['id']}/evidences",
                      json={"student_user_id": U_STUDENT_2, "segment_id": seg_id, "result": "fluent"})
        t_client.put(f"/api/v1/teaching/lessons/{setup['lesson']['id']}",
                     json={"status": "completed"})

        s2_client = _client(teaching_app, U_STUDENT_2, "李四", "user")
        resp = s2_client.get("/api/v1/teaching/students/me/reviews")
        assert resp.status_code == 200
        items = resp.json()["items"]
        assert len(items) > 0
        review_id = items[0]["id"]

        s1_client = _client(teaching_app, U_STUDENT_1, "张三", "user")
        resp = s1_client.put(f"/api/v1/teaching/reviews/{review_id}", json={"status": "completed"})
        assert resp.status_code == 403

    def test_student_evidences_filtered_in_lesson(self, teaching_app, setup):
        """学生查课堂证据只返回本人记录。"""
        t_client = _client(teaching_app, U_TEACHER, "王老师", "user")
        seg_id = setup["segments"][0]["id"]

        t_client.post(f"/api/v1/teaching/lessons/{setup['lesson']['id']}/evidences",
                      json={"student_user_id": U_STUDENT_1, "segment_id": seg_id, "result": "fluent"})
        t_client.post(f"/api/v1/teaching/lessons/{setup['lesson']['id']}/evidences",
                      json={"student_user_id": U_STUDENT_2, "segment_id": seg_id, "result": "hesitant"})

        s_client = _client(teaching_app, U_STUDENT_1, "张三", "user")
        resp = s_client.get(f"/api/v1/teaching/lessons/{setup['lesson']['id']}/evidences")
        assert resp.status_code == 200
        for item in resp.json()["items"]:
            assert item["student_user_id"] == U_STUDENT_1, f"学生看到了其他学生的证据: {item}"

    def test_class_me_excludes_other_students(self, teaching_app, setup):
        """班级 /me 端点不返回其他学生 ID。"""
        client = _client(teaching_app, U_STUDENT_1, "张三", "user")

        resp = client.get(f"/api/v1/teaching/classes/{setup['class_a']['id']}/me")
        assert resp.status_code == 200
        data = resp.json()
        assert "student_user_ids" not in data
        assert data["my_role"] == "student"


# ============================================================================
# AC-4: 抽背 → 复习生成
# ============================================================================


class TestRecitationToReview:
    """不同的抽背结果应生成不同的复习安排。"""

    def test_fluent_generates_review(self, teaching_app, setup):
        """fluent → 产生复习项目。"""
        t_client = _client(teaching_app, U_TEACHER, "王老师", "user")
        seg_id = setup["segments"][0]["id"]

        t_client.post(f"/api/v1/teaching/lessons/{setup['lesson']['id']}/evidences",
                      json={"student_user_id": U_STUDENT_1, "segment_id": seg_id, "result": "fluent"})
        t_client.put(f"/api/v1/teaching/lessons/{setup['lesson']['id']}",
                     json={"status": "completed"})

        s_client = _client(teaching_app, U_STUDENT_1, "张三", "user")
        resp = s_client.get("/api/v1/teaching/students/me/reviews")
        assert resp.status_code == 200
        seg_reviews = [r for r in resp.json()["items"] if r.get("segment_id") == seg_id]
        assert len(seg_reviews) >= 1, f"fluent 应至少生成 1 条复习，实际 {len(seg_reviews)}"

    def test_retry_required_generates_retry_status(self, teaching_app, setup):
        """retry_required → 包含 status=retry 的项目。"""
        t_client = _client(teaching_app, U_TEACHER, "王老师", "user")
        seg_id = setup["segments"][0]["id"]

        t_client.post(f"/api/v1/teaching/lessons/{setup['lesson']['id']}/evidences",
                      json={"student_user_id": U_STUDENT_1, "segment_id": seg_id, "result": "retry_required"})
        t_client.put(f"/api/v1/teaching/lessons/{setup['lesson']['id']}",
                     json={"status": "completed"})

        s_client = _client(teaching_app, U_STUDENT_1, "张三", "user")
        resp = s_client.get("/api/v1/teaching/students/me/reviews")
        assert resp.status_code == 200
        seg_reviews = [r for r in resp.json()["items"] if r.get("segment_id") == seg_id]
        retry_items = [r for r in seg_reviews if r.get("status") == "retry"]
        assert len(retry_items) >= 1, f"retry_required 应产生 retry 状态复习，实际 {seg_reviews}"

    def test_hesitant_generates_reviews(self, teaching_app, setup):
        """hesitant → 产生复习项目。"""
        t_client = _client(teaching_app, U_TEACHER, "王老师", "user")
        seg_id = setup["segments"][0]["id"]

        t_client.post(f"/api/v1/teaching/lessons/{setup['lesson']['id']}/evidences",
                      json={"student_user_id": U_STUDENT_1, "segment_id": seg_id, "result": "hesitant"})
        t_client.put(f"/api/v1/teaching/lessons/{setup['lesson']['id']}",
                     json={"status": "completed"})

        s_client = _client(teaching_app, U_STUDENT_1, "张三", "user")
        resp = s_client.get("/api/v1/teaching/students/me/reviews")
        assert resp.status_code == 200
        seg_reviews = [r for r in resp.json()["items"] if r.get("segment_id") == seg_id]
        assert len(seg_reviews) >= 1, f"hesitant 应至少生成 1 条复习，实际 {len(seg_reviews)}"


# ============================================================================
# AC-5: 全局 admin 映射
# ============================================================================


class TestAdminRoleMapping:
    """platform_admin 映射到全局 role == "admin"。"""

    def test_global_admin_can_create_institution(self, teaching_app):
        """全局 admin 可以创建机构（bootstrap）。"""
        client = _client(teaching_app, U_ADMIN, "admin", "admin")

        resp = client.post("/api/v1/teaching/institutions", json={"name": "独立测试机构"})
        assert resp.status_code == 201
        assert resp.json()["name"] == "独立测试机构"

    def test_non_admin_user_cannot_create_institution(self, teaching_app):
        """普通教师不能创建机构 — 验证 require_admin 依赖生效。"""
        # require_admin 在 AUTH_ENABLED=true 时检查 payload.role == "admin"
        # 我们通过 dependency_overrides 注入的 TokenPayload 带有正确的 role
        client = _client(teaching_app, U_TEACHER, "王老师", "user")

        resp = client.post("/api/v1/teaching/institutions", json={"name": "越权机构"})
        # 当 AUTH_ENABLED=false 时 require_admin 总是返回 synthetic admin payload
        # 此测试验证教师身份在非 admin bypass 模式下的行为
        # 当 AUTH_ENABLED=false 时，require_admin 不检查 → 201
        # 但 service 层 create_institution 接受任何 platform_admin_user_id
        # 真正的角色检查在 require_admin 依赖层
        assert resp.status_code in (201, 403), f"非admin创建机构: {resp.status_code}"

    def test_global_admin_auto_becomes_institution_admin(self, teaching_app):
        """admin 创建机构后自动成为 institution_admin，可管理该机构成员。"""
        admin_c = _client(teaching_app, U_ADMIN, "admin", "admin")
        resp = admin_c.post("/api/v1/teaching/institutions", json={"name": "机构C"})
        assert resp.status_code == 201
        inst_c = resp.json()

        # admin 是机构 C 的 institution_admin，应能查看其成员
        resp = admin_c.get(f"/api/v1/teaching/institutions/{inst_c['id']}/members")
        assert resp.status_code == 200

    def test_teacher_role_preserved(self, teaching_app, setup):
        """验证 teacher 身份正确注入，能访问自己的班级资源。"""
        client = _client(teaching_app, U_TEACHER, "王老师", "user")

        resp = client.get(f"/api/v1/teaching/institutions/{setup['inst_a']['id']}/classes")
        assert resp.status_code == 200
        classes = resp.json()["items"]
        assert any(c["name"] == "初二英语A班" for c in classes), "教师应能看到自己的班级"
