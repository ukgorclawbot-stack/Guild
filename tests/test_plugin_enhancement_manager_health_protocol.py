"""Health protocol tests for PluginEnhancementManager."""

import pytest

from core.enhanced_plugin_system import PluginEnhancementManager
from core.manager_health_protocol import HealthStatus, LifecycleState


def test_plugin_enhancement_manager_get_status():
    manager = PluginEnhancementManager()
    status = manager.get_status()
    assert status["type"] == "PluginEnhancementManager"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status
    assert status["metrics"]["enhanced_plugins"] == 0
    assert status["metrics"]["configs_registered"] == 0
    assert status["metrics"]["guild_integration_enabled"] is False


def test_plugin_enhancement_manager_health_check():
    manager = PluginEnhancementManager()
    result = manager.health_check()
    assert result.is_healthy is True
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["plugin_registry_accessible"] is True
    assert result.checks["config_registry_accessible"] is True


def test_plugin_enhancement_manager_lifecycle_state():
    manager = PluginEnhancementManager()
    assert manager.lifecycle_state == LifecycleState.RUNNING
