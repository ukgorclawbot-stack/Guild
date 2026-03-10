"""Health protocol tests for PipelineStageManager (Wave 2, cycle 17)."""

from core.pipeline_stages import PipelineStageManager
from core.manager_health_protocol import HealthStatus, LifecycleState


def test_pipeline_stage_manager_get_status():
    mgr = PipelineStageManager()
    status = mgr.get_status()

    assert status["type"] == "PipelineStageManager"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status


def test_pipeline_stage_manager_health_check():
    mgr = PipelineStageManager()
    result = mgr.health_check()

    assert result.is_healthy is True
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["stage_registry_accessible"] is True
    assert "PipelineStageManager" in result.message


def test_pipeline_stage_manager_lifecycle_state():
    mgr = PipelineStageManager()
    assert mgr.lifecycle_state == LifecycleState.RUNNING
