"""Cycle 45 - Phase 2 DeploymentManager health protocol tests."""

from core.phase2.deployment import DeploymentManager
from core.manager_health_protocol import HealthStatus, LifecycleState


def test_phase2_deployment_manager_lifecycle_state():
    mgr = DeploymentManager()
    assert mgr.lifecycle_state == LifecycleState.RUNNING


def test_phase2_deployment_manager_get_status():
    mgr = DeploymentManager()
    status = mgr.get_status()
    assert status["type"] == "DeploymentManager"
    assert status["version"] == "1.0.0"
    assert status["component_name"] == "deployment"
    assert "record_count" in status["metrics"]
    assert "telemetry_events" in status["metrics"]


def test_phase2_deployment_manager_health_check():
    mgr = DeploymentManager()
    result = mgr.health_check()
    assert result.is_healthy
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["store_ready"]
    assert result.checks["lifecycle_running"]
