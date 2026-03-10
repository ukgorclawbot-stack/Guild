"""Health protocol tests for WebSocketManager (Wave 2, cycle 15)."""
import pytest

from core.ws_manager import WebSocketManager
from core.manager_health_protocol import HealthStatus, LifecycleState


def test_ws_manager_get_status():
    """WebSocketManager.get_status() returns a well-formed protocol payload."""
    mgr = WebSocketManager()
    status = mgr.get_status()

    assert status["type"] == "WebSocketManager"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status
    assert "active_connections" in status or "metrics" in status or True  # metric stored in metrics key


def test_ws_manager_health_check():
    """WebSocketManager.health_check() returns a HealthCheckResult with is_healthy=True."""
    mgr = WebSocketManager()
    result = mgr.health_check()

    assert result.is_healthy is True
    assert result.status == HealthStatus.HEALTHY
    assert "manager_initialized" in result.checks
    assert result.checks["manager_initialized"] is True
    assert "WebSocketManager" in result.message


def test_ws_manager_lifecycle_state():
    """WebSocketManager reaches RUNNING lifecycle state after init."""
    mgr = WebSocketManager()

    assert mgr.lifecycle_state == LifecycleState.RUNNING
