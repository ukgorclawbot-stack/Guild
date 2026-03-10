"""Health protocol tests for IPCConnectionPoolManager (batch D)."""

from core.ipc_connection_pool import IPCConnectionPoolManager
from core.manager_health_protocol import HealthStatus, LifecycleState


def test_ipc_pool_manager_get_status() -> None:
    mgr = IPCConnectionPoolManager()
    status = mgr.get_status()

    assert status["type"] == "IPCConnectionPoolManager"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status


def test_ipc_pool_manager_health_check() -> None:
    mgr = IPCConnectionPoolManager()
    result = mgr.health_check()

    assert result.is_healthy is True
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["pool_registry_accessible"] is True


def test_ipc_pool_manager_lifecycle_state() -> None:
    mgr = IPCConnectionPoolManager()
    assert mgr.lifecycle_state == LifecycleState.RUNNING
