"""Health protocol tests for DatabaseConnectionManager (batch C)."""

from core.connection_pooling import DatabaseConnectionManager
from core.manager_health_protocol import HealthStatus, LifecycleState


def test_db_connection_manager_get_status() -> None:
    mgr = DatabaseConnectionManager()
    status = mgr.get_status()

    assert status["type"] == "DatabaseConnectionManager"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status


def test_db_connection_manager_health_check() -> None:
    mgr = DatabaseConnectionManager()
    result = mgr.health_check()

    assert result.is_healthy is True
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["pool_registry_accessible"] is True


def test_db_connection_manager_lifecycle_state() -> None:
    mgr = DatabaseConnectionManager()
    assert mgr.lifecycle_state == LifecycleState.RUNNING
