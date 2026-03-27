#!/usr/bin/env python3
"""Evaluate capability drift metrics against staged ratchet schedule."""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_REPORT = Path("artifacts/diagnostics/governance_capability_naming_validation.json")
DEFAULT_SCHEDULE = Path("config/governance/capability_ratchet_schedule.json")
DEFAULT_JSON_OUT = Path("artifacts/diagnostics/governance_capability_ratchet_status.json")


@dataclass(frozen=True)
class RatchetWave:
    wave_id: str
    owner: str
    target_date: date
    max_unmapped_non_canonical: int
    max_duplicate_capability_count: int


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Evaluate capability naming drift metrics against ratchet waves."
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=DEFAULT_REPORT,
        help=f"Capability naming report path (default: {DEFAULT_REPORT}).",
    )
    parser.add_argument(
        "--schedule",
        type=Path,
        default=DEFAULT_SCHEDULE,
        help=f"Ratchet schedule path (default: {DEFAULT_SCHEDULE}).",
    )
    parser.add_argument(
        "--wave-id",
        default=None,
        help="Explicit wave id to evaluate. Defaults to active wave by date.",
    )
    parser.add_argument(
        "--as-of-date",
        default=None,
        help="As-of date (YYYY-MM-DD). Defaults to UTC today.",
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="Return success even when thresholds are missed.",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=DEFAULT_JSON_OUT,
        help=f"Output JSON path (default: {DEFAULT_JSON_OUT}).",
    )
    return parser.parse_args()


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _parse_wave(item: dict[str, Any]) -> RatchetWave:
    return RatchetWave(
        wave_id=str(item["waveId"]),
        owner=str(item.get("owner") or ""),
        target_date=date.fromisoformat(str(item["targetDate"])),
        max_unmapped_non_canonical=int(item["maxUnmappedNonCanonical"]),
        max_duplicate_capability_count=int(item["maxDuplicateCapabilityCount"]),
    )


def _resolve_active_wave(
    waves: list[RatchetWave], as_of: date, wave_id: str | None
) -> RatchetWave:
    if wave_id:
        for wave in waves:
            if wave.wave_id == wave_id:
                return wave
        raise ValueError(f"wave id not found in schedule: {wave_id}")

    eligible = [w for w in waves if w.target_date <= as_of]
    if eligible:
        eligible.sort(key=lambda w: w.target_date)
        return eligible[-1]
    waves_sorted = sorted(waves, key=lambda w: w.target_date)
    return waves_sorted[0]


def main() -> int:
    args = parse_args()
    if not args.schedule.exists():
        print(f"error: schedule not found: {args.schedule}")
        return 2
    if not args.report.exists():
        print(f"error: report not found: {args.report}")
        return 2

    schedule_payload = _load_json(args.schedule)
    waves_raw = schedule_payload.get("waves")
    if not isinstance(waves_raw, list) or len(waves_raw) == 0:
        print("error: invalid schedule: missing waves")
        return 2

    waves = [_parse_wave(item) for item in waves_raw if isinstance(item, dict)]
    if len(waves) == 0:
        print("error: invalid schedule: no valid waves")
        return 2

    as_of = date.fromisoformat(args.as_of_date) if args.as_of_date else datetime.now(timezone.utc).date()
    try:
        wave = _resolve_active_wave(waves, as_of=as_of, wave_id=args.wave_id)
    except ValueError as exc:
        print(f"error: {exc}")
        return 2

    report = _load_json(args.report)
    actual_unmapped = int(report.get("unmapped_non_canonical") or 0)
    actual_dupes = int(report.get("duplicate_capability_count") or 0)

    checks = {
        "unmapped_non_canonical": {
            "actual": actual_unmapped,
            "max_allowed": int(wave.max_unmapped_non_canonical),
            "ok": actual_unmapped <= wave.max_unmapped_non_canonical,
        },
        "duplicate_capability_count": {
            "actual": actual_dupes,
            "max_allowed": int(wave.max_duplicate_capability_count),
            "ok": actual_dupes <= wave.max_duplicate_capability_count,
        },
    }
    ok = all(bool(v["ok"]) for v in checks.values())

    fail_reasons: list[str] = []
    if not checks["unmapped_non_canonical"]["ok"]:
        fail_reasons.append(
            "unmapped_non_canonical exceeds wave threshold"
        )
    if not checks["duplicate_capability_count"]["ok"]:
        fail_reasons.append(
            "duplicate_capability_count exceeds wave threshold"
        )

    payload = {
        "schemaName": "CapabilityRatchetStatus",
        "schemaVersion": "1.0.0",
        "generatedUtc": datetime.now(timezone.utc).isoformat(),
        "asOfDate": as_of.isoformat(),
        "wave": {
            "waveId": wave.wave_id,
            "owner": wave.owner,
            "targetDate": wave.target_date.isoformat(),
            "maxUnmappedNonCanonical": int(wave.max_unmapped_non_canonical),
            "maxDuplicateCapabilityCount": int(wave.max_duplicate_capability_count),
        },
        "checks": checks,
        "ok": bool(ok),
        "failReasons": fail_reasons,
        "sourceReport": str(args.report),
        "sourceSchedule": str(args.schedule),
    }

    out = args.json_out if args.json_out.is_absolute() else (Path.cwd() / args.json_out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    print("capability-ratchet-evaluate")
    print(f"wave_id: {wave.wave_id}")
    print(f"as_of_date: {as_of.isoformat()}")
    print(f"unmapped_non_canonical: {actual_unmapped}/{wave.max_unmapped_non_canonical}")
    print(f"duplicate_capability_count: {actual_dupes}/{wave.max_duplicate_capability_count}")
    print(f"status: {'ok' if ok else 'failed'}")
    print(f"wrote: {out}")

    if ok or args.report_only:
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
