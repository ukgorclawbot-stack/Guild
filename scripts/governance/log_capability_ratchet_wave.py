#!/usr/bin/env python3
"""Append ratchet wave execution entries to governance logs."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_STATUS = Path("artifacts/diagnostics/governance_capability_ratchet_status.json")
DEFAULT_LOG_MD = Path("docs/governance/CAPABILITY_RATCHET_EXECUTION_LOG.md")
DEFAULT_LOG_JSONL = Path("artifacts/diagnostics/capability_ratchet_wave_log.jsonl")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Append capability ratchet evaluation results to execution logs."
    )
    parser.add_argument(
        "--status-json",
        type=Path,
        default=DEFAULT_STATUS,
        help=f"Ratchet status JSON path (default: {DEFAULT_STATUS}).",
    )
    parser.add_argument(
        "--log-md",
        type=Path,
        default=DEFAULT_LOG_MD,
        help=f"Markdown execution log path (default: {DEFAULT_LOG_MD}).",
    )
    parser.add_argument(
        "--log-jsonl",
        type=Path,
        default=DEFAULT_LOG_JSONL,
        help=f"JSONL execution log path (default: {DEFAULT_LOG_JSONL}).",
    )
    parser.add_argument(
        "--note",
        default="",
        help="Optional operator note.",
    )
    return parser.parse_args()


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    args = parse_args()
    if not args.status_json.exists():
        print(f"error: ratchet status missing: {args.status_json}")
        return 2

    status = _load_json(args.status_json)
    wave = status.get("wave") or {}
    checks = status.get("checks") or {}
    now = datetime.now(timezone.utc).isoformat()

    entry = {
        "loggedUtc": now,
        "waveId": str(wave.get("waveId") or ""),
        "asOfDate": str(status.get("asOfDate") or ""),
        "ok": bool(status.get("ok")),
        "checks": checks,
        "failReasons": status.get("failReasons") or [],
        "note": str(args.note or ""),
        "sourceStatusJson": str(args.status_json),
    }

    log_jsonl = args.log_jsonl if args.log_jsonl.is_absolute() else (Path.cwd() / args.log_jsonl)
    log_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with log_jsonl.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")

    log_md = args.log_md if args.log_md.is_absolute() else (Path.cwd() / args.log_md)
    log_md.parent.mkdir(parents=True, exist_ok=True)
    if not log_md.exists():
        log_md.write_text(
            "# Capability Ratchet Execution Log\n\n"
            "| Logged UTC | Wave | As-Of Date | Status | Note |\n"
            "| --- | --- | --- | --- | --- |\n",
            encoding="utf-8",
        )
    line = (
        f"| {now} | {entry['waveId'] or '-'} | {entry['asOfDate'] or '-'} | "
        f"{'ok' if entry['ok'] else 'failed'} | {entry['note'] or '-'} |\n"
    )
    with log_md.open("a", encoding="utf-8") as fh:
        fh.write(line)

    print("capability-ratchet-wave-log")
    print(f"wave_id: {entry['waveId'] or '-'}")
    print(f"status: {'ok' if entry['ok'] else 'failed'}")
    print(f"wrote_jsonl: {log_jsonl}")
    print(f"updated_md: {log_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
