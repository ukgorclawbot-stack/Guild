"""Health protocol tests for DeploymentManager (batch A)."""

from core.deployment import DeploymentManager
from core.manager_health_protocol import HealthStatus, LifecycleState


def test_deployment_manager_get_status() -> None:
    mgr = DeploymentManager(app_name="demo")
    status = mgr.get_status()

    assert status["type"] == "DeploymentManager"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status


def test_deployment_manager_health_check() -> None:
    mgr = DeploymentManager(app_name="demo")
    result = mgr.health_check()

    assert result.is_healthy is True
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["version_store_accessible"] is True


def test_deployment_manager_lifecycle_state() -> None:
    mgr = DeploymentManager(app_name="demo")
    assert mgr.lifecycle_state == LifecycleState.RUNNING
