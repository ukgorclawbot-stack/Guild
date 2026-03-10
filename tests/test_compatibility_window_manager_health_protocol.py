"""Health protocol tests for CompatibilityWindowManager (batch E)."""

from core.optimization.compatibility_manager import CompatibilityWindowManager
from core.manager_health_protocol import HealthStatus, LifecycleState


def test_compatibility_window_manager_get_status() -> None:
    mgr = CompatibilityWindowManager(path="artifacts/optimization/test_compatibility.json")
    status = mgr.get_status()

    assert status["type"] == "CompatibilityWindowManager"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status


def test_compatibility_window_manager_health_check() -> None:
    mgr = CompatibilityWindowManager(path="artifacts/optimization/test_compatibility.json")
    result = mgr.health_check()

    assert result.is_healthy is True
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["state_registry_accessible"] is True


def test_compatibility_window_manager_lifecycle_state() -> None:
    mgr = CompatibilityWindowManager(path="artifacts/optimization/test_compatibility.json")
    assert mgr.lifecycle_state == LifecycleState.RUNNING
