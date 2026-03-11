"""Cycle 46 - SandboxManager health protocol tests."""

from core.phase2.sandbox import SandboxManager
from core.manager_health_protocol import HealthStatus, LifecycleState


def test_sandbox_manager_lifecycle_state():
    mgr = SandboxManager()
    assert mgr.lifecycle_state == LifecycleState.RUNNING


def test_sandbox_manager_get_status():
    mgr = SandboxManager()
    status = mgr.get_status()
    assert status["type"] == "SandboxManager"
    assert status["version"] == "1.0.0"
    assert status["component_name"] == "sandbox"
    assert "record_count" in status["metrics"]
    assert "telemetry_events" in status["metrics"]


def test_sandbox_manager_health_check():
    mgr = SandboxManager()
    result = mgr.health_check()
    assert result.is_healthy
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["store_ready"]
    assert result.checks["lifecycle_running"]
