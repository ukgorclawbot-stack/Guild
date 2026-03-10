"""Health protocol tests for HiveIntegrationManager (batch C)."""

from core.hive_integration import HiveIntegrationManager
from core.manager_health_protocol import HealthStatus, LifecycleState


class _DummyHub:
    pass


def test_hive_integration_manager_get_status() -> None:
    mgr = HiveIntegrationManager(hub=_DummyHub())
    status = mgr.get_status()

    assert status["type"] == "HiveIntegrationManager"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status


def test_hive_integration_manager_health_check() -> None:
    mgr = HiveIntegrationManager(hub=_DummyHub())
    result = mgr.health_check()

    assert result.is_healthy is True
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["hub_present"] is True


def test_hive_integration_manager_lifecycle_state() -> None:
    mgr = HiveIntegrationManager(hub=_DummyHub())
    assert mgr.lifecycle_state == LifecycleState.RUNNING
