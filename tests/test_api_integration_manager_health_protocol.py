"""Health protocol tests for APIIntegrationManager (batch A)."""

from core.api_integration import APIIntegrationManager
from core.manager_health_protocol import HealthStatus, LifecycleState


def test_api_integration_manager_get_status() -> None:
    mgr = APIIntegrationManager()
    status = mgr.get_status()

    assert status["type"] == "APIIntegrationManager"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status


def test_api_integration_manager_health_check() -> None:
    mgr = APIIntegrationManager()
    result = mgr.health_check()

    assert result.is_healthy is True
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["endpoint_registry_accessible"] is True


def test_api_integration_manager_lifecycle_state() -> None:
    mgr = APIIntegrationManager()
    assert mgr.lifecycle_state == LifecycleState.RUNNING
