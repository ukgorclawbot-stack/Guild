"""Health protocol tests for ErrorRecoveryManager (batch B)."""

from core.error_recovery import ErrorRecoveryManager
from core.manager_health_protocol import HealthStatus, LifecycleState


def test_error_recovery_manager_get_status() -> None:
    mgr = ErrorRecoveryManager()
    status = mgr.get_status()

    assert status["type"] == "ErrorRecoveryManager"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status


def test_error_recovery_manager_health_check() -> None:
    mgr = ErrorRecoveryManager()
    result = mgr.health_check()

    assert result.is_healthy is True
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["error_store_accessible"] is True


def test_error_recovery_manager_lifecycle_state() -> None:
    mgr = ErrorRecoveryManager()
    assert mgr.lifecycle_state == LifecycleState.RUNNING
