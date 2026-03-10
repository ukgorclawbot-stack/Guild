"""Test suite for standardized manager health protocol."""

import pytest
from datetime import datetime, timedelta

from core.manager_health_protocol import (
    LifecycleState,
    HealthStatus,
    ValidationResult,
    HealthCheckResult,
    ValidationReport,
    LifecycleEvent,
    StatusPayloadBuilder,
    LifecycleStateMixin,
    ManagerHealthContract,
    check_dependency_availability,
    check_resource_limits,
    CompositeStatusReport,
)


def test_lifecycle_state_enum():
    """LifecycleState enum has all states."""
    assert LifecycleState.UNINITIALIZED.value == "uninitialized"
    assert LifecycleState.RUNNING.value == "running"
    assert LifecycleState.STOPPED.value == "stopped"
    assert LifecycleState.ERROR.value == "error"


def test_health_status_enum():
    """HealthStatus enum has all statuses."""
    assert HealthStatus.HEALTHY.value == "healthy"
    assert HealthStatus.DEGRADED.value == "degraded"
    assert HealthStatus.UNHEALTHY.value == "unhealthy"


def test_validation_result_enum():
    """ValidationResult enum has all results."""
    assert ValidationResult.VALID.value == "valid"
    assert ValidationResult.INVALID.value == "invalid"
    assert ValidationResult.WARNING.value == "warning"


def test_health_check_result():
    """HealthCheckResult can be created and checks added."""
    result = HealthCheckResult(
        status=HealthStatus.HEALTHY,
        is_healthy=True,
        message="All systems operational",
    )
    assert result.status == HealthStatus.HEALTHY
    assert result.is_healthy is True

    # Add sub-checks
    result.add_check("database", True).add_check("cache", True)
    assert result.checks["database"] is True
    assert result.checks["cache"] is True


def test_validation_report():
    """ValidationReport tracks validation state."""
    report = ValidationReport(
        result=ValidationResult.VALID,
        valid=True,
    )
    assert report.valid is True

    # Add errors
    report.add_error("Missing config field").add_warning("Deprecated option")
    assert len(report.errors) == 1
    assert len(report.warnings) == 1


def test_lifecycle_event():
    """LifecycleEvent captures state transitions."""
    event = LifecycleEvent(
        event_type="start",
        previous_state=LifecycleState.UNINITIALIZED,
        new_state=LifecycleState.RUNNING,
        details={"reason": "user_request"},
    )
    assert event.event_type == "start"
    assert event.previous_state == LifecycleState.UNINITIALIZED
    assert event.new_state == LifecycleState.RUNNING


def test_status_payload_builder_fluent():
    """StatusPayloadBuilder supports fluent API."""
    builder = StatusPayloadBuilder("TestService")
    payload = (
        builder.with_lifecycle_state(LifecycleState.RUNNING)
        .with_health_status(HealthStatus.HEALTHY)
        .with_metric("cpu_usage", 45.5)
        .with_metric("memory_mb", 256)
        .with_config("debug_mode", True)
        .with_dependency("database", "connected", "PostgreSQL ready")
        .build()
    )

    assert payload["service_name"] == "TestService"
    assert payload["lifecycle_state"] == "running"
    assert payload["health_status"] == "healthy"
    assert payload["metrics"]["cpu_usage"] == 45.5
    assert payload["configuration"]["debug_mode"] is True
    assert "database" in payload["dependencies"]


def test_status_payload_builder_multiple_metrics():
    """StatusPayloadBuilder can add multiple metrics at once."""
    builder = StatusPayloadBuilder("ServiceX")
    metrics = {"requests": 1000, "errors": 5, "latency_ms": 125.5}
    payload = builder.with_metrics(metrics).build()

    for key, value in metrics.items():
        assert payload["metrics"][key] == value


def test_status_payload_builder_with_events():
    """StatusPayloadBuilder can add lifecycle events."""
    builder = StatusPayloadBuilder("ServiceY")
    event = LifecycleEvent(
        event_type="start",
        previous_state=LifecycleState.UNINITIALIZED,
        new_state=LifecycleState.RUNNING,
    )
    payload = builder.with_event(event).build()

    assert len(payload["recent_events"]) == 1
    assert payload["recent_events"][0]["event_type"] == "start"


def test_lifecycle_state_mixin_transitions():
    """LifecycleStateMixin manages state transitions."""

    class TestService(LifecycleStateMixin):
        pass

    service = TestService()

    # Initial state
    assert service.get_lifecycle_state() == LifecycleState.UNINITIALIZED
    assert service.is_stopped() is False
    assert service.is_running() is False

    # Transition to RUNNING
    service._transition_state(LifecycleState.RUNNING, {"reason": "started"})
    assert service.get_lifecycle_state() == LifecycleState.RUNNING
    assert service.is_running() is True

    # Transition to PAUSED
    service._transition_state(LifecycleState.PAUSED)
    assert service.is_paused() is True

    # Transition to STOPPED
    service._transition_state(LifecycleState.STOPPED)
    assert service.is_stopped() is True


