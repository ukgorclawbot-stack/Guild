#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


STRICT_CMD = (
    "bash scripts/check_governance_guardrails.sh "
    "--enforce-single-writer --single-writer-capability game.command "
    "--emit-json artifacts/diagnostics/governance_guardrails_status.json"
)
COLLECTOR_CMD = "python3 scripts/governance/collect_composition_maelstrom_cp4a_status.py"
APPEND_CANARY_CMD = (
    "python3 scripts/governance/append_composition_maelstrom_cp3_canary_status.py"
)
BLOCKER_CMD = (
    "python3 scripts/governance/build_composition_maelstrom_cp4a_blocker_snapshot.py"
)


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _run(command: str, *, cwd: Path) -> dict[str, Any]:
    started = _now_utc()
    proc = subprocess.run(
        command,
        shell=True,
        cwd=str(cwd),
        text=True,
        capture_output=True,
        check=False,
    )
    return {
        "command": command,
        "startedUtc": started,
        "finishedUtc": _now_utc(),
        "exitCode": int(proc.returncode),
        "ok": proc.returncode == 0,
        "stdoutTail": (proc.stdout or "")[-4000:],
        "stderrTail": (proc.stderr or "")[-4000:],
    }


def _load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            return payload
    except Exception:
        return {}
    return {}


def _extract_last_snapshot(payload: dict[str, Any]) -> dict[str, Any] | None:
    records = payload.get("records", [])
    if not isinstance(records, list) or not records:
        return None
    row = records[-1]
    if not isinstance(row, dict):
        return None
    snapshot = row.get("snapshot", {})
    if isinstance(snapshot, dict):
        return snapshot
    return None


def _read_snapshot(root: Path) -> dict[str, Any]:
    guard = _load_json(root / "artifacts/diagnostics/governance_guardrails_status.json")
    collector = _load_json(
        root / "artifacts/diagnostics/composition_maelstrom_cp4a_collector_status.json"
    )
    settings = guard.get("settings", {})
    checks = guard.get("checks", {})
    rec = collector.get("recommendations", {})
    if not isinstance(settings, dict):
        settings = {}
    if not isinstance(checks, dict):
        checks = {}
    if not isinstance(rec, dict):
        rec = {}
    strict_verified = bool(settings.get("enforce_single_writer")) and bool(
        checks.get("single_writer_capability")
    )
    return {
        "strictVerified": strict_verified,
        "cp4aExecute": str(rec.get("cp4a_execute") or "UNKNOWN"),
        "cp4aClose": str(rec.get("cp4a_close") or "UNKNOWN"),
        "cp5Planning": str(rec.get("cp5_planning") or "UNKNOWN"),
    }


def _snapshot_delta(prev: dict[str, Any] | None, cur: dict[str, Any]) -> dict[str, Any]:
    if prev is None:
        return {"changed": True, "fields": list(cur.keys())}
    changed = [k for k, v in cur.items() if prev.get(k) != v]
    return {"changed": bool(changed), "fields": changed}


def _snapshot_field_delta(
    prev: dict[str, Any] | None, cur: dict[str, Any]
) -> dict[str, dict[str, Any]]:
    if prev is None:
        prev = {}
    keys = sorted(set(prev.keys()) | set(cur.keys()))
    changed: dict[str, dict[str, Any]] = {}
    for key in keys:
        prev_v = prev.get(key)
        cur_v = cur.get(key)
        if prev_v != cur_v:
            changed[key] = {"previous": prev_v, "current": cur_v}
    return changed


