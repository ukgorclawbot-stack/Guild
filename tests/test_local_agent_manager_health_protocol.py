from pathlib import Path

from core.local_agent_manager import LocalAgentManager
from core.manager_health_protocol import LifecycleState, HealthStatus


def test_local_agent_manager_status_has_protocol_and_legacy_fields(tmp_path):
    manager = LocalAgentManager(workspace_root=tmp_path)

    status = manager.get_status()

    assert status["service_name"] == "LocalAgentManager"
    assert status["lifecycle_state"] == LifecycleState.RUNNING.value
    assert status["health_status"] in [e.value for e in HealthStatus]

    assert status["type"] == "LocalAgentManager"
    assert status["version"] == "2.0"
    assert "process_running" in status
    assert "available" in status
    assert "host" in status
    assert "port" in status


def test_local_agent_manager_health_check_structure(tmp_path):
    manager = LocalAgentManager(workspace_root=tmp_path)

    health = manager.health_check()

    assert health.status in [HealthStatus.HEALTHY, HealthStatus.DEGRADED, HealthStatus.UNHEALTHY]
    assert "available" in health.checks
    assert "process_running" in health.checks
    assert "reachable" in health.checks


def test_local_agent_manager_lifecycle_state_progression(tmp_path):
    manager = LocalAgentManager(workspace_root=tmp_path)

    assert manager.get_lifecycle_state() == LifecycleState.RUNNING
    status = manager.get_status()
    assert status["lifecycle_state"] == LifecycleState.RUNNING.value
