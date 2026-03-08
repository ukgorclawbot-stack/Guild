"""
Lane C Step-1 Unit Tests: work.packet.event.v2 dual-write event tracking

These tests validate event emission and dual-write capability for runtime convergence.
"""

import sys
from pathlib import Path

# Add UAF to path
sys.path.insert(0, str(Path(__file__).parent.parent / "uaf"))

from work_packet_event_emitter import (  # noqa: E402
    EventType,
    SourceSystem,
    WorkPacketEvent,
    WorkPacketEventEmitter,
    get_work_packet_event_emitter,
)


def test_work_packet_event_creation():
    """WorkPacketEvent should be created with correct schema version."""
    event = WorkPacketEvent(
        event_id="evt-test-001",
        work_packet_id="wpk-test-001",
        event_type=EventType.DECISION_MADE,
        timestamp_utc="2026-03-07T15:30:45Z",
        source_system=SourceSystem.POLICY_ORCHESTRATOR,
        task_id="lane-c-test-001",
        complexity="medium",
        routing_profile="economy-first",
    )

    assert event.schema_version == 2
    assert event.event_id == "evt-test-001"
    assert event.work_packet_id == "wpk-test-001"
    assert event.event_type == EventType.DECISION_MADE


def test_emit_decision_made_event():
    """Emitter should emit decision_made events with correct structure."""
    emitter = WorkPacketEventEmitter()

    event = emitter.emit_decision_made_event(
        task_id="lane-c-test-001",
        work_packet_id="wpk-lane-c-001",
        complexity="medium",
        routing_profile="economy-first",
        selected_model="gemini-2.0-flash",
        policy_decision_id="pdec-001",
        execution_time_ms=127.5,
        tenant_id="default",
        correlation_id="trace-001",
    )

    assert event.event_id.startswith("evt-")
    assert event.event_type == EventType.DECISION_MADE
    assert event.source_system == SourceSystem.POLICY_ORCHESTRATOR
    assert event.selected_model == "gemini-2.0-flash"
    assert event.policy_decision_id == "pdec-001"
    assert event.execution_time_ms == 127.5
    assert event.correlation_id == "trace-001"


def test_emit_gate_passed_event():
    """Emitter should emit gate_passed events."""
    emitter = WorkPacketEventEmitter()

    event = emitter.emit_gate_event(
        task_id="lane-c-test-002",
        work_packet_id="wpk-lane-c-002",
        complexity="hard",
        routing_profile="quality-first",
        gate_name="test:lint",
        gate_result="passed",
        execution_time_ms=45.3,
    )

    assert event.event_type == EventType.GATE_PASSED
    assert event.source_system == SourceSystem.QUALITY_GATE_ENGINE
    assert event.gate_name == "test:lint"
    assert event.gate_result == "passed"


def test_emit_gate_failed_event():
    """Emitter should emit gate_failed events with error details."""
    emitter = WorkPacketEventEmitter()

    event = emitter.emit_gate_event(
        task_id="lane-c-test-003",
        work_packet_id="wpk-lane-c-003",
        complexity="simple",
        routing_profile="deadline-first",
        gate_name="test:build",
        gate_result="failed",
        error_message="Build failed: compilation errors in src/",
        execution_time_ms=92.1,
    )

    assert event.event_type == EventType.GATE_FAILED
    assert event.error_message == "Build failed: compilation errors in src/"


def test_event_store_records_events():
    """Emitter should maintain in-memory event store."""
    emitter = WorkPacketEventEmitter()

    emitter.emit_decision_made_event(
        task_id="task-1",
        work_packet_id="wpk-1",
        complexity="medium",
        routing_profile="economy-first",
        selected_model="model-1",
        policy_decision_id="pdec-1",
    )

    emitter.emit_gate_event(
        task_id="task-1",
        work_packet_id="wpk-1",
        complexity="medium",
        routing_profile="economy-first",
        gate_name="test:unit",
        gate_result="passed",
    )

    events = emitter.get_events()
    assert len(events) == 2
    assert events[0].event_type == EventType.DECISION_MADE
    assert events[1].event_type == EventType.GATE_PASSED


def test_event_filtering_by_work_packet():
    """Emitter should filter events by work packet ID."""
    emitter = WorkPacketEventEmitter()

    for i in range(3):
        emitter.emit_decision_made_event(
            task_id=f"task-{i}",
            work_packet_id=f"wpk-{i}",
            complexity="medium",
            routing_profile="economy-first",
            selected_model="model-1",
            policy_decision_id="pdec-1",
        )

    filtered = emitter.get_events(work_packet_id="wpk-1")
    assert len(filtered) == 1
    assert filtered[0].work_packet_id == "wpk-1"


def test_event_to_dict():
    """WorkPacketEvent should serialize to dict with correct schema version."""
    event = WorkPacketEvent(
        schema_version=2,
        event_id="evt-test-001",
        work_packet_id="wpk-test-001",
        event_type=EventType.DECISION_MADE,
        timestamp_utc="2026-03-07T15:30:45Z",
        source_system=SourceSystem.POLICY_ORCHESTRATOR,
        task_id="lane-c-test-001",
        complexity="medium",
        routing_profile="economy-first",
        selected_model="gemini-2.0-flash",
        policy_decision_id="pdec-001",
        execution_time_ms=127.5,
    )

    payload = event.to_dict()
    assert payload["schema_version"] == 2
    assert payload["event_id"] == "evt-test-001"
    assert payload["event_type"] == "decision_made"
    assert payload["source_system"] == "policy_orchestrator"
    assert payload["selected_model"] == "gemini-2.0-flash"


def test_event_callback_registration():
    """Emitter should support callback registration for dual-write."""
    emitter = WorkPacketEventEmitter()
    recorded_events = []

    def capture_event(event: WorkPacketEvent):
        recorded_events.append(event)

    emitter.register_callback(capture_event)

    emitter.emit_decision_made_event(
        task_id="task-1",
        work_packet_id="wpk-1",
        complexity="medium",
        routing_profile="economy-first",
        selected_model="model-1",
        policy_decision_id="pdec-1",
    )

    assert len(recorded_events) == 1
    assert recorded_events[0].event_type == EventType.DECISION_MADE


def test_global_emitter_singleton():
    """get_work_packet_event_emitter() should return same instance."""
    emitter1 = get_work_packet_event_emitter()
    emitter2 = get_work_packet_event_emitter()

    assert emitter1 is emitter2