def test_lifecycle_state_mixin_events():
    """LifecycleStateMixin tracks events."""
    service = LifecycleStateMixin()

    service._transition_state(LifecycleState.STARTING)
    service._transition_state(LifecycleState.RUNNING, {"startup_time_ms": 500})
    service._transition_state(LifecycleState.STOPPING)

    events = service.get_lifecycle_events()
    assert len(events) == 3
    assert events[0].new_state == LifecycleState.STARTING
    assert events[1].details["startup_time_ms"] == 500


def test_lifecycle_state_mixin_event_limit():
    """LifecycleStateMixin can limit returned events."""
    service = LifecycleStateMixin()

    for state in [
        LifecycleState.STARTING,
        LifecycleState.RUNNING,
        LifecycleState.PAUSED,
        LifecycleState.RUNNING,
        LifecycleState.STOPPING,
    ]:
        service._transition_state(state)

    all_events = service.get_lifecycle_events()
    limited_events = service.get_lifecycle_events(limit=2)

    assert len(all_events) == 5
    assert len(limited_events) == 2
    assert limited_events[-1].new_state == LifecycleState.STOPPING


def test_lifecycle_state_mixin_callbacks():
    """LifecycleStateMixin calls registered callbacks on state change."""
    service = LifecycleStateMixin()
    events_captured = []

    def capture_event(event: LifecycleEvent):
        events_captured.append(event)

    service.on_state_change(capture_event)
    service._transition_state(LifecycleState.RUNNING)
    service._transition_state(LifecycleState.STOPPED)

    assert len(events_captured) == 2
    assert events_captured[0].new_state == LifecycleState.RUNNING


def test_check_dependency_availability_success():
    """check_dependency_availability returns success."""
    available, msg = check_dependency_availability("database", lambda: True)
    assert available is True
    assert "available" in msg


def test_check_dependency_availability_failure():
    """check_dependency_availability returns failure."""
    available, msg = check_dependency_availability("cache", lambda: False)
    assert available is False
    assert "unavailable" in msg


def test_check_dependency_availability_exception():
    """check_dependency_availability handles exceptions."""

    def failing_check():
        raise ConnectionError("Cannot reach service")

    available, msg = check_dependency_availability("service", failing_check)
    assert available is False
    assert "failed" in msg


def test_check_resource_limits_within():
    """check_resource_limits for resource within limit."""
    status, is_healthy = check_resource_limits("memory", current=100, limit=1000)
    assert is_healthy is True
    assert "within limits" in status


def test_check_resource_limits_warning():
    """check_resource_limits warns when approaching limit."""
    status, is_healthy = check_resource_limits(
        "cpu", current=85, limit=100, warning_threshold=0.8
    )
    assert is_healthy is True
    assert "near limit" in status


def test_check_resource_limits_exceeded():
    """check_resource_limits fails when exceeded."""
    status, is_healthy = check_resource_limits("disk", current=1100, limit=1000)
    assert is_healthy is False
    assert "exceeded limit" in status


def test_manager_health_contract_abstract():
    """ManagerHealthContract is abstract."""
    with pytest.raises(TypeError):
        ManagerHealthContract()


def test_composite_status_report():
    """CompositeStatusReport aggregates component statuses."""
    report = CompositeStatusReport()

    status1 = {
        "health_status": "healthy",
        "lifecycle_state": "running",
    }
    status2 = {
        "health_status": "degraded",
        "lifecycle_state": "running",
    }

    report.add_component_status("service1", status1).add_component_status("service2", status2)

    assert len(report.components) == 2
    assert "service1" in report.components


def test_composite_status_report_health_aggregation():
    """CompositeStatusReport computes aggregated health."""
    report = CompositeStatusReport()

    report.add_component_status("service1", {"health_status": "healthy"})
    report.add_component_status("service2", {"health_status": "degraded"})

    health = report.compute_aggregate_health()
    assert health == HealthStatus.DEGRADED


def test_composite_status_report_health_unhealthy_dominance():
    """CompositeStatusReport unhealthy dominates."""
    report = CompositeStatusReport()

    report.add_component_status("service1", {"health_status": "healthy"})
    report.add_component_status("service2", {"health_status": "unhealthy"})

    health = report.compute_aggregate_health()
    assert health == HealthStatus.UNHEALTHY


def test_composite_status_report_to_dict():
    """CompositeStatusReport can convert to dictionary."""
    report = CompositeStatusReport()
    report.add_component_status("service1", {"health_status": "healthy"})
    report.compute_aggregate_health()

    report_dict = report.to_dict()
    assert report_dict["aggregated_health"] == "healthy"
    assert "service1" in report_dict["components"]
