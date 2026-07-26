"""验证机构教学数据使用管理员共享 workspace，而非当前用户私有 workspace。"""

from pathlib import Path

from deeptutor.teaching import storage as storageModule
from deeptutor.teaching.storage import TeachingStore


class _FakeAdminPathService:
    """为路径测试提供最小的管理员 workspace 替身。"""

    def __init__(self, workspaceRoot: Path) -> None:
        self.workspaceRoot = workspaceRoot

    def get_workspace_dir(self) -> Path:
        return self.workspaceRoot


def testTeachingStoreUsesSharedAdminWorkspace(tmp_path, monkeypatch) -> None:
    """教师切换用户后仍应读取管理员创建的同一份机构教学数据。"""

    sharedWorkspace = tmp_path / "admin" / "workspace"
    fakePathService = _FakeAdminPathService(sharedWorkspace)
    monkeypatch.setattr(
        storageModule,
        "get_admin_path_service",
        lambda: fakePathService,
    )

    teachingStore = TeachingStore()

    assert teachingStore._root == sharedWorkspace / "teaching"
