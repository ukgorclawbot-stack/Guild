"""Health protocol tests for PluginManager (Wave 2, cycle 20)."""

from core.plugin_manager import PluginManager
from core.manager_health_protocol import HealthStatus, LifecycleState


class _DummyHub:
    pass


def test_plugin_manager_get_status() -> None:
    mgr = PluginManager(hub=_DummyHub())
    status = mgr.get_status()

    assert status["type"] == "PluginManager"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status


def test_plugin_manager_health_check() -> None:
    mgr = PluginManager(hub=_DummyHub())
    result = mgr.health_check()

    assert result.is_healthy is True
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["registry_accessible"] is True
    assert "PluginManager" in result.message


def test_plugin_manager_lifecycle_state() -> None:
    mgr = PluginManager(hub=_DummyHub())
    assert mgr.lifecycle_state == LifecycleState.RUNNING
