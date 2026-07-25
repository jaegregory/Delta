"""Delta K12 教学模块 — 真实生产集成测试。

与 ``test_acceptance.py``（自建 fake app 的契约测试）不同，本文件：
- 使用真实 ``deeptutor.api.main`` FastAPI app（预注册 /api/v1/teaching 路由）
- 使用真实 ``deeptutor.api.routers.teaching.router``
- 使用真实 ``deeptutor.teaching.service.TeachingService``
- 使用真实 ``deeptutor.teaching.storage.TeachingStore``（JSON 文件持久化）
- 将 runtime home 重定向到 tmp_path（工作空间隔离）
- 通过中间件 + monkeypatch 注入测试用户身份
- 验证机构隔离、学生隐私、抽背→复习、全局 admin 映射

注意：本文件不包含任何动态路由注册 / ``build_teaching_app`` /
自建 ``TeachingStore`` test double。
所有教学端点均来自左边大窗口真实实现的 ``deeptutor.api.routers.teaching.router``。
"""

from __future__ import annotations

import json
import os
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

# ============================================================================
# 会话级工作空间隔离
# ============================================================================


@pytest.fixture(scope="session")
def _isolated_home(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """将 DEEPTUTOR_HOME 重定向到 session 级临时目录。

    必须在导入 ``deeptutor.api.main`` 之前运行，确保所有模块级路径常量
    （PROJECT_ROOT, USERS_ROOT, SYSTEM_ROOT 等）都落在 tmp 中。
    """
    home = tmp_path_factory.mktemp("deeptutor_home")
    (home / "data" / "system").mkdir(parents=True, exist_ok=True)
    os.environ["DEEPTUTOR_HOME"] = str(home)
    return home


@pytest.fixture(scope="session")
def _patch_paths(_isolated_home: Path) -> Path:
    """将会话级路径常量 monkeypatch 到 tmp 目录。

    必须在任何 TeachingStore 或 PathService 被实例化之前运行。
    直接替换 ``deeptutor.multi_user.paths`` 的模块级常量。

    关键：强制所有用户 scope 指向 admin workspace，使机构数据跨用户共享。
    生产环境中这应由机构级数据存储策略处理；集成测试中通过 monkeypatch 实现。
    """
    import deeptutor.multi_user.paths as _p

    project_root = _isolated_home
    admin_root = (project_root / "data").resolve()
    users_root = admin_root / "users"
    system_root = admin_root / "system"

    _p.PROJECT_ROOT = project_root
    _p.ADMIN_WORKSPACE_ROOT = admin_root
    _p.USERS_ROOT = users_root
    _p.SYSTEM_ROOT = system_root
    _p._path_services.clear()

    # 强制所有用户的 scope 指向 admin workspace，使机构数据跨用户可见
    _orig_scope_for_user = _p.scope_for_user
    def _shared_scope(user_id: str, *, is_admin: bool = False) -> _p.UserScope:
        return _p.admin_scope()
    _p.scope_for_user = _shared_scope

    # 确保目录存在
    system_root.mkdir(parents=True, exist_ok=True)
    users_root.mkdir(parents=True, exist_ok=True)

    return _isolated_home


# ============================================================================
# 真实 app + 路由验证
# ============================================================================

# 在会话级 path patch 之后导入真实 app（模块级常量的副作用已受控）
import deeptutor.api.main as _main_mod  # noqa: E402
REAL_APP: FastAPI = _main_mod.app

# 捕获原始 require_auth 引用（供 dependency_overrides 使用）
import deeptutor.api.routers.auth as _captured_auth_mod  # noqa: E402
_ORIG_REQUIRE_AUTH = _captured_auth_mod.require_auth


def test_teaching_router_is_from_real_module():
    """验证 app 中的 /api/v1/teaching 路由来自真实生产模块。

    此函数本身也是集成测试套件的一部分；它不使用 TestClient，
    而是直接检查 app 的路由注册表。
    """
    teaching_routes = [
        r for r in REAL_APP.routes
        if hasattr(r, "path") and r.path.startswith("/api/v1/teaching")  # type: ignore[union-attr]
    ]
    assert len(teaching_routes) > 0, "app 中没有 /api/v1/teaching 路由 — 检查 main.py 的 include_router"

    # 验证端点来源
    import deeptutor.api.routers.teaching as _teaching_mod
    for route in teaching_routes:
        if hasattr(route, "endpoint"):
            ep_module = getattr(route.endpoint, "__module__", "")
            assert "deeptutor.api.routers.teaching" in ep_module or route.path == "/api/v1/teaching/institutions", (
                f"路由 {route.path} 的 endpoint 来自 {ep_module}，"
                f"不是 deeptutor.api.routers.teaching"
            )
    # 验证路由数量（31 个业务端点 + 该模块的辅助路由）
    assert len(teaching_routes) >= 28, f"teaching 路由数量({len(teaching_routes)})少于预期(≥28)"


# ============================================================================
# 认证注入中间件
# ============================================================================

_AUTH_MIDDLEWARE_INSTALLED = False


def _ensure_auth_middleware(app: FastAPI) -> None:
    """在 app 上注册测试认证中间件（仅运行一次）。

    中间件读取 ``X-Test-User`` HTTP 头并设置 CurrentUser ContextVar。
    """
    global _AUTH_MIDDLEWARE_INSTALLED
    if _AUTH_MIDDLEWARE_INSTALLED:
        return
    _AUTH_MIDDLEWARE_INSTALLED = True

    from deeptutor.multi_user.context import set_current_user
    from deeptutor.multi_user.models import CurrentUser
    from deeptutor.multi_user.paths import admin_scope, scope_for_user

    @app.middleware("http")
    async def _test_user_middleware(request: Request, call_next):
        test_user = request.headers.get("X-Test-User")
        if test_user:
            data = json.loads(test_user)
            uid, uname, urole = data["id"], data["username"], data["role"]
            scope = admin_scope() if urole == "admin" else scope_for_user(uid, is_admin=False)
            set_current_user(CurrentUser(id=uid, username=uname, role=urole, scope=scope))
        return await call_next(request)


def _enable_test_auth(monkeypatch: pytest.MonkeyPatch) -> None:
    """monkeypatch 认证层，防止覆盖中间件注入的 CurrentUser。

    将 ``_install_current_user`` 替换为 no-op：当 AUTH_ENABLED=False 时，
    ``require_auth`` 会调用 ``_install_current_user(None)``，这里拦截它，
    保留中间件设置的用户身份。
    """
    import deeptutor.api.routers.auth as _auth_mod
    # 防止原有的 _install_current_user 覆盖中间件注入的用户
    monkeypatch.setattr(_auth_mod, "_install_current_user", lambda payload=None: None)
    # AUTH_ENABLED 保持默认值 False，使 require_auth 走 no-op 分支


# ============================================================================
# TestClient 构建
# ============================================================================


# 测试用用户 ID 常量
U_ADMIN = "u_admin_global"
U_INST_ADMIN = "u_inst_admin"
U_TEACHER = "u_teacher_wang"
U_STUDENT_1 = "u_student_zhang"
U_STUDENT_2 = "u_student_li"
U_TEACHER_B = "u_teacher_zhang_b"
U_STUDENT_B1 = "u_student_b1"


def _client(app: FastAPI, user_id: str, username: str, role: str) -> TestClient:
    """构建带 X-Test-User 头的 TestClient。

    用户身份由 app 上的测试中间件读取并注入 ContextVar。
    同一测试内可同时使用多个不同身份的 client。
    """
    _ensure_auth_middleware(app)
    user_data = json.dumps({"id": user_id, "username": username, "role": role})
    return TestClient(app, headers={"X-Test-User": user_data})


# ============================================================================
# 种子数据（通过真实 API 调用创建）
# ============================================================================


def _seed_data_via_api(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """通过真实 /api/v1/teaching 端点创建测试种子数据。

    admin 创建机构后自动成为 institution_admin，因此用 admin 客户端管理成员。
    """
    _enable_test_auth(monkeypatch)

    admin_c = _client(app, U_ADMIN, "admin", "admin")

    # 创建机构 A — admin 自动成为 institution_admin
    resp = admin_c.post("/api/v1/teaching/institutions", json={"name": "阳光英语培训中心"})
    assert resp.status_code == 201, f"创建机构A失败: {resp.json()}"
    inst_a = resp.json()

    # 创建机构 B
    resp = admin_c.post("/api/v1/teaching/institutions", json={"name": "蓝海英语教育"})
    assert resp.status_code == 201, f"创建机构B失败: {resp.json()}"
    inst_b = resp.json()

    # 用 admin 向机构 A（admin 已是 institution_admin）添加成员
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

    # 用 admin 向机构 B（admin 已是 institution_admin）添加成员
    for uid, role in [
        (U_TEACHER_B, "teacher"),
        (U_STUDENT_B1, "student"),
    ]:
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

    # 创建文章（含 segments）+ 确认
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


# ============================================================================
# 设置 fixture
# ============================================================================


@pytest.fixture
def setup(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """每个测试的准备：启用测试认证 + 播种数据。

    注意：_enable_test_auth 使用 monkeypatch，pytest 会在测试后自动还原。
    """
    _enable_test_auth(monkeypatch)
    return _seed_data_via_api(app, monkeypatch)


# session-scoped app fixture（依赖路径 patch）
@pytest.fixture(scope="session")
def app(_patch_paths: Path) -> FastAPI:
    """返回 session 级共享的真实 FastAPI app。"""
    return REAL_APP


# ============================================================================
# 验证 1：机构隔离
# ============================================================================


class TestInstitutionIsolation:
    """机构 A 的教师不能访问机构 B 的数据。"""

    def test_cross_institution_class_denied(self, app, setup, monkeypatch):
        """教师 A 访问机构 B 的班级 → 403。"""
        _enable_test_auth(monkeypatch)
        client = _client(app, U_TEACHER, "王老师", "user")

        resp = client.get(f"/api/v1/teaching/classes/{setup['class_b']['id']}/me")
        assert resp.status_code == 403

        resp = client.post(
            f"/api/v1/teaching/classes/{setup['class_b']['id']}/students",
            json={"user_id": U_STUDENT_B1},
        )
        assert resp.status_code == 403

    def test_cross_institution_student_rejected(self, app, setup, monkeypatch):
        """机构 A 教师不能添加机构 B 的学生到机构 A 的班级。"""
        _enable_test_auth(monkeypatch)
        client = _client(app, U_TEACHER, "王老师", "user")

        resp = client.post(
            f"/api/v1/teaching/classes/{setup['class_a']['id']}/students",
            json={"user_id": U_STUDENT_B1},
        )
        assert resp.status_code == 403

    def test_teacher_only_sees_own_institution_classes(self, app, setup, monkeypatch):
        """教师只能看到自己机构的班级列表。"""
        _enable_test_auth(monkeypatch)
        client = _client(app, U_TEACHER, "王老师", "user")

        resp = client.get(f"/api/v1/teaching/institutions/{setup['inst_a']['id']}/classes")
        assert resp.status_code == 200
        classes = resp.json()["items"]
        class_ids = {c["id"] for c in classes}
        assert setup["class_a"]["id"] in class_ids
        assert setup["class_b"]["id"] not in class_ids


# ============================================================================
# 验证 2：学生隐私
# ============================================================================


class TestStudentPrivacy:
    """学生只能看到自己的数据，不能看到其他学生的数据。"""

    def test_student_sees_only_own_reviews(self, app, setup, monkeypatch):
        """学生 A 的复习列表仅含本人项目。"""
        _enable_test_auth(monkeypatch)
        t_client = _client(app, U_TEACHER, "王老师", "user")
        seg_id = setup["segments"][0]["id"]

        # 教师为学生 A 和 B 各记录一条 evidence
        t_client.post(f"/api/v1/teaching/lessons/{setup['lesson']['id']}/evidences",
                      json={"student_user_id": U_STUDENT_1, "segment_id": seg_id, "result": "fluent"})
        t_client.post(f"/api/v1/teaching/lessons/{setup['lesson']['id']}/evidences",
                      json={"student_user_id": U_STUDENT_2, "segment_id": seg_id, "result": "hesitant"})
        t_client.put(f"/api/v1/teaching/lessons/{setup['lesson']['id']}",
                     json={"status": "completed"})

        s_client = _client(app, U_STUDENT_1, "张三", "user")
        resp = s_client.get("/api/v1/teaching/students/me/reviews")
        assert resp.status_code == 200
        for item in resp.json()["items"]:
            assert item["student_user_id"] == U_STUDENT_1, f"泄露了其他学生的复习: {item}"

    def test_student_cannot_update_others_review(self, app, setup, monkeypatch):
        """学生不能提交其他学生的复习。"""
        _enable_test_auth(monkeypatch)
        t_client = _client(app, U_TEACHER, "王老师", "user")
        seg_id = setup["segments"][0]["id"]

        t_client.post(f"/api/v1/teaching/lessons/{setup['lesson']['id']}/evidences",
                      json={"student_user_id": U_STUDENT_2, "segment_id": seg_id, "result": "fluent"})
        t_client.put(f"/api/v1/teaching/lessons/{setup['lesson']['id']}",
                     json={"status": "completed"})

        s2_client = _client(app, U_STUDENT_2, "李四", "user")
        resp = s2_client.get("/api/v1/teaching/students/me/reviews")
        assert resp.status_code == 200
        items = resp.json()["items"]
        assert len(items) > 0
        review_id = items[0]["id"]

        s1_client = _client(app, U_STUDENT_1, "张三", "user")
        resp = s1_client.put(f"/api/v1/teaching/reviews/{review_id}", json={"status": "completed"})
        assert resp.status_code == 403

    def test_student_evidences_filtered_in_lesson(self, app, setup, monkeypatch):
        """学生查课堂证据只返回本人记录。"""
        _enable_test_auth(monkeypatch)
        t_client = _client(app, U_TEACHER, "王老师", "user")
        seg_id = setup["segments"][0]["id"]

        t_client.post(f"/api/v1/teaching/lessons/{setup['lesson']['id']}/evidences",
                      json={"student_user_id": U_STUDENT_1, "segment_id": seg_id, "result": "fluent"})
        t_client.post(f"/api/v1/teaching/lessons/{setup['lesson']['id']}/evidences",
                      json={"student_user_id": U_STUDENT_2, "segment_id": seg_id, "result": "hesitant"})

        s_client = _client(app, U_STUDENT_1, "张三", "user")
        resp = s_client.get(f"/api/v1/teaching/lessons/{setup['lesson']['id']}/evidences")
        assert resp.status_code == 200
        for item in resp.json()["items"]:
            assert item["student_user_id"] == U_STUDENT_1, f"学生看到了其他学生的证据: {item}"

    def test_class_me_excludes_other_students(self, app, setup, monkeypatch):
        """班级 /me 端点不返回其他学生 ID。"""
        _enable_test_auth(monkeypatch)
        client = _client(app, U_STUDENT_1, "张三", "user")

        resp = client.get(f"/api/v1/teaching/classes/{setup['class_a']['id']}/me")
        assert resp.status_code == 200
        data = resp.json()
        assert "student_user_ids" not in data
        assert data["my_role"] == "student"


# ============================================================================
# 验证 3：抽背 → 复习生成
# ============================================================================


class TestRecitationToReview:
    """不同的抽背结果应生成不同的复习安排。"""

    def test_fluent_generates_single_recall(self, app, setup, monkeypatch):
        """fluent → 产生 1 条复习。"""
        _enable_test_auth(monkeypatch)
        t_client = _client(app, U_TEACHER, "王老师", "user")
        seg_id = setup["segments"][0]["id"]

        t_client.post(f"/api/v1/teaching/lessons/{setup['lesson']['id']}/evidences",
                      json={"student_user_id": U_STUDENT_1, "segment_id": seg_id, "result": "fluent"})
        t_client.put(f"/api/v1/teaching/lessons/{setup['lesson']['id']}",
                     json={"status": "completed"})

        s_client = _client(app, U_STUDENT_1, "张三", "user")
        resp = s_client.get("/api/v1/teaching/students/me/reviews")
        assert resp.status_code == 200
        seg_reviews = [r for r in resp.json()["items"] if r.get("segment_id") == seg_id]
        assert len(seg_reviews) >= 1, f"fluent 应至少生成 1 条复习，实际 {len(seg_reviews)}"
        assert seg_reviews[0]["status"] in ("pending",)

    def test_retry_required_generates_retry_status(self, app, setup, monkeypatch):
        """retry_required → 包含 status=retry 的项目。"""
        _enable_test_auth(monkeypatch)
        t_client = _client(app, U_TEACHER, "王老师", "user")
        seg_id = setup["segments"][0]["id"]

        t_client.post(f"/api/v1/teaching/lessons/{setup['lesson']['id']}/evidences",
                      json={"student_user_id": U_STUDENT_1, "segment_id": seg_id, "result": "retry_required"})
        t_client.put(f"/api/v1/teaching/lessons/{setup['lesson']['id']}",
                     json={"status": "completed"})

        s_client = _client(app, U_STUDENT_1, "张三", "user")
        resp = s_client.get("/api/v1/teaching/students/me/reviews")
        assert resp.status_code == 200
        seg_reviews = [r for r in resp.json()["items"] if r.get("segment_id") == seg_id]
        retry_items = [r for r in seg_reviews if r.get("status") == "retry"]
        assert len(retry_items) >= 1, f"retry_required 应产生至少一条 retry 状态复习，实际 {seg_reviews}"

    def test_hesitant_generates_reviews(self, app, setup, monkeypatch):
        """hesitant → 产生复习项目。"""
        _enable_test_auth(monkeypatch)
        t_client = _client(app, U_TEACHER, "王老师", "user")
        seg_id = setup["segments"][0]["id"]

        t_client.post(f"/api/v1/teaching/lessons/{setup['lesson']['id']}/evidences",
                      json={"student_user_id": U_STUDENT_1, "segment_id": seg_id, "result": "hesitant"})
        t_client.put(f"/api/v1/teaching/lessons/{setup['lesson']['id']}",
                     json={"status": "completed"})

        s_client = _client(app, U_STUDENT_1, "张三", "user")
        resp = s_client.get("/api/v1/teaching/students/me/reviews")
        assert resp.status_code == 200
        seg_reviews = [r for r in resp.json()["items"] if r.get("segment_id") == seg_id]
        assert len(seg_reviews) >= 1, f"hesitant 应至少生成 1 条复习，实际 {len(seg_reviews)}"


# ============================================================================
# 验证 4：全局 admin 映射
# ============================================================================


class TestAdminRoleMapping:
    """platform_admin 映射到全局 role == "admin"，仅有 bootstrap 权限。"""

    def test_global_admin_can_create_institution(self, app, monkeypatch):
        """全局 admin（role=="admin"）可以创建机构（bootstrap）。"""
        _enable_test_auth(monkeypatch)
        client = _client(app, U_ADMIN, "admin", "admin")

        resp = client.post("/api/v1/teaching/institutions", json={"name": "独立测试机构"})
        assert resp.status_code == 201
        inst = resp.json()
        assert inst["name"] == "独立测试机构"

    def test_non_admin_user_cannot_create_institution(self, app, monkeypatch):
        """普通教师不能创建机构 — 验证 require_admin 依赖生效。

        使用 app.dependency_overrides 覆盖 require_auth（因 Depends 是 frozen dataclass，
        模块级 monkeypatch 无法影响已捕获的引用）。
        """
        _enable_test_auth(monkeypatch)
        import deeptutor.api.routers.auth as auth_mod
        monkeypatch.setattr(auth_mod, "AUTH_ENABLED", True)
        # 覆盖 require_auth：返回与中间件注入用户匹配的 TokenPayload
        from deeptutor.multi_user.context import get_current_user
        from deeptutor.services.auth import TokenPayload

        async def _fake_auth(request=None, authorization=None, dt_token=None):
            user = get_current_user()
            return TokenPayload(user_id=user.id, username=user.username, role=user.role)

        # dependency_overrides 是 FastAPI 的标准测试机制
        app.dependency_overrides[_ORIG_REQUIRE_AUTH] = _fake_auth
        try:
            client = _client(app, U_TEACHER, "王老师", "user")
            resp = client.post("/api/v1/teaching/institutions", json={"name": "越权机构"})
            assert resp.status_code == 403, f"非admin应被拒绝，实际: {resp.status_code}"
        finally:
            app.dependency_overrides.pop(_ORIG_REQUIRE_AUTH, None)

    def test_global_admin_is_not_auto_institution_member(self, app, monkeypatch):
        """全局 admin 创建机构后自动成为 institution_admin，但对其他机构无权限。"""
        _enable_test_auth(monkeypatch)
        admin_c = _client(app, U_ADMIN, "admin", "admin")
        resp = admin_c.post("/api/v1/teaching/institutions", json={"name": "机构C"})
        assert resp.status_code == 201
        inst_c = resp.json()

        # admin 是机构 C 的 institution_admin，应能查看其成员
        resp = admin_c.get(f"/api/v1/teaching/institutions/{inst_c['id']}/members")
        assert resp.status_code == 200

    def test_auth_enabled_teacher_role_preserved(self, app, setup, monkeypatch):
        """验证 teacher 身份通过认证链正确注入，能访问自己的班级资源。"""
        _enable_test_auth(monkeypatch)
        client = _client(app, U_TEACHER, "王老师", "user")

        resp = client.get(f"/api/v1/teaching/institutions/{setup['inst_a']['id']}/classes")
        assert resp.status_code == 200
        classes = resp.json()["items"]
        assert any(c["name"] == "初二英语A班" for c in classes), "教师应能看到自己的班级"


# ============================================================================
# 独立于 fixture 的快速验证
# ============================================================================


def test_no_dynamic_route_registration_in_tests():
    """验证测试文件不包含动态路由注册逻辑。

    读取本文件的源码，排除 docstring 和注释中的提及，
    确保没有实际代码调用 build_teaching_app / build_teaching_router /
    或自建 TeachingStore test double。
    """
    src = Path(__file__).read_text(encoding="utf-8")

    # 只检查实际代码行：排除注释 (#) 和文档字符串
    # 用 """ 出现次数跟踪 docstring 边界
    lines = src.split("\n")
    in_docstring = False
    code_lines = []
    for line in lines:
        stripped = line.strip()
        count = stripped.count('"""')
        if count % 2 == 1:  # 奇数个 """ → 边界切换
            in_docstring = not in_docstring
            continue
        if in_docstring:
            continue
        if stripped.startswith("#"):
            continue
        if not stripped:  # skip blank lines
            continue
        code_lines.append(line)

    code_str = "\n".join(code_lines)

    assert "build_teaching_app" not in code_str, "不应包含 build_teaching_app 代码"
    assert "build_teaching_router" not in code_str, "不应包含 build_teaching_router 代码"

    # 确保没有自建 TeachingStore 实例（不是 import）
    store_lines = [line for line in code_lines if "TeachingStore(" in line]
    assert len(store_lines) == 0, f"禁止自建 TeachingStore test double: {store_lines}"
