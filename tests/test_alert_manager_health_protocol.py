"""Health protocol tests for AlertManager (batch E)."""

from core.optimization.alert_manager import AlertManager
from core.manager_health_protocol import HealthStatus, LifecycleState


def test_alert_manager_get_status() -> None:
    mgr = AlertManager()
    status = mgr.get_status()

    assert status["type"] == "AlertManager"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status


def test_alert_manager_health_check() -> None:
    mgr = AlertManager()
    result = mgr.health_check()

    assert result.is_healthy is True
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["rule_registry_accessible"] is True


def test_alert_manager_lifecycle_state() -> None:
    mgr = AlertManager()
    assert mgr.lifecycle_state == LifecycleState.RUNNING