def _append_session_note(
    *,
    session_path: Path,
    iteration: int,
    total: int,
    snapshot: dict[str, Any],
    delta: dict[str, Any],
) -> None:
    lines: list[str] = []
    lines.append("")
    lines.append(f"## CP4-A Evidence Refresh Delta ({_now_utc()})")
    lines.append(f"- iteration: `{iteration}/{total}`")
    lines.append(f"- strict_verified: `{str(snapshot['strictVerified']).lower()}`")
    lines.append(
        f"- recommendations: `execute={snapshot['cp4aExecute']}`, "
        f"`close={snapshot['cp4aClose']}`, `cp5={snapshot['cp5Planning']}`"
    )
    lines.append(f"- changed: `{str(delta['changed']).lower()}`")
    fields = ", ".join(delta.get("fields", [])) if delta.get("fields") else "-"
    lines.append(f"- changed_fields: `{fields}`")
    session_path.parent.mkdir(parents=True, exist_ok=True)
    with session_path.open("a", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run periodic CP4-A evidence refresh and append deltas."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root path.",
    )
    parser.add_argument(
        "--iterations",
        type=int,
        default=1,
        help="Number of refresh iterations (default: 1).",
    )
    parser.add_argument(
        "--sleep-sec",
        type=int,
        default=30,
        help="Sleep seconds between iterations (default: 30).",
    )
    parser.add_argument(
        "--session-memory-path",
        type=Path,
        help="Optional session memory file to append delta notes.",
    )
    parser.add_argument(
        "--no-run",
        action="store_true",
        help="Do not execute commands; only read current artifacts and write deltas.",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=Path("artifacts/diagnostics/cp4a_evidence_refresh_loop_latest.json"),
        help="JSON report output path.",
    )
    parser.add_argument(
        "--delta-out",
        type=Path,
        default=Path("artifacts/diagnostics/cp4a_evidence_refresh_since_last_run.json"),
        help="Since-last-run delta JSON output path.",
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="Always exit zero even if command stages fail.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = args.repo_root.resolve()
    iterations = max(1, int(args.iterations))
    sleep_sec = max(0, int(args.sleep_sec))
    json_out = args.json_out if args.json_out.is_absolute() else (root / args.json_out)
    delta_out = args.delta_out if args.delta_out.is_absolute() else (root / args.delta_out)

    previous_payload = _load_json(json_out)
    previous_snapshot = _extract_last_snapshot(previous_payload)
    previous_generated_utc = str(previous_payload.get("generatedUtc") or "")

    steps = [STRICT_CMD, COLLECTOR_CMD, APPEND_CANARY_CMD, BLOCKER_CMD]
    prev_snapshot: dict[str, Any] | None = None
    records: list[dict[str, Any]] = []
    failures = 0

    session_path = None
    if args.session_memory_path is not None:
        session_path = (
            args.session_memory_path
            if args.session_memory_path.is_absolute()
            else (root / args.session_memory_path)
        )

    for idx in range(iterations):
        stage_runs: list[dict[str, Any]] = []
        if not args.no_run:
            for command in steps:
                result = _run(command, cwd=root)
                stage_runs.append(result)
                if not result["ok"]:
                    failures += 1
        snapshot = _read_snapshot(root)
        delta = _snapshot_delta(prev_snapshot, snapshot)
        prev_snapshot = dict(snapshot)

        if session_path is not None:
            _append_session_note(
                session_path=session_path,
                iteration=idx + 1,
                total=iterations,
                snapshot=snapshot,
                delta=delta,
            )

        records.append(
            {
                "iteration": idx + 1,
                "generatedUtc": _now_utc(),
                "commands": stage_runs,
                "snapshot": snapshot,
                "delta": delta,
            }
        )

        if idx + 1 < iterations and sleep_sec > 0:
            time.sleep(sleep_sec)

    payload: dict[str, Any] = {
        "schemaName": "CP4AEvidenceRefreshLoopStatus",
        "schemaVersion": "1.0.0",
        "generatedUtc": _now_utc(),
        "repoRoot": str(root),
        "iterations": iterations,
        "noRun": bool(args.no_run),
        "failures": failures,
        "ok": failures == 0,
        "records": records,
    }

    json_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    current_snapshot = records[-1]["snapshot"] if records else {}
    if not isinstance(current_snapshot, dict):
        current_snapshot = {}
    since_last = _snapshot_delta(previous_snapshot, current_snapshot)
    field_delta = _snapshot_field_delta(previous_snapshot, current_snapshot)
    delta_payload: dict[str, Any] = {
        "schemaName": "CP4AEvidenceRefreshSinceLastRun",
        "schemaVersion": "1.0.0",
        "generatedUtc": _now_utc(),
        "baseline": previous_snapshot is None,
        "previousRunGeneratedUtc": previous_generated_utc or None,
        "currentRunGeneratedUtc": payload["generatedUtc"],
        "previousSnapshot": previous_snapshot or {},
        "currentSnapshot": current_snapshot,
        "delta": {
            "changed": bool(since_last["changed"]),
            "fields": list(since_last.get("fields", [])),
            "fieldDelta": field_delta,
        },
    }
    delta_out.parent.mkdir(parents=True, exist_ok=True)
    delta_out.write_text(json.dumps(delta_payload, indent=2) + "\n", encoding="utf-8")

    print("cp4a-evidence-refresh-loop")
    print(f"json_report: {json_out}")
    print(f"since_last_run_report: {delta_out}")
    print(f"iterations: {iterations}")
    print(f"failures: {failures}")
    print(
        "since_last_run_changed: "
        f"{str(delta_payload['delta']['changed']).lower()}"
    )
    print(f"status: {'ok' if failures == 0 else 'degraded'}")

    if failures > 0 and not args.report_only:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
