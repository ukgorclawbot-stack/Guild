"""Tests for Deployment Management."""

import pytest
from datetime import datetime
from core.deployment import (
    DeploymentManager,
    DeploymentConfig,
    DeploymentStatus,
    HealthCheckStatus,
    HealthCheckResult,
)


def test_create_deployment():
    """Test creating deployment."""
    dm = DeploymentManager("myapp")
    config = DeploymentConfig(app_name="myapp", version="1.0.0", environment="prod")
    version_id = dm.create_deployment(config)
    assert version_id is not None
    assert dm.get_deployment(version_id) is not None


def test_start_deployment():
    """Test starting deployment."""
    dm = DeploymentManager("myapp")
    config = DeploymentConfig(app_name="myapp", version="1.0.0", environment="prod")
    version_id = dm.create_deployment(config)
    assert dm.start_deployment(version_id)
    assert dm.get_deployment(version_id).status == DeploymentStatus.IN_PROGRESS


def test_complete_deployment():
    """Test completing deployment."""
    dm = DeploymentManager("myapp")
    config = DeploymentConfig(app_name="myapp", version="1.0.0", environment="prod")
    version_id = dm.create_deployment(config)
    dm.start_deployment(version_id)
    assert dm.complete_deployment(version_id)
    assert dm.get_deployment(version_id).status == DeploymentStatus.SUCCESS
    assert dm.get_active_deployment().version_id == version_id


def test_fail_deployment():
    """Test failing deployment."""
    dm = DeploymentManager("myapp")
    config = DeploymentConfig(app_name="myapp", version="1.0.0", environment="prod")
    version_id = dm.create_deployment(config)
    assert dm.fail_deployment(version_id, "Connection timeout")
    deployment = dm.get_deployment(version_id)
    assert deployment.status == DeploymentStatus.FAILED
    assert "timeout" in deployment.error_message


def test_health_check_recording():
    """Test recording health checks."""
    dm = DeploymentManager("myapp")
    config = DeploymentConfig(app_name="myapp", version="1.0.0", environment="prod")
    version_id = dm.create_deployment(config)

    result = HealthCheckResult(
        status=HealthCheckStatus.HEALTHY,
        timestamp=datetime.now(),
        response_time=0.05,
        endpoint="/health",
    )
    assert dm.record_health_check(version_id, result)
    deployment = dm.get_deployment(version_id)
    assert len(deployment.health_checks) == 1


def test_get_latest_health_status():
    """Test getting latest health status."""
    dm = DeploymentManager("myapp")
    config = DeploymentConfig(app_name="myapp", version="1.0.0", environment="prod")
    version_id = dm.create_deployment(config)

    result = HealthCheckResult(
        status=HealthCheckStatus.DEGRADED,
        timestamp=datetime.now(),
        response_time=0.5,
    )
    dm.record_health_check(version_id, result)
    assert dm.get_latest_health_status(version_id) == HealthCheckStatus.DEGRADED


def test_is_healthy():
    """Test health check."""
    dm = DeploymentManager("myapp")
    config = DeploymentConfig(app_name="myapp", version="1.0.0", environment="prod")
    version_id = dm.create_deployment(config)

    result = HealthCheckResult(
        status=HealthCheckStatus.HEALTHY,
        timestamp=datetime.now(),
        response_time=0.05,
    )
    dm.record_health_check(version_id, result)
    assert dm.is_healthy(version_id)


def test_rollback_deployment():
    """Test rollback to previous deployment."""
    dm = DeploymentManager("myapp")
    config1 = DeploymentConfig(app_name="myapp", version="1.0.0", environment="prod")
    config2 = DeploymentConfig(app_name="myapp", version="2.0.0", environment="prod")

    v1 = dm.create_deployment(config1)
    dm.complete_deployment(v1)

    v2 = dm.create_deployment(config2)
    dm.complete_deployment(v2)

    assert dm.rollback_deployment(steps_back=1)
    active = dm.get_active_deployment()
    assert active.version_id == v1


def test_deployment_history():
    """Test deployment history."""
    dm = DeploymentManager("myapp")
    config1 = DeploymentConfig(app_name="myapp", version="1.0.0", environment="prod")
    config2 = DeploymentConfig(app_name="myapp", version="2.0.0", environment="prod")

    v1 = dm.create_deployment(config1)
    dm.complete_deployment(v1)

    v2 = dm.create_deployment(config2)
    dm.complete_deployment(v2)

    history = dm.get_deployment_history()
    assert len(history) == 2
    assert history[0].version == "2.0.0"


def test_deployment_metrics():
    """Test deployment metrics calculation."""
    dm = DeploymentManager("myapp")
    config = DeploymentConfig(app_name="myapp", version="1.0.0", environment="prod")
    version_id = dm.create_deployment(config)

    for i in range(10):
        status = HealthCheckStatus.HEALTHY if i % 2 == 0 else HealthCheckStatus.DEGRADED
        result = HealthCheckResult(
            status=status,
            timestamp=datetime.now(),
            response_time=0.05 + (i * 0.01),
        )
        dm.record_health_check(version_id, result)

    metrics = dm.get_deployment_metrics(version_id)
    assert metrics["total_health_checks"] == 10
    assert metrics["healthy_checks"] == 5
    assert metrics["uptime_percentage"] == 50.0


def test_max_versions_cleanup():
    """Test cleanup of old versions."""
    dm = DeploymentManager("myapp", max_versions=3)
    for i in range(5):
        config = DeploymentConfig(
            app_name="myapp", version=f"{i}.0.0", environment="prod"
        )
        v = dm.create_deployment(config)
        dm.complete_deployment(v)

    assert len(dm._deployment_history) <= 3


def test_rollback_marks_source_rolled_back():
    """Test that rollback marks source deployment as rolled back."""
    dm = DeploymentManager("myapp")
    config1 = DeploymentConfig(app_name="myapp", version="1.0.0", environment="prod")
    config2 = DeploymentConfig(app_name="myapp", version="2.0.0", environment="prod")

    v1 = dm.create_deployment(config1)
    dm.complete_deployment(v1)

    v2 = dm.create_deployment(config2)
    dm.complete_deployment(v2)

    dm.rollback_deployment(steps_back=1)

    source = dm.get_deployment(v2)
    assert source.status == DeploymentStatus.ROLLED_BACK
    assert source.rolled_back_from is None

    target = dm.get_deployment(v1)
    assert target.rolled_back_from == v2
