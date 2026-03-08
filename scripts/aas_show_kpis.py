#!/usr/bin/env python3
"""Display collective intelligence KPIs from orchestrator telemetry jsonl."""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List


DEFAULT_TELEMETRY_PATH = (
    Path(".opencode") / "runs" / "telemetry" / "orchestrator_events.jsonl"
)


@dataclass
class KPIReport:
    routing_efficacy_percent: float
    guild_claim_rate_per_hour: float
    autopilot_success_rate_percent: float
    budget_utilization_percent: float
    gate_failure_distribution: Dict[str, int]


def _parse_ts(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _load_events(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []

    events: List[Dict[str, Any]] = []
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
            if isinstance(row, dict):
                events.append(row)
        except Exception:
            continue
    return events


def _compute_kpis(events: Iterable[Dict[str, Any]]) -> KPIReport:
    rows = list(events)
    if not rows:
        return KPIReport(0.0, 0.0, 0.0, 0.0, {})

    routing = [e for e in rows if e.get("event_type") == "routing_decision"]
    budget = [e for e in rows if e.get("event_type") == "budget_allocation"]
    gates = [e for e in rows if e.get("event_type") == "gate_result"]

    # KPI 1: routing efficacy for economy-first lanes.
    economy = [e for e in routing if e.get("policy_profile") == "economy-first"]
    # Ignore pre-dispatch selection events (result="selected") when computing
    # efficacy, otherwise mixed streams can undercount success by double-counting
    # denominator-only events.
    economy_attempts = [
        e for e in economy if str(e.get("result") or "") != "selected"
    ]
    if not economy_attempts:
        # Backward compatibility for older streams that only contain dispatches.
        economy_attempts = economy

    economy_success = [
        e
        for e in economy_attempts
        if str(e.get("result") or "").startswith("scheduler_dispatched")
    ]
    routing_efficacy = (
        (len(economy_success) / len(economy_attempts) * 100.0)
        if economy_attempts
        else 0.0
    )

    # KPI 2: claim rate (proxy via unique dispatched tasks over observed hours).
    dispatched_task_ids = {
        str(e.get("task_id") or "").strip()
        for e in routing
        if e.get("result") == "scheduler_dispatched"
    }
    timestamps = [
        _parse_ts(str(e["ts_utc"]))
        for e in routing
        if isinstance(e.get("ts_utc"), str)
    ]
    if len(timestamps) >= 2:
        observed_hours = max((max(timestamps) - min(timestamps)).total_seconds() / 3600.0, 1 / 60)
    else:
        observed_hours = 1 / 60
    claim_rate = len(dispatched_task_ids) / observed_hours

    # KPI 3: autopilot success rate from gate results by task.
    by_task: Dict[str, List[bool]] = defaultdict(list)
    for e in gates:
        task_id = str(e.get("task_id") or "unknown")
        by_task[task_id].append(bool(e.get("passed")))

    successful_tasks = sum(1 for outcomes in by_task.values() if outcomes and all(outcomes))
    autopilot_success = (successful_tasks / len(by_task) * 100.0) if by_task else 0.0

    # KPI 4: budget utilization (assume default $100/day per active tenant).
    reserved = [e for e in budget if e.get("result") == "reserved"]
    estimated_spend = sum(float(e.get("estimated_cost") or 0.0) for e in reserved)
    active_tenants = {
        str(e.get("tenant_id") or "default")
        for e in budget
    }
    ceiling = 100.0 * max(len(active_tenants), 1)
    budget_utilization = min((estimated_spend / ceiling) * 100.0, 100.0)

    # KPI 5: gate failure distribution.
    failure_counter: Counter[str] = Counter()
    for e in gates:
        if not bool(e.get("passed")):
            failure_counter[str(e.get("gate_name") or "unknown_gate")] += 1

    return KPIReport(
        routing_efficacy_percent=round(routing_efficacy, 2),
        guild_claim_rate_per_hour=round(claim_rate, 2),
        autopilot_success_rate_percent=round(autopilot_success, 2),
        budget_utilization_percent=round(budget_utilization, 2),
        gate_failure_distribution=dict(failure_counter),
    )


def _print_report(report: KPIReport, *, telemetry_path: Path) -> None:
    print("Collective Intelligence KPI Dashboard")
    print("=" * 40)
    print(f"Telemetry source: {telemetry_path}")
    print()
    print(f"1) Merlin Routing Efficacy: {report.routing_efficacy_percent:.2f}%")
    print(f"2) Guild Claim Rate: {report.guild_claim_rate_per_hour:.2f} tasks/hour")
    print(f"3) Autopilot Success Rate: {report.autopilot_success_rate_percent:.2f}%")
    print(f"4) Budget Utilization: {report.budget_utilization_percent:.2f}%")
    print("5) Gate Failure Distribution:")
    if not report.gate_failure_distribution:
        print("   - none")
    else:
        for gate_name, count in sorted(report.gate_failure_distribution.items()):
            print(f"   - {gate_name}: {count}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Show AAS collective intelligence KPIs")
    parser.add_argument(
        "--telemetry-path",
        default=str(DEFAULT_TELEMETRY_PATH),
        help="Path to orchestrator telemetry jsonl",
    )
    args = parser.parse_args()

    telemetry_path = Path(args.telemetry_path)
    events = _load_events(telemetry_path)
    report = _compute_kpis(events)
    _print_report(report, telemetry_path=telemetry_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
