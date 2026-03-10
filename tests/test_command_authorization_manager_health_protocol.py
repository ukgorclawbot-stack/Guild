"""Health protocol tests for CommandAuthorizationManager (batch D)."""

from core.ipc_authentication import CommandAuthorizationManager
from core.manager_health_protocol import HealthStatus, LifecycleState


def test_command_authorization_manager_get_status() -> None:
    mgr = CommandAuthorizationManager()
    status = mgr.get_status()

    assert status["type"] == "CommandAuthorizationManager"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status


def test_command_authorization_manager_health_check() -> None:
    mgr = CommandAuthorizationManager()
    result = mgr.health_check()

    assert result.is_healthy is True
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["permission_map_accessible"] is True


def test_command_authorization_manager_lifecycle_state() -> None:
    mgr = CommandAuthorizationManager()
    assert mgr.lifecycle_state == LifecycleState.RUNNING
