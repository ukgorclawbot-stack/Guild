#!/usr/bin/env python3
"""Phase 5 GO/NO-GO validator for collective intelligence rollout."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.aas_show_kpis import _compute_kpis, _load_events, _parse_ts


@dataclass
class GateFailureStats:
    gate_name: str
    count: int
    share_percent: float


@dataclass
class GoNoGoResult:
    go: bool
    reasons: List[str]
    checks: Dict[str, bool]
    stats: Dict[str, Any]


def _compute_gate_failure_stats(events: List[Dict[str, Any]]) -> List[GateFailureStats]:
    gate_events = [e for e in events if e.get("event_type") == "gate_result"]
    failures = [e for e in gate_events if not bool(e.get("passed"))]
    total_failures = len(failures)
    if total_failures == 0:
        return []

    by_gate: Dict[str, int] = {}
    for e in failures:
        gate_name = str(e.get("gate_name") or "unknown_gate")
        by_gate[gate_name] = by_gate.get(gate_name, 0) + 1

    stats: List[GateFailureStats] = []
    for gate_name, count in sorted(by_gate.items()):
        stats.append(
            GateFailureStats(
                gate_name=gate_name,
                count=count,
                share_percent=round((count / total_failures) * 100.0, 2),
            )
        )
    return stats


def evaluate_go_no_go(
    *,
    events: List[Dict[str, Any]],
    baseline_claim_rate: float,
    min_tasks: int = 50,
    routing_min_percent: float = 85.0,
    claim_rate_multiplier: float = 1.5,
    success_min_percent: float = 90.0,
    budget_min_percent: float = 70.0,
    budget_max_percent: float = 80.0,
    max_single_gate_failure_percent: float = 30.0,
) -> GoNoGoResult:
    kpis = _compute_kpis(events)

    routing_events = [e for e in events if e.get("event_type") == "routing_decision"]
    dispatched_task_ids = {
        str(e.get("task_id") or "").strip()
        for e in routing_events
        if e.get("result") == "scheduler_dispatched"
    }

    observed_tasks = len([t for t in dispatched_task_ids if t])

    gate_failure_stats = _compute_gate_failure_stats(events)
    worst_gate_failure_share = max((g.share_percent for g in gate_failure_stats), default=0.0)

    target_claim_rate = baseline_claim_rate * claim_rate_multiplier

    checks = {
        "min_tasks": observed_tasks >= min_tasks,
        "routing_efficacy": kpis.routing_efficacy_percent >= routing_min_percent,
        "claim_rate": kpis.guild_claim_rate_per_hour >= target_claim_rate,
        "autopilot_success": kpis.autopilot_success_rate_percent >= success_min_percent,
        "budget_utilization": budget_min_percent <= kpis.budget_utilization_percent <= budget_max_percent,
        "gate_failure_concentration": worst_gate_failure_share <= max_single_gate_failure_percent,
    }

    reasons: List[str] = []
    if not checks["min_tasks"]:
        reasons.append(f"Insufficient task volume: {observed_tasks} < {min_tasks}")
    if not checks["routing_efficacy"]:
        reasons.append(
            f"Routing efficacy below target: {kpis.routing_efficacy_percent:.2f}% < {routing_min_percent:.2f}%"
        )
    if not checks["claim_rate"]:
        reasons.append(
            f"Claim rate below target: {kpis.guild_claim_rate_per_hour:.2f} < {target_claim_rate:.2f} tasks/hour"
        )
    if not checks["autopilot_success"]:
        reasons.append(
            f"Autopilot success below target: {kpis.autopilot_success_rate_percent:.2f}% < {success_min_percent:.2f}%"
        )
    if not checks["budget_utilization"]:
        reasons.append(
            "Budget utilization outside target window: "
            f"{kpis.budget_utilization_percent:.2f}% not in [{budget_min_percent:.2f}%, {budget_max_percent:.2f}%]"
        )
    if not checks["gate_failure_concentration"]:
        reasons.append(
            f"Single gate failure concentration too high: {worst_gate_failure_share:.2f}% > {max_single_gate_failure_percent:.2f}%"
        )

    # Add observation window summary for traceability.
    ts_values = [
        _parse_ts(str(e["ts_utc"]))
        for e in events
        if isinstance(e.get("ts_utc"), str)
    ]
    window = None
    if ts_values:
        window = {
            "start": min(ts_values).isoformat(),
            "end": max(ts_values).isoformat(),
        }

    stats = {
        "observed_tasks": observed_tasks,
        "kpis": asdict(kpis),
        "target_claim_rate": target_claim_rate,
        "gate_failure_stats": [asdict(g) for g in gate_failure_stats],
        "observation_window": window,
    }

    return GoNoGoResult(
        go=all(checks.values()),
        reasons=reasons,
        checks=checks,
        stats=stats,
    )


def _print_result(result: GoNoGoResult) -> None:
    verdict = "GO" if result.go else "PAUSE"
    print(f"Phase 5 Verdict: {verdict}")
    print("=" * 36)
    print("Checks:")
    for name, ok in result.checks.items():
        marker = "PASS" if ok else "FAIL"
        print(f"- {name}: {marker}")

    if result.reasons:
        print("\nReasons:")
        for reason in result.reasons:
            print(f"- {reason}")

    print("\nStats:")
    print(json.dumps(result.stats, indent=2))


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate Phase 5 GO/NO-GO KPI thresholds")
    parser.add_argument(
        "--telemetry-path",
        default=str(Path(".opencode") / "runs" / "telemetry" / "orchestrator_events.jsonl"),
        help="Path to orchestrator telemetry JSONL",
    )
    parser.add_argument(
        "--baseline-claim-rate",
        type=float,
        required=True,
        help="Baseline claim rate (tasks/hour) used for 1.5x check",
    )
    parser.add_argument("--min-tasks", type=int, default=50)
    parser.add_argument("--routing-min-percent", type=float, default=85.0)
    parser.add_argument("--claim-rate-multiplier", type=float, default=1.5)
    parser.add_argument("--success-min-percent", type=float, default=90.0)
    parser.add_argument("--budget-min-percent", type=float, default=70.0)
    parser.add_argument("--budget-max-percent", type=float, default=80.0)
    parser.add_argument("--max-single-gate-failure-percent", type=float, default=30.0)
    parser.add_argument(
        "--json-out",
        default=None,
        help="Optional output path for machine-readable result JSON",
    )
    args = parser.parse_args()

    events = _load_events(Path(args.telemetry_path))
    result = evaluate_go_no_go(
        events=events,
        baseline_claim_rate=float(args.baseline_claim_rate),
        min_tasks=int(args.min_tasks),
        routing_min_percent=float(args.routing_min_percent),
        claim_rate_multiplier=float(args.claim_rate_multiplier),
        success_min_percent=float(args.success_min_percent),
        budget_min_percent=float(args.budget_min_percent),
        budget_max_percent=float(args.budget_max_percent),
        max_single_gate_failure_percent=float(args.max_single_gate_failure_percent),
    )

    _print_result(result)

    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(
                {
                    "go": result.go,
                    "checks": result.checks,
                    "reasons": result.reasons,
                    "stats": result.stats,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

    return 0 if result.go else 2


if __name__ == "__main__":
    raise SystemExit(main())
