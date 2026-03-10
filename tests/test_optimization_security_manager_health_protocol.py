"""Health protocol tests for OptimizationSecurityManager (batch G)."""

from core.optimization.security_manager import OptimizationSecurityManager
from core.manager_health_protocol import HealthStatus, LifecycleState


def test_optimization_security_manager_get_status() -> None:
    mgr = OptimizationSecurityManager()
    status = mgr.get_status()

    assert status["type"] == "OptimizationSecurityManager"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status


def test_optimization_security_manager_health_check() -> None:
    mgr = OptimizationSecurityManager()
    result = mgr.health_check()

    assert result.is_healthy is True
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["manager_initialized"] is True


def test_optimization_security_manager_lifecycle_state() -> None:
    mgr = OptimizationSecurityManager()
    assert mgr.lifecycle_state == LifecycleState.RUNNING
