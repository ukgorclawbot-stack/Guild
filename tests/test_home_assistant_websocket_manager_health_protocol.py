"""Health protocol tests for HomeAssistantWebSocketManager (batch C)."""

from core.home_assistant_websocket import HomeAssistantWebSocketManager
from core.manager_health_protocol import HealthStatus, LifecycleState


def test_home_assistant_ws_manager_get_status() -> None:
    mgr = HomeAssistantWebSocketManager()
    status = mgr.get_status()

    assert status["type"] == "HomeAssistantWebSocketManager"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status


def test_home_assistant_ws_manager_health_check() -> None:
    mgr = HomeAssistantWebSocketManager()
    result = mgr.health_check()

    assert result.is_healthy is True
    assert result.status in {HealthStatus.HEALTHY, HealthStatus.DEGRADED}
    assert result.checks["ws_url_configured"] is True


def test_home_assistant_ws_manager_lifecycle_state() -> None:
    mgr = HomeAssistantWebSocketManager()
    assert mgr.lifecycle_state == LifecycleState.RUNNING
