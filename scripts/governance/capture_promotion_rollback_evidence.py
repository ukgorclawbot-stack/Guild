#!/usr/bin/env python3
"""Capture promotion rollback drill evidence for governance wave artifacts."""

from __future__ import annotations

import argparse
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_JSON_OUT = Path("artifacts/diagnostics/promotion_rollback_evidence.json")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Capture promotion rollback evidence using staged command checks."
    )
    parser.add_argument(
        "--pilot-id",
        required=True,
        help="Pilot identifier (for example: local_agent_host_promotion).",
    )
    parser.add_argument(
        "--source-repo",
        default="AaroneousAutomationSuite",
        help="Source/control-plane repo identifier.",
    )
    parser.add_argument(
        "--target-repo",
        default="standby",
        help="Target/promotion repo identifier.",
    )
    parser.add_argument(
        "--pre-check-cmd",
        dest="pre_check_cmd",
        action="append",
        default=[],
        help="Repeatable command executed before rollback drill.",
    )
    parser.add_argument(
        "--rollback-cmd",
        dest="rollback_cmd",
        action="append",
        default=[],
        help="Repeatable command that performs rollback validation/drill.",
    )
    parser.add_argument(
        "--post-check-cmd",
        dest="post_check_cmd",
        action="append",
        default=[],
        help="Repeatable command executed after rollback drill.",
    )
    parser.add_argument(
        "--timeout-sec",
        type=int,
        default=180,
        help="Per-command timeout in seconds.",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Execute commands. Default is dry-run metadata capture.",
    )
    parser.add_argument(
        "--note",
        default="",
        help="Optional operator note.",
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="Always return success even if checks fail.",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=DEFAULT_JSON_OUT,
        help=f"Output JSON artifact path (default: {DEFAULT_JSON_OUT}).",
    )
    return parser.parse_args()


def _run_command(command: str, timeout_sec: int, apply: bool) -> dict[str, Any]:
    started = datetime.now(timezone.utc).isoformat()
    if not apply:
        return {
            "command": command,
            "startedUtc": started,
            "finishedUtc": started,
            "applied": False,
            "ok": True,
            "exitCode": 0,
            "stdoutTail": "",
            "stderrTail": "dry-run",
        }

    try:
        proc = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=max(1, int(timeout_sec)),
            check=False,
        )
        finished = datetime.now(timezone.utc).isoformat()
        return {
            "command": command,
            "startedUtc": started,
            "finishedUtc": finished,
            "applied": True,
            "ok": proc.returncode == 0,
            "exitCode": int(proc.returncode),
            "stdoutTail": str(proc.stdout or "")[-6000:],
            "stderrTail": str(proc.stderr or "")[-6000:],
        }
    except subprocess.TimeoutExpired as exc:
        finished = datetime.now(timezone.utc).isoformat()
        return {
            "command": command,
            "startedUtc": started,
            "finishedUtc": finished,
            "applied": True,
            "ok": False,
            "exitCode": 124,
            "stdoutTail": str(exc.stdout or "")[-6000:] if isinstance(exc.stdout, str) else "",
            "stderrTail": str(exc.stderr or "")[-6000:] if isinstance(exc.stderr, str) else "timeout",
        }


def _run_stage(commands: list[str], timeout_sec: int, apply: bool) -> dict[str, Any]:
    records = [_run_command(str(cmd), timeout_sec=timeout_sec, apply=apply) for cmd in commands]
    ok = all(bool(item.get("ok")) for item in records) if records else True
    return {
        "count": len(records),
        "ok": bool(ok),
        "commands": records,
    }


def main() -> int:
    args = parse_args()
    apply = bool(args.apply)

    pre_stage = _run_stage([str(x) for x in args.pre_check_cmd], args.timeout_sec, apply)
    rollback_stage = _run_stage([str(x) for x in args.rollback_cmd], args.timeout_sec, apply)
    post_stage = _run_stage([str(x) for x in args.post_check_cmd], args.timeout_sec, apply)

    warnings: list[str] = []
    errors: list[str] = []

    if len(args.rollback_cmd) == 0:
        warnings.append("no rollback commands provided")
    if apply and not pre_stage["ok"]:
        errors.append("pre-check stage failed")
    if apply and not rollback_stage["ok"]:
        errors.append("rollback stage failed")
    if apply and not post_stage["ok"]:
        errors.append("post-check stage failed")

    rollback_proven = bool(apply and len(args.rollback_cmd) > 0 and rollback_stage["ok"])
    ok = len(errors) == 0

    payload = {
        "schemaName": "PromotionRollbackEvidence",
        "schemaVersion": "1.0.0",
        "generatedUtc": datetime.now(timezone.utc).isoformat(),
        "pilotId": str(args.pilot_id),
        "sourceRepo": str(args.source_repo),
        "targetRepo": str(args.target_repo),
        "mode": "apply" if apply else "dry_run",
        "rollbackProven": bool(rollback_proven),
        "stages": {
            "preChecks": pre_stage,
            "rollback": rollback_stage,
            "postChecks": post_stage,
        },
        "warnings": warnings,
        "errors": errors,
        "note": str(args.note or ""),
        "ok": bool(ok),
    }

    out = args.json_out if args.json_out.is_absolute() else (Path.cwd() / args.json_out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    print("promotion-rollback-evidence")
    print(f"pilot_id: {args.pilot_id}")
    print(f"mode: {payload['mode']}")
    print(f"rollback_proven: {payload['rollbackProven']}")
    print(f"warnings: {len(warnings)}")
    print(f"errors: {len(errors)}")
    print(f"status: {'ok' if ok else 'failed'}")
    print(f"wrote: {out}")

    if ok or args.report_only:
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
