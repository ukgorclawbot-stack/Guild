"""Tests for Phase 5 GO/NO-GO validator."""

from __future__ import annotations

from scripts.aas_phase5_go_no_go import evaluate_go_no_go


def _events_for_passing_case() -> list[dict]:
    events: list[dict] = []

    # 60 dispatched economy-first tasks over ~10 hours => 6 tasks/hour
    failure_gates = [
        "pytest -q",
        "pyright",
        "pylint --fail-under=8.0",
        "python Library/scripts/validate_discovery_contracts.py",
        "eslint --max-warnings=0",
    ]

    for i in range(60):
        hour = 10 + (i // 6)
        minute = i % 6
        task_id = f"T{i:03d}"
        ts = f"2026-03-07T{hour:02d}:{minute:02d}:00Z"
        events.append(
            {
                "event_type": "routing_decision",
                "ts_utc": ts,
                "task_id": task_id,
                "policy_profile": "economy-first",
                "result": "scheduler_dispatched",
            }
        )
        events.append(
            {
                "event_type": "budget_allocation",
                "ts_utc": ts,
                "task_id": task_id,
                "tenant_id": "default",
                "estimated_cost": 1.25,  # 60 * 1.25 = 75 => 75%
                "result": "reserved",
            }
        )
        # 55 successes, 5 failures => 91.67%
        passed = i < 55
        if passed:
            gate_name = "pytest -q" if i % 2 == 0 else "pyright"
        else:
            # Distribute failures so no single gate exceeds 30% of failures.
            gate_name = failure_gates[i - 55]
        events.append(
            {
                "event_type": "gate_result",
                "ts_utc": ts,
                "task_id": task_id,
                "gate_name": gate_name,
                "passed": passed,
                "duration_ms": 200,
                "failure_reason": None if passed else "failure",
            }
        )

    return events


def test_phase5_validator_go() -> None:
    result = evaluate_go_no_go(
        events=_events_for_passing_case(),
        baseline_claim_rate=3.0,  # target 4.5; observed ~6.0
        min_tasks=50,
    )
    assert result.go is True
    assert all(result.checks.values())
    assert result.reasons == []


def test_phase5_validator_pause_on_insufficient_tasks() -> None:
    events = _events_for_passing_case()[:30]  # tiny sample
    result = evaluate_go_no_go(
        events=events,
        baseline_claim_rate=1.0,
        min_tasks=50,
    )
    assert result.go is False
    assert result.checks["min_tasks"] is False
    assert any("Insufficient task volume" in r for r in result.reasons)


def test_phase5_validator_pause_on_gate_concentration() -> None:
    events = []
    # 55 tasks, all dispatched, but failures concentrated in one gate (100%)
    for i in range(55):
        task_id = f"X{i:03d}"
        ts = f"2026-03-07T{10 + (i // 6):02d}:{i % 6:02d}:00Z"
        events.append(
            {
                "event_type": "routing_decision",
                "ts_utc": ts,
                "task_id": task_id,
                "policy_profile": "economy-first",
                "result": "scheduler_dispatched",
            }
        )
        events.append(
            {
                "event_type": "budget_allocation",
                "ts_utc": ts,
                "task_id": task_id,
                "tenant_id": "default",
                "estimated_cost": 1.30,
                "result": "reserved",
            }
        )
        passed = i < 50  # success ~90.9%
        events.append(
            {
                "event_type": "gate_result",
                "ts_utc": ts,
                "task_id": task_id,
                "gate_name": "pytest -q",
                "passed": passed,
                "duration_ms": 200,
                "failure_reason": None if passed else "assertion",
            }
        )

    result = evaluate_go_no_go(
        events=events,
        baseline_claim_rate=2.0,
        min_tasks=50,
        max_single_gate_failure_percent=30.0,
    )
    assert result.go is False
    assert result.checks["gate_failure_concentration"] is False
    assert any("Single gate failure concentration too high" in r for r in result.reasons)


def test_phase5_validator_ignores_selected_routing_noise() -> None:
    events: list[dict] = []
    for i in range(60):
        task_id = f"N{i:03d}"
        ts = f"2026-03-07T{10 + (i // 6):02d}:{i % 6:02d}:00Z"

        # Selection event should not count against routing efficacy denominator.
        events.append(
            {
                "event_type": "routing_decision",
                "ts_utc": ts,
                "task_id": task_id,
                "policy_profile": "economy-first",
                "result": "selected",
            }
        )
        events.append(
            {
                "event_type": "routing_decision",
                "ts_utc": ts,
                "task_id": task_id,
                "policy_profile": "economy-first",
                "result": "scheduler_dispatched",
            }
        )
        events.append(
            {
                "event_type": "budget_allocation",
                "ts_utc": ts,
                "task_id": task_id,
                "tenant_id": "default",
                "estimated_cost": 1.25,
                "result": "reserved",
            }
        )
        events.append(
            {
                "event_type": "gate_result",
                "ts_utc": ts,
                "task_id": task_id,
                "gate_name": "pytest -q",
                "passed": True,
                "duration_ms": 120,
                "failure_reason": None,
            }
        )

    result = evaluate_go_no_go(
        events=events,
        baseline_claim_rate=3.0,
        min_tasks=50,
    )

    assert result.go is True
    assert result.checks["routing_efficacy"] is True
