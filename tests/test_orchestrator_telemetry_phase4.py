"""Phase 4 tests for orchestrator telemetry and KPI tooling."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from uaf.orchestrator_telemetry import OrchestratorTelemetry
from uaf.policy_orchestrator import PolicyOrchestrator, RoutingProfile, TaskComplexity, TaskMetadata
from scripts.aas_show_kpis import _compute_kpis


class TestOrchestratorTelemetry:
    def test_emit_routing_decision_writes_jsonl(self, tmp_path: Path) -> None:
        sink = tmp_path / "events.jsonl"
        telemetry = OrchestratorTelemetry(sink_path=sink)

        telemetry.emit_routing_decision(
            task_id="task-1",
            policy_profile="economy-first",
            selected_model="gemini-2.0-flash",
            fallback_chain=["gemini-2.0-flash", "gpt-4o"],
            estimated_cost=0.02,
            repo_type="python",
            result="selected",
        )

        rows = [json.loads(line) for line in sink.read_text(encoding="utf-8").splitlines() if line.strip()]
        assert len(rows) == 1
        assert rows[0]["event_type"] == "routing_decision"
        assert rows[0]["task_id"] == "task-1"
        assert rows[0]["selected_model"] == "gemini-2.0-flash"

    def test_emit_budget_and_gate_events(self, tmp_path: Path) -> None:
        sink = tmp_path / "events.jsonl"
        telemetry = OrchestratorTelemetry(sink_path=sink)

        telemetry.emit_budget_allocation(
            task_id="task-2",
            tenant_id="default",
            estimated_cost=0.20,
            actual_spend=0.18,
            result="committed",
            allocation_id="alloc-123",
        )
        telemetry.emit_gate_result(
            task_id="task-2",
            gate_name="pytest -q",
            passed=False,
            duration_ms=512,
            failure_reason="assertion failed",
        )

        rows = [json.loads(line) for line in sink.read_text(encoding="utf-8").splitlines() if line.strip()]
        assert len(rows) == 2
        assert rows[0]["event_type"] == "budget_allocation"
        assert rows[1]["event_type"] == "gate_result"
        assert rows[1]["passed"] is False


class TestPolicyOrchestratorTelemetryIntegration:
    def test_decide_emits_routing_and_budget_events(self, tmp_path: Path) -> None:
        sink = tmp_path / "events.jsonl"
        telemetry = OrchestratorTelemetry(sink_path=sink)
        orchestrator = PolicyOrchestrator(telemetry=telemetry)

        decision = orchestrator.decide(
            TaskMetadata(
                task_id="task-3",
                tenant_id="tenant-a",
                repo_type="python",
                profile=RoutingProfile.ECONOMY_FIRST,
                complexity=TaskComplexity.SIMPLE,
                budget_ceiling=1.0,
            )
        )
        assert decision.model

        rows = [json.loads(line) for line in sink.read_text(encoding="utf-8").splitlines() if line.strip()]
        event_types = [r["event_type"] for r in rows]
        assert "routing_decision" in event_types
        assert "budget_allocation" in event_types
        budget_rows = [r for r in rows if r["event_type"] == "budget_allocation"]
        assert any(r.get("result") == "reserved" for r in budget_rows)


class TestKPIDashboardComputation:
    def test_compute_kpis(self) -> None:
        events = [
            {
                "event_type": "routing_decision",
                "ts_utc": "2026-03-07T10:00:00Z",
                "task_id": "A",
                "policy_profile": "economy-first",
                "result": "scheduler_dispatched",
            },
            {
                "event_type": "routing_decision",
                "ts_utc": "2026-03-07T11:00:00Z",
                "task_id": "B",
                "policy_profile": "economy-first",
                "result": "scheduler_dispatched",
            },
            {
                "event_type": "budget_allocation",
                "ts_utc": "2026-03-07T10:01:00Z",
                "task_id": "A",
                "tenant_id": "default",
                "estimated_cost": 10.0,
                "result": "reserved",
            },
            {
                "event_type": "gate_result",
                "ts_utc": "2026-03-07T10:02:00Z",
                "task_id": "A",
                "gate_name": "pytest -q",
                "passed": True,
                "duration_ms": 200,
            },
            {
                "event_type": "gate_result",
                "ts_utc": "2026-03-07T11:02:00Z",
                "task_id": "B",
                "gate_name": "pytest -q",
                "passed": False,
                "duration_ms": 220,
                "failure_reason": "failure",
            },
        ]

        report = _compute_kpis(events)

        assert report.routing_efficacy_percent == 100.0
        assert report.guild_claim_rate_per_hour > 0
        assert report.autopilot_success_rate_percent == 50.0
        assert report.budget_utilization_percent == 10.0
        assert report.gate_failure_distribution.get("pytest -q") == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
