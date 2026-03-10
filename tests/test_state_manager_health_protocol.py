"""Health protocol tests for StateManager (Wave 2, cycle 18)."""

from core.state_management import StateManager
from core.manager_health_protocol import HealthStatus, LifecycleState


def test_state_manager_get_status():
    mgr = StateManager()
    status = mgr.get_status()

    assert status["type"] == "StateManager"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status


def test_state_manager_health_check():
    mgr = StateManager()
    result = mgr.health_check()

    assert result.is_healthy is True
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["state_dict_accessible"] is True
    assert "StateManager" in result.message


def test_state_manager_lifecycle_state():
    mgr = StateManager()
    assert mgr.lifecycle_state == LifecycleState.RUNNING
