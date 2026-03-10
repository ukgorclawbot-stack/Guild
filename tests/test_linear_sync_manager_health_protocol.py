"""Health protocol tests for LinearSyncManager (batch D)."""

from core.linear_api_client import LinearSyncManager, ConflictResolution
from core.manager_health_protocol import HealthStatus, LifecycleState


class _DummyLinearClient:
    pass


class _DummyGuild:
    def __init__(self) -> None:
        self.tasks = {}


def test_linear_sync_manager_get_status() -> None:
    mgr = LinearSyncManager(_DummyLinearClient(), _DummyGuild())
    status = mgr.get_status()

    assert status["type"] == "LinearSyncManager"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status


def test_linear_sync_manager_health_check() -> None:
    mgr = LinearSyncManager(
        _DummyLinearClient(),
        _DummyGuild(),
        conflict_strategy=ConflictResolution.NEWEST_WINS,
    )
    result = mgr.health_check()

    assert result.is_healthy is True
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["linear_client_configured"] is True


def test_linear_sync_manager_lifecycle_state() -> None:
    mgr = LinearSyncManager(_DummyLinearClient(), _DummyGuild())
    assert mgr.lifecycle_state == LifecycleState.RUNNING
