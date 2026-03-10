from core.artifact_manager import ArtifactManager
from core.manager_health_protocol import HealthStatus


def test_artifact_manager_status_includes_health_protocol(tmp_path):
    manager = ArtifactManager(base_dir=str(tmp_path / "artifacts"))

    status = manager.get_status()

    assert status["service_name"] == "ArtifactManager"
    assert status["lifecycle_state"] == "running"
    assert status["health_status"] == "healthy"
    assert "metrics" in status
    assert "configuration" in status


def test_artifact_manager_status_keeps_legacy_fields(tmp_path):
    manager = ArtifactManager(base_dir=str(tmp_path / "artifacts"))

    status = manager.get_status()

    assert status["type"] == "ArtifactManager"
    assert status["version"] == "1.0"
    assert str(tmp_path / "artifacts") in status["base_dir"]


def test_artifact_manager_health_check(tmp_path):
    manager = ArtifactManager(base_dir=str(tmp_path / "artifacts"))

    health = manager.health_check()

    assert health.status == HealthStatus.HEALTHY
    assert health.is_healthy is True
    assert health.checks["base_dir_exists"] is True
