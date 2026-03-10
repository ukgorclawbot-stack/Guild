from core.remote_access_manager import RemoteAccessManager
from core.manager_health_protocol import LifecycleState, HealthStatus


def test_remote_access_manager_status_has_protocol_and_legacy_fields(tmp_path):
    manager = RemoteAccessManager(workspace_root=tmp_path)

    status = manager.get_status()

    assert status["service_name"] == "RemoteAccessManager"
    assert status["lifecycle_state"] == LifecycleState.RUNNING.value
    assert status["health_status"] in [e.value for e in HealthStatus]

    assert status["type"] == "RemoteAccessManager"
    assert status["version"] == "2.0"
    assert "workspace_root" in status
    assert "tools_scanned" in status
    assert "missing_capabilities" in status


def test_remote_access_manager_health_check_structure(tmp_path):
    manager = RemoteAccessManager(workspace_root=tmp_path)

    health = manager.health_check()

    assert health.status in [HealthStatus.HEALTHY, HealthStatus.DEGRADED, HealthStatus.UNHEALTHY]
    assert "tool_scan_completed" in health.checks
    assert "mesh_vpn_present" in health.checks
    assert "remote_desktop_present" in health.checks


def test_remote_access_manager_lifecycle_state_progression(tmp_path):
    manager = RemoteAccessManager(workspace_root=tmp_path)

    assert manager.get_lifecycle_state() == LifecycleState.RUNNING
    status = manager.get_status()
    assert status["lifecycle_state"] == LifecycleState.RUNNING.value
