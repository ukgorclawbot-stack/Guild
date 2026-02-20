#!/usr/bin/env python3
"""Validate Merlin live-proof scheduler health from scheduler index log."""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class SchedulerRecord:
    timestamp_utc: datetime
    phase: str
    exit_code: int | None
    raw_line: str


def _parse_timestamp(raw: str) -> datetime:
    # scheduler log timestamp uses local-time format in index log
    dt = datetime.strptime(raw, "%Y-%m-%dT%H:%M:%S")
    local_tz = datetime.now().astimezone().tzinfo
    if local_tz is None:
        local_tz = timezone.utc
    return dt.replace(tzinfo=local_tz).astimezone(timezone.utc)


def parse_scheduler_log(path: Path) -> list[SchedulerRecord]:
    records: list[SchedulerRecord] = []
    for raw_line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line.startswith("[") or "]" not in line:
            continue
        ts_raw = line[1 : line.index("]")]
        try:
            ts = _parse_timestamp(ts_raw)
        except ValueError:
            continue
        if "merlin-live-proof-suite start" in line:
            records.append(
                SchedulerRecord(
                    timestamp_utc=ts,
                    phase="start",
                    exit_code=None,
                    raw_line=line,
                )
            )
            continue
        marker = "merlin-live-proof-suite done exit="
        if marker in line:
            code_raw = line.split(marker, 1)[1].strip()
            try:
                code = int(code_raw)
            except ValueError:
                code = None
            records.append(
                SchedulerRecord(
                    timestamp_utc=ts,
                    phase="done",
                    exit_code=code,
                    raw_line=line,
                )
            )
    return records


def evaluate_scheduler_health(
    records: list[SchedulerRecord],
    *,
    now_utc: datetime,
    max_age_minutes: int,
    require_success: bool,
) -> dict[str, Any]:
    done_records = [r for r in records if r.phase == "done"]
    start_records = [r for r in records if r.phase == "start"]

    latest_done = done_records[-1] if done_records else None
    latest_start = start_records[-1] if start_records else None
    latest_event = records[-1] if records else None

    status = "ok"
    reasons: list[str] = []

    if latest_done is None:
        status = "error"
        reasons.append("no_done_record")
    else:
        if require_success and latest_done.exit_code != 0:
            status = "error"
            reasons.append("latest_done_nonzero")

        age_minutes = (now_utc - latest_done.timestamp_utc).total_seconds() / 60.0
        if age_minutes > float(max_age_minutes):
            status = "error"
            reasons.append("latest_done_stale")

    if latest_start and latest_done and latest_start.timestamp_utc > latest_done.timestamp_utc:
        # A run has started after the last done marker; this is in-flight or stuck.
        age_since_start = (now_utc - latest_start.timestamp_utc).total_seconds() / 60.0
        if age_since_start > max(2.0, float(max_age_minutes) / 2.0):
            status = "error"
            reasons.append("run_in_progress_too_long")

    result = {
        "status": status,
        "ok": status == "ok",
        "reasons": reasons,
        "latest_event": _record_to_json(latest_event),
        "latest_start": _record_to_json(latest_start),
        "latest_done": _record_to_json(latest_done),
        "record_count": len(records),
    }
    return result


def _record_to_json(record: SchedulerRecord | None) -> dict[str, Any] | None:
    if record is None:
        return None
    return {
        "timestamp_utc": record.timestamp_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "phase": record.phase,
        "exit_code": record.exit_code,
        "raw_line": record.raw_line,
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Fail-closed health check for Merlin live-proof scheduler log.",
    )
    parser.add_argument(
        "--log-path",
        default="artifacts/automation/merlin_live_proof_suite_scheduler.log",
        help="Scheduler index log path.",
    )
    parser.add_argument(
        "--max-age-minutes",
        type=int,
        default=90,
        help="Maximum allowed age of latest successful done record.",
    )
    parser.add_argument(
        "--allow-nonzero",
        action="store_true",
        help="Do not fail on nonzero latest done exit code.",
    )
    parser.add_argument(
        "--json-out",
        default="",
        help="Optional JSON output path for health result.",
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="Always exit zero; still writes status and reasons.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    log_path = Path(args.log_path).resolve()
    now_utc = datetime.now(timezone.utc)
    payload: dict[str, Any]
    if not log_path.exists():
        payload = {
            "schema_version": "aas.merlin.live_proof_scheduler_health.v1",
            "generated_at_utc": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "log_path": str(log_path),
            "max_age_minutes": int(args.max_age_minutes),
            "allow_nonzero": bool(args.allow_nonzero),
            "status": "error",
            "ok": False,
            "reasons": ["log_not_found"],
            "latest_event": None,
            "latest_start": None,
            "latest_done": None,
            "record_count": 0,
        }
    else:
        records = parse_scheduler_log(log_path)
        health = evaluate_scheduler_health(
            records,
            now_utc=now_utc,
            max_age_minutes=max(1, int(args.max_age_minutes)),
            require_success=not bool(args.allow_nonzero),
        )
        payload = {
            "schema_version": "aas.merlin.live_proof_scheduler_health.v1",
            "generated_at_utc": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "log_path": str(log_path),
            "max_age_minutes": int(args.max_age_minutes),
            "allow_nonzero": bool(args.allow_nonzero),
            **health,
        }

    if args.json_out:
        out_path = Path(args.json_out)
        if not out_path.is_absolute():
            out_path = Path.cwd() / out_path
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    if payload["ok"]:
        latest_done = payload.get("latest_done") or {}
        print(
            "[PASS] merlin_live_proof_scheduler_health "
            f"latest_done={latest_done.get('timestamp_utc')} "
            f"exit={latest_done.get('exit_code')}"
        )
        return 0

    if "log_not_found" in (payload.get("reasons") or []):
        print(f"[FAIL] scheduler log not found: {log_path}")
        return 0 if args.report_only else 1

    print(
        "[FAIL] merlin_live_proof_scheduler_health "
        f"reasons={','.join(payload.get('reasons') or [])}"
    )
    return 0 if args.report_only else 1


if __name__ == "__main__":
    raise SystemExit(main())
