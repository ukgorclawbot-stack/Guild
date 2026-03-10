from types import SimpleNamespace

from core.approval_manager import ApprovalManager
from core.manager_health_protocol import LifecycleState, HealthStatus


def test_approval_manager_status_has_protocol_and_legacy_fields(tmp_path):
    hub = SimpleNamespace(agent_gateway=None, events=None, ws=None)
    manager = ApprovalManager(hub=hub, store_path=str(tmp_path / "approvals.json"))

    status = manager.get_status()

    assert status["service_name"] == "ApprovalManager"
    assert status["lifecycle_state"] == LifecycleState.RUNNING.value
    assert status["health_status"] in [e.value for e in HealthStatus]

    assert status["type"] == "ApprovalManager"
    assert status["version"] == "2.0"
    assert "store_path" in status
    assert "total_approvals" in status
    assert "pending_approvals" in status


def test_approval_manager_health_check_structure(tmp_path):
    hub = SimpleNamespace(agent_gateway=None, events=None, ws=None)
    manager = ApprovalManager(hub=hub, store_path=str(tmp_path / "approvals.json"))

    health = manager.health_check()

    assert health.status in [HealthStatus.HEALTHY, HealthStatus.DEGRADED, HealthStatus.UNHEALTHY]
    assert "store_parent_exists" in health.checks
    assert "pending_backlog_acceptable" in health.checks
    assert "approvals_loaded" in health.checks


def test_approval_manager_lifecycle_state_progression(tmp_path):
    hub = SimpleNamespace(agent_gateway=None, events=None, ws=None)
    manager = ApprovalManager(hub=hub, store_path=str(tmp_path / "approvals.json"))

    assert manager.get_lifecycle_state() == LifecycleState.RUNNING
    status = manager.get_status()
    assert status["lifecycle_state"] == LifecycleState.RUNNING.value
