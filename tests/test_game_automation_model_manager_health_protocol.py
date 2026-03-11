"""Cycle 47 - ModelManager (game_automation) health protocol tests."""

from core.game_automation.model_manager import ModelManager
from core.manager_health_protocol import HealthStatus, LifecycleState


def test_model_manager_lifecycle_state():
    mgr = ModelManager()
    assert mgr.lifecycle_state == LifecycleState.RUNNING


def test_model_manager_get_status():
    mgr = ModelManager()
    status = mgr.get_status()
    assert status["type"] == "ModelManager"
    assert status["version"] == "1.0.0"
    assert "deployments" in status["metrics"]
    assert "registered_versions" in status["metrics"]


def test_model_manager_health_check():
    mgr = ModelManager()
    result = mgr.health_check()
    assert result.is_healthy
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["registry_ready"]
    assert result.checks["version_registry_ready"]
