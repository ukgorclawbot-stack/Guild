"""Health protocol tests for IntelligenceCoordinator (batch B)."""

from core.intelligence_coordinator import IntelligenceCoordinator
from core.manager_health_protocol import HealthStatus, LifecycleState


class _DummyHub:
    class _Config:
        pass

    def __init__(self):
        self.config = self._Config()


def test_intelligence_coordinator_get_status() -> None:
    mgr = IntelligenceCoordinator(hub=_DummyHub())
    status = mgr.get_status()

    assert status["type"] == "IntelligenceCoordinator"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status


def test_intelligence_coordinator_health_check() -> None:
    mgr = IntelligenceCoordinator(hub=_DummyHub())
    result = mgr.health_check()

    assert result.is_healthy is True
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["hub_present"] is True


def test_intelligence_coordinator_lifecycle_state() -> None:
    mgr = IntelligenceCoordinator(hub=_DummyHub())
    assert mgr.lifecycle_state == LifecycleState.RUNNING
