"""Health protocol tests for ConnectionPoolManager (batch G)."""

from core.optimization.connection_pool import ConnectionPoolManager
from core.manager_health_protocol import HealthStatus, LifecycleState


def test_connection_pool_manager_get_status() -> None:
    mgr = ConnectionPoolManager()
    status = mgr.get_status()

    assert status["type"] == "ConnectionPoolManager"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status


def test_connection_pool_manager_health_check() -> None:
    mgr = ConnectionPoolManager()
    result = mgr.health_check()

    assert result.is_healthy is True
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["pool_registry_accessible"] is True


def test_connection_pool_manager_lifecycle_state() -> None:
    mgr = ConnectionPoolManager()
    assert mgr.lifecycle_state == LifecycleState.RUNNING
