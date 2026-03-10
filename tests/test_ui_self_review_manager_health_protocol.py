"""Health protocol tests for UiSelfReviewManager (batch B)."""

from core.ui_self_review import UiSelfReviewManager
from core.manager_health_protocol import HealthStatus, LifecycleState


class _DummyConfig:
    pass


def test_ui_self_review_manager_get_status(tmp_path) -> None:
    mgr = UiSelfReviewManager(workspace_root=tmp_path, config=_DummyConfig())
    status = mgr.get_status()

    assert status["type"] == "UiSelfReviewManager"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status


def test_ui_self_review_manager_health_check(tmp_path) -> None:
    mgr = UiSelfReviewManager(workspace_root=tmp_path, config=_DummyConfig())
    result = mgr.health_check()

    assert result.is_healthy is True
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["workspace_root_exists"] is True


def test_ui_self_review_manager_lifecycle_state(tmp_path) -> None:
    mgr = UiSelfReviewManager(workspace_root=tmp_path, config=_DummyConfig())
    assert mgr.lifecycle_state == LifecycleState.RUNNING
