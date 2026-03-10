"""Health protocol tests for GitPluginManager and UnifiedPluginManager."""

import pytest

from core.unified_plugin_system import GitPluginManager, UnifiedPluginManager
from core.manager_health_protocol import HealthStatus, LifecycleState


# ---------------------------------------------------------------------------
# GitPluginManager
# ---------------------------------------------------------------------------


def test_git_plugin_manager_get_status():
    manager = GitPluginManager(plugin_name="test_plugin", repository_url="https://github.com/example/repo")
    status = manager.get_status()
    assert status["type"] == "GitPluginManager"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status
    assert status["metrics"]["plugin_name"] == "test_plugin"
    assert status["metrics"]["repository_configured"] is True
    assert status["metrics"]["local_path_set"] is False


def test_git_plugin_manager_health_check():
    manager = GitPluginManager(plugin_name="my_plugin", repository_url="https://github.com/example/repo")
    result = manager.health_check()
    assert result.is_healthy is True
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["repository_url_configured"] is True
    assert result.checks["plugin_name_valid"] is True


def test_git_plugin_manager_lifecycle_state():
    manager = GitPluginManager(plugin_name="test", repository_url="https://github.com/example/repo")
    assert manager.lifecycle_state == LifecycleState.RUNNING


# ---------------------------------------------------------------------------
# UnifiedPluginManager
# ---------------------------------------------------------------------------


def test_unified_plugin_manager_get_status():
    manager = UnifiedPluginManager()
    status = manager.get_status()
    assert status["type"] == "UnifiedPluginManager"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status
    assert status["metrics"]["total_plugins"] == 0
    assert status["metrics"]["running_plugins"] == 0


def test_unified_plugin_manager_health_check():
    manager = UnifiedPluginManager()
    result = manager.health_check()
    assert result.is_healthy is True
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["plugin_registry_accessible"] is True
    assert result.checks["plugin_directory_configured"] is True


def test_unified_plugin_manager_lifecycle_state():
    manager = UnifiedPluginManager()
    assert manager.lifecycle_state == LifecycleState.RUNNING
