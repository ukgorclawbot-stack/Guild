"""Health protocol tests for EnvironmentManager (batch A)."""

from core.environment_config import EnvironmentManager
from core.manager_health_protocol import HealthStatus, LifecycleState


def test_environment_manager_get_status() -> None:
    mgr = EnvironmentManager()
    status = mgr.get_status()

    assert status["type"] == "EnvironmentManager"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status


def test_environment_manager_health_check() -> None:
    mgr = EnvironmentManager()
    result = mgr.health_check()

    assert result.is_healthy is True
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["config_dir_accessible"] is True


def test_environment_manager_lifecycle_state() -> None:
    mgr = EnvironmentManager()
    assert mgr.lifecycle_state == LifecycleState.RUNNING
