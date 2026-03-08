"""Wiring tests for omnidirectional metrics emission across lanes B/C/D."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from kernel.reliability.metrics import MetricsCollector
from uaf.flywheel_orchestrator import FlywheelOrchestrator
from uaf.pattern_detector import PatternDetector
from uaf.policy_orchestrator import PolicyOrchestrator, RoutingProfile, TaskComplexity, TaskMetadata
from uaf.work_packet_event_emitter import WorkPacketEventEmitter


class _FakeMetrics:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []

    def record_work_packet_event(self, *, event_type: str, source_system: str) -> None:
        self.calls.append(("event", {"event_type": event_type, "source_system": source_system}))

    def record_incident_pattern(self, *, pattern_type: str, severity_score: float) -> None:
        self.calls.append(("pattern", {"pattern_type": pattern_type, "severity_score": severity_score}))

    def record_flywheel_cycle(self, *, effectiveness_score: float, recommendation_type: str) -> None:
        self.calls.append(("flywheel", {"effectiveness_score": effectiveness_score, "recommendation_type": recommendation_type}))

    def record_routing_confidence(self, *, confidence_score: float, routing_profile: str) -> None:
        self.calls.append(("routing", {"confidence_score": confidence_score, "routing_profile": routing_profile}))


def test_metrics_collector_exposes_omnidirectional_methods() -> None:
    collector = MetricsCollector()
    assert hasattr(collector, "record_work_packet_event")
    assert hasattr(collector, "record_incident_pattern")
    assert hasattr(collector, "record_flywheel_cycle")
    assert hasattr(collector, "record_routing_confidence")


def test_work_packet_emitter_records_metrics() -> None:
    emitter = WorkPacketEventEmitter()
    fake = _FakeMetrics()
    emitter._metrics_collector = fake  # type: ignore[assignment]

    emitter.emit(
        event_type="WORK_PACKET_CREATED",
        work_packet_id="wpk-metrics-1",
        source="local_agent_host",
        metadata={"title": "metrics test"},
    )

    assert any(kind == "event" for kind, _ in fake.calls)


def test_pattern_detector_records_metrics() -> None:
    detector = PatternDetector()
    fake = _FakeMetrics()
    detector._metrics_collector = fake  # type: ignore[assignment]

    now = datetime.now(timezone.utc)
    events = []
    for i in range(10):
        events.append(
            {
                "event_id": f"evt-ok-{i}",
                "work_packet_id": "wpk-metrics-pattern",
                "event_type": "gate_passed",
                "timestamp_utc": (now + timedelta(seconds=i)).isoformat().replace("+00:00", "Z"),
                "execution_time_ms": 100.0,
            }
        )
    for i in range(10, 60):
        events.append(
            {
                "event_id": f"evt-fail-{i}",
                "work_packet_id": "wpk-metrics-pattern",
                "event_type": "gate_failed",
                "timestamp_utc": (now + timedelta(seconds=i)).isoformat().replace("+00:00", "Z"),
                "execution_time_ms": 1200.0,
                "error_message": "timeout exceeded",
            }
        )

    patterns = detector.extract_patterns(events)

    assert len(patterns) > 0
    assert any(kind == "pattern" for kind, _ in fake.calls)


def test_flywheel_orchestrator_records_metrics() -> None:
    orchestrator = FlywheelOrchestrator()
    fake = _FakeMetrics()
    orchestrator._metrics_collector = fake  # type: ignore[assignment]

    cycle = orchestrator.apply_feedback_and_close_cycle(
        aggregation_id="agg-metrics-1",
        adjustments_to_apply=[
            {
                "adjustment_id": "adj-1",
                "target_policy_field": "min_confidence",
                "current_value": 0.75,
                "proposed_value": 0.70,
            }
        ],
        baseline_incident_rate=0.10,
        post_update_incident_rate=0.05,
    )

    assert cycle.cycle_effectiveness >= 0.0
    assert any(kind == "flywheel" for kind, _ in fake.calls)


def test_policy_orchestrator_records_routing_confidence_metrics() -> None:
    orchestrator = PolicyOrchestrator()
    fake = _FakeMetrics()
    orchestrator._metrics_collector = fake  # type: ignore[assignment]

    orchestrator.decide(
        TaskMetadata(
            complexity=TaskComplexity.MEDIUM,
            profile=RoutingProfile.ECONOMY_FIRST,
            budget_ceiling=1.0,
            repo_type="python",
            task_id="task-metrics-1",
        )
    )

    assert any(kind == "routing" for kind, _ in fake.calls)
