"""Health protocol tests for PluginRuntimeManager (Wave 2, cycle 19)."""

from core.plugin_runtime import PluginRuntimeManager
from core.manager_health_protocol import HealthStatus, LifecycleState


def test_plugin_runtime_manager_get_status() -> None:
    mgr = PluginRuntimeManager(hub=None)
    status = mgr.get_status()

    assert status["type"] == "PluginRuntimeManager"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status


def test_plugin_runtime_manager_health_check() -> None:
    mgr = PluginRuntimeManager(hub=None)
    result = mgr.health_check()

    assert result.is_healthy is True
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["lock_available"] is True
    assert "PluginRuntimeManager" in result.message


def test_plugin_runtime_manager_lifecycle_state() -> None:
    mgr = PluginRuntimeManager(hub=None)
    assert mgr.lifecycle_state == LifecycleState.RUNNING
