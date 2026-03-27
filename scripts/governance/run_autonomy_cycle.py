#!/usr/bin/env python3
"""Run one full AAS autonomy cycle and emit status/escalation artifacts."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class StepSpec:
    name: str
    command: list[str]
    cwd: Path
    required: bool = True


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _utc_today_date() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _render_command(command: list[str]) -> str:
    return " ".join(command)


def _run_step(step: StepSpec) -> dict[str, Any]:
    started = time.time()
    completed = subprocess.run(step.command, cwd=str(step.cwd), check=False)
    elapsed_ms = int((time.time() - started) * 1000)
    return {
        "name": step.name,
        "required": step.required,
        "command": _render_command(step.command),
        "cwd": str(step.cwd),
        "returnCode": int(completed.returncode),
        "ok": completed.returncode == 0,
        "durationMs": elapsed_ms,
    }


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None
    if isinstance(payload, dict):
        return payload
    return None


def _queue_alerts(
    queue_pressure: float | None,
    *,
    high_threshold: float,
    critical_threshold: float,
) -> list[str]:
    if queue_pressure is None:
        return []
    alerts: list[str] = []
    if queue_pressure >= critical_threshold:
        alerts.append("queue_pressure_critical")
    elif queue_pressure >= high_threshold:
        alerts.append("queue_pressure_high")
    return alerts


def _build_escalation_payload(
    *,
    cycle_started_utc: str,
    cycle_completed_utc: str,
    status_artifact: str,
    failed_required_steps: list[str],
    queue_pressure: float | None,
    queue_alerts: list[str],
) -> dict[str, Any]:
    severity = "critical" if failed_required_steps else "high"
    summary_parts: list[str] = []
    if failed_required_steps:
        summary_parts.append(
            "required steps failed: " + ", ".join(failed_required_steps)
        )
    if queue_alerts:
        summary_parts.append("queue alerts: " + ", ".join(queue_alerts))
    summary = "; ".join(summary_parts) if summary_parts else "escalation"

    return {
        "schemaName": "GuildAutonomyCycleEscalation",
        "schemaVersion": "1.0.0",
        "generatedUtc": cycle_completed_utc,
        "severity": severity,
        "summary": summary,
        "source": {
            "component": "aas_autonomy_cycle_runner",
            "cycleStartedUtc": cycle_started_utc,
            "cycleCompletedUtc": cycle_completed_utc,
            "statusArtifact": status_artifact,
        },
        "hardBlocks": failed_required_steps,
        "queue": {
            "queuePressure": queue_pressure,
            "alerts": queue_alerts,
        },
        "suggestedActions": [
            "triage required step failures first",
            "route escalation into guild intake queue",
            "rerun autonomy cycle after remediation",
        ],
    }


def _build_guild_task_payload(
    *,
    generated_utc: str,
    status_artifact: str,
    required_failures: list[str],
    queue_alerts: list[str],
    queue_pressure: float | None,
) -> dict[str, Any]:
    active = bool(required_failures) or bool(queue_alerts)
    if required_failures:
        priority = "Urgent"
        status = "Queued"
        summary = "Autonomy cycle required gate failures"
    elif "queue_pressure_critical" in queue_alerts:
        priority = "Urgent"
        status = "Queued"
        summary = "Autonomy cycle queue pressure critical"
    elif "queue_pressure_high" in queue_alerts:
        priority = "High"
        status = "Queued"
        summary = "Autonomy cycle queue pressure high"
    else:
        priority = "Medium"
        status = "Done"
        summary = "Autonomy cycle healthy"

    return {
        "schemaName": "GuildAutonomyCycleTaskPayload",
        "schemaVersion": "1.0.0",
        "generatedUtc": generated_utc,
        "active": active,
        "task": {
            "external_id": "AAS-AUTONOMY-CYCLE-LATEST",
            "priority": priority,
            "status": status,
            "assignee": "Unassigned",
            "title": summary,
            "depends_on": "-",
            "details": {
                "required_failures": required_failures,
                "queue_alerts": queue_alerts,
                "queue_pressure": queue_pressure,
                "status_artifact": status_artifact,
            },
        },
    }


def _build_guild_task_board_upsert_step(
    args: argparse.Namespace,
    *,
    repo_root: Path,
    task_payload_out: Path,
) -> StepSpec | None:
    if bool(args.skip_guild_task_board_upsert):
        return None

    py = sys.executable
    command = [
        py,
        str(repo_root / "guild" / "scripts" / "upsert_autonomy_cycle_task_payload.py"),
        "--payload",
        str(task_payload_out),
        "--board",
        str(args.guild_task_board),
        "--task-id",
        str(args.guild_task_id),
        "--source",
        str(args.guild_task_source),
    ]
    if bool(args.skip_task_board_upsert_when_inactive):
        command.append("--skip-inactive")

    return StepSpec(
        name="guild_autonomy_task_board_upsert",
        command=command,
        cwd=repo_root,
        required=False,
    )


def _build_steps(args: argparse.Namespace, repo_root: Path) -> list[StepSpec]:
    py = sys.executable
    today = _utc_today_date()
    queue_focus_max_tasks = int(getattr(args, "queue_pressure_focus_max_tasks", 25))
    skip_queue_focus = bool(getattr(args, "skip_queue_pressure_focus_intake", False))
    queue_high_threshold = float(getattr(args, "queue_pressure_high_threshold", 0.70))
    queue_critical_threshold = float(
        getattr(args, "queue_pressure_critical_threshold", 0.85)
    )

    myfortress_status_output = (
        f"docs/policy/CHIMERA_V2_CP4_STATUS_AUTOGENERATED_{today}.md"
    )
    myfortress_cmd = [
        py,
        str(repo_root / "MyFortress" / "scripts" / "run_policy_pipeline.py"),
        "--cycle-id",
        f"CHIMERA-V2-AUTONOMY-CYCLE-{today}",
        "--date",
        today,
        "--snapshot-id",
        "autonomy-cycle-latest",
        "--trend-output",
        "artifacts/ci/policy_trend_autonomy_cycle_latest.json",
        "--status-output",
        myfortress_status_output,
        "--summary-output",
        "artifacts/ci/policy_pipeline_summary.json",
        "--strict",
    ]

    library_weekly_report_cmd = [
        py,
        str(
            repo_root
            / "Library"
            / "scripts"
            / "generate_component_lifecycle_weekly_report.py"
        ),
        "--json-out",
        "docs/source-of-truth/COMPONENT_LIFECYCLE_WEEKLY_REPORT.json",
        "--md-out",
        "docs/source-of-truth/COMPONENT_LIFECYCLE_WEEKLY_REPORT.md",
    ]
    merlin_cmd = [
        py,
        str(repo_root / "scripts" / "governance" / "run_merlin_live_runtime_proof.py"),
        "--repo-root",
        str(repo_root),
        "--base-url",
        args.merlin_base_url,
        "--api-key",
        args.merlin_api_key,
        "--artifact",
        "artifacts/diagnostics/merlin_live_runtime_proof_latest.json",
    ]
    if args.auto_start_merlin:
        merlin_cmd.append("--auto-start")
    if args.disable_metrics_on_merlin_start:
        merlin_cmd.append("--disable-metrics-on-start")
    if args.verify_read_only_branch:
        merlin_cmd.append("--verify-read-only-branch")

    steps = [
        StepSpec(
            name="guild_guardrails",
            command=["bash", "scripts/check_guild_guardrails.sh"],
            cwd=repo_root,
        ),
        StepSpec(
            name="governance_guardrails",
            command=[
                "bash",
                "scripts/check_governance_guardrails.sh",
                "--emit-json",
                "artifacts/diagnostics/governance_guardrails_status.json",
            ],
            cwd=repo_root,
        ),
        StepSpec(
            name="roadmap_sync",
            command=[
                py,
                str(
                    repo_root
                    / "scripts"
                    / "governance"
                    / "orchestrator_roadmap_sync_sweep.py"
                ),
                "--aas-root",
                str(repo_root),
                "--workspace-root",
                str(repo_root),
            ],
            cwd=repo_root,
        ),
        StepSpec(
            name="suggestions_sync",
            command=[
                py,
                str(
                    repo_root
                    / "scripts"
                    / "governance"
                    / "orchestrator_suggestions_sync_sweep.py"
                ),
                "--aas-root",
                str(repo_root),
                "--workspace-root",
                str(repo_root),
            ],
            cwd=repo_root,
        ),
        StepSpec(
            name="maelstrom_readiness_gate",
            command=[
                py,
                str(
                    repo_root
                    / "Maelstrom"
                    / "scripts"
                    / "run_cross_repo_readiness_gate.py"
                ),
                "--scope-mode",
                "local_maelstrom",
                "--skip-strict",
                "--xunit-summary",
            ],
            cwd=repo_root,
        ),
        StepSpec(
            name="myfortress_policy_pipeline",
            command=myfortress_cmd,
            cwd=repo_root / "MyFortress",
        ),
        StepSpec(
            name="library_lifecycle_weekly_report",
            command=library_weekly_report_cmd,
            cwd=repo_root / "Library",
            required=False,
        ),
        StepSpec(
            name="guild_weekly_report",
            command=[
                py,
                str(repo_root / "guild" / "scripts" / "guild_weekly_report.py"),
                "--board",
                "guild/ACTIVE_TASKS.md",
                "--out",
                "guild/artifacts/guild/reports/WEEKLY_STATUS_LATEST.md",
            ],
            cwd=repo_root,
            required=False,
        ),
        StepSpec(
            name="guild_lifecycle_report",
            command=[
                py,
                str(
                    repo_root / "guild" / "scripts" / "guild_lifecycle_weekly_report.py"
                ),
                "--board",
                "guild/ACTIVE_TASKS.md",
                "--library-root",
                "Library",
                "--out-json",
                "guild/artifacts/guild/reports/COMPONENT_LIFECYCLE_WEEKLY_REPORT_LATEST.json",
                "--out-md",
                "guild/artifacts/guild/reports/COMPONENT_LIFECYCLE_WEEKLY_REPORT_LATEST.md",
            ],
            cwd=repo_root,
            required=False,
        ),
        StepSpec(
            name="merlin_live_runtime_proof",
            command=merlin_cmd,
            cwd=repo_root,
        ),
        StepSpec(
            name="orchestrator_weekly_digest",
            command=[
                py,
                str(
                    repo_root
                    / "scripts"
                    / "governance"
                    / "orchestrator_weekly_digest.py"
                ),
                "--repo-root",
                str(repo_root),
            ],
            cwd=repo_root,
        ),
    ]

    if not skip_queue_focus:
        steps.append(
            StepSpec(
                name="guild_queue_pressure_focus_intake",
                command=[
                    py,
                    str(
                        repo_root
                        / "guild"
                        / "scripts"
                        / "build_queue_pressure_focus_intake.py"
                    ),
                    "--board",
                    "guild/ACTIVE_TASKS.md",
                    "--lifecycle-report",
                    "guild/artifacts/guild/reports/COMPONENT_LIFECYCLE_WEEKLY_REPORT_LATEST.json",
                    "--out-json",
                    "artifacts/guild/intake/QUEUE_PRESSURE_FOCUS_LATEST.json",
                    "--out-md",
                    "artifacts/guild/intake/QUEUE_PRESSURE_FOCUS_LATEST.md",
                    "--max-tasks",
                    str(queue_focus_max_tasks),
                    "--queue-pressure-high-threshold",
                    str(queue_high_threshold),
                    "--queue-pressure-critical-threshold",
                    str(queue_critical_threshold),
                ],
                cwd=repo_root,
                required=False,
            )
        )

    return steps


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run one full autonomy cycle with deterministic status output."
    )
    parser.add_argument("--repo-root", default=".")
    parser.add_argument(
        "--status-out",
        default="artifacts/diagnostics/autonomy_cycle_status.json",
    )
    parser.add_argument(
        "--escalation-out",
        default="artifacts/guild/intake/autonomy_cycle_escalation_latest.json",
    )
    parser.add_argument(
        "--task-payload-out",
        default="artifacts/guild/intake/autonomy_cycle_task_payload_latest.json",
    )
    parser.add_argument("--guild-task-board", default="guild/ACTIVE_TASKS.md")
    parser.add_argument("--guild-task-id", default="AAS-AUTO-CYCLE")
    parser.add_argument(
        "--guild-task-source",
        default="AaroneousAutomationSuite/artifacts/guild/intake/autonomy_cycle_task_payload_latest.json",
    )
    parser.add_argument("--skip-guild-task-board-upsert", action="store_true")
    parser.add_argument(
        "--skip-task-board-upsert-when-inactive",
        action="store_true",
    )
    parser.add_argument("--fail-fast", action="store_true")
    parser.add_argument("--merlin-base-url", default="http://localhost:8001")
    parser.add_argument("--merlin-api-key", default="merlin-secret-key")
    parser.add_argument("--auto-start-merlin", action="store_true")
    parser.add_argument("--disable-metrics-on-merlin-start", action="store_true")
    parser.add_argument("--verify-read-only-branch", action="store_true")
    parser.add_argument("--queue-pressure-high-threshold", type=float, default=0.70)
    parser.add_argument("--queue-pressure-critical-threshold", type=float, default=0.85)
    parser.add_argument("--queue-pressure-focus-max-tasks", type=int, default=25)
    parser.add_argument("--skip-queue-pressure-focus-intake", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    repo_root = Path(args.repo_root).resolve()
    status_out = Path(args.status_out)
    if not status_out.is_absolute():
        status_out = (repo_root / status_out).resolve()
    escalation_out = Path(args.escalation_out)
    if not escalation_out.is_absolute():
        escalation_out = (repo_root / escalation_out).resolve()
    task_payload_out = Path(args.task_payload_out)
    if not task_payload_out.is_absolute():
        task_payload_out = (repo_root / task_payload_out).resolve()

    started_utc = _utc_now_iso()
    started = time.time()

    step_results: list[dict[str, Any]] = []
    for step in _build_steps(args, repo_root):
        print(f"[run] {step.name}: {_render_command(step.command)}")
        result = _run_step(step)
        step_results.append(result)
        if not bool(result["ok"]):
            print(f"[error] step failed: {step.name} (exit={result['returnCode']})")
            if args.fail_fast:
                break
        else:
            print(f"[ok] step complete: {step.name}")

    completed_utc = _utc_now_iso()
    duration_ms = int((time.time() - started) * 1000)

    required_failures = [
        result["name"]
        for result in step_results
        if (not bool(result["ok"])) and bool(result["required"])
    ]

    lifecycle_report = _read_json_if_exists(
        repo_root
        / "guild"
        / "artifacts"
        / "guild"
        / "reports"
        / "COMPONENT_LIFECYCLE_WEEKLY_REPORT_LATEST.json"
    )
    queue_pressure: float | None = None
    if isinstance(lifecycle_report, dict):
        delegation = lifecycle_report.get("delegation_impact")
        if isinstance(delegation, dict):
            value = delegation.get("queue_pressure")
            if isinstance(value, (int, float)):
                queue_pressure = float(value)

    queue_alerts = _queue_alerts(
        queue_pressure,
        high_threshold=float(args.queue_pressure_high_threshold),
        critical_threshold=float(args.queue_pressure_critical_threshold),
    )

    task_payload = _build_guild_task_payload(
        generated_utc=completed_utc,
        status_artifact=str(status_out),
        required_failures=required_failures,
        queue_alerts=queue_alerts,
        queue_pressure=queue_pressure,
    )
    _write_json(task_payload_out, task_payload)
    print(f"[ok] guild task payload: {task_payload_out}")

    board_upsert_step = _build_guild_task_board_upsert_step(
        args,
        repo_root=repo_root,
        task_payload_out=task_payload_out,
    )
    if board_upsert_step is not None:
        print(
            "[run]"
            f" {board_upsert_step.name}:"
            f" {_render_command(board_upsert_step.command)}"
        )
        board_upsert_result = _run_step(board_upsert_step)
        step_results.append(board_upsert_result)
        if bool(board_upsert_result["ok"]):
            print(f"[ok] step complete: {board_upsert_step.name}")
        else:
            print(
                "[warn] optional step failed:"
                f" {board_upsert_step.name}"
                f" (exit={board_upsert_result['returnCode']})"
            )

    required_failures = [
        result["name"]
        for result in step_results
        if (not bool(result["ok"])) and bool(result["required"])
    ]

    status_payload = {
        "schemaName": "AASAutonomyCycleStatus",
        "schemaVersion": "1.0.0",
        "generatedUtc": completed_utc,
        "cycle": {
            "startedUtc": started_utc,
            "completedUtc": completed_utc,
            "durationMs": duration_ms,
        },
        "config": {
            "repoRoot": str(repo_root),
            "merlinBaseUrl": args.merlin_base_url,
            "autoStartMerlin": bool(args.auto_start_merlin),
            "verifyReadOnlyBranch": bool(args.verify_read_only_branch),
            "failFast": bool(args.fail_fast),
            "queuePressureHighThreshold": float(args.queue_pressure_high_threshold),
            "queuePressureCriticalThreshold": float(
                args.queue_pressure_critical_threshold
            ),
            "queuePressureFocusMaxTasks": int(args.queue_pressure_focus_max_tasks),
            "queuePressureFocusIntakeEnabled": not bool(
                args.skip_queue_pressure_focus_intake
            ),
            "guildTaskBoard": str(args.guild_task_board),
            "guildTaskId": str(args.guild_task_id),
            "guildTaskBoardUpsertEnabled": not bool(args.skip_guild_task_board_upsert),
            "skipTaskBoardUpsertWhenInactive": bool(
                args.skip_task_board_upsert_when_inactive
            ),
        },
        "summary": {
            "stepsRun": len(step_results),
            "requiredFailures": len(required_failures),
            "queuePressure": queue_pressure,
            "queueAlerts": queue_alerts,
            "ok": len(required_failures) == 0,
        },
        "requiredFailedSteps": required_failures,
        "steps": step_results,
    }
    _write_json(status_out, status_payload)
    print(f"[ok] status artifact: {status_out}")

    should_escalate = len(required_failures) > 0
    if should_escalate:
        escalation_payload = _build_escalation_payload(
            cycle_started_utc=started_utc,
            cycle_completed_utc=completed_utc,
            status_artifact=str(status_out),
            failed_required_steps=required_failures,
            queue_pressure=queue_pressure,
            queue_alerts=queue_alerts,
        )
        _write_json(escalation_out, escalation_payload)
        print(f"[warn] escalation artifact: {escalation_out}")
    else:
        _write_json(
            escalation_out,
            {
                "schemaName": "GuildAutonomyCycleEscalation",
                "schemaVersion": "1.0.0",
                "generatedUtc": completed_utc,
                "severity": "none",
                "active": False,
                "summary": "no required failures",
                "source": {
                    "component": "aas_autonomy_cycle_runner",
                    "cycleStartedUtc": started_utc,
                    "cycleCompletedUtc": completed_utc,
                    "statusArtifact": str(status_out),
                },
                "hardBlocks": [],
                "queue": {
                    "queuePressure": queue_pressure,
                    "alerts": queue_alerts,
                },
                "suggestedActions": [],
            },
        )
        print(f"[ok] escalation artifact (inactive): {escalation_out}")

    return 0 if len(required_failures) == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
