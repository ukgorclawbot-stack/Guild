#!/usr/bin/env python3
"""Scheduled incident pattern detection job for Lane C runtime convergence."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from uaf.pattern_detector import PatternDetector
from uaf.work_packet_event_emitter import WorkPacketEventEmitter


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_timestamp(value: str) -> datetime | None:
    text = (value or "").strip()
    if not text:
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None


def _event_to_dict(event: Any) -> dict[str, Any]:
    if hasattr(event, "to_dict"):
        return event.to_dict()
    if isinstance(event, dict):
        return event
    payload = asdict(event)
    event_type = payload.get("event_type")
    source_system = payload.get("source_system")
    if hasattr(event_type, "value"):
        payload["event_type"] = event_type.value
    if hasattr(source_system, "value"):
        payload["source_system"] = source_system.value
    return payload


def collect_events_from_emitter() -> list[dict[str, Any]]:
    emitter = WorkPacketEventEmitter.get_instance()
    return [_event_to_dict(event) for event in emitter.get_events()]


def collect_events_from_file(path: Path) -> list[dict[str, Any]]:
    if not path.exists() or not path.is_file():
        return []

    text = path.read_text(encoding="utf-8").strip()
    if not text:
        return []

    if text.startswith("["):
        payload = json.loads(text)
        return [item for item in payload if isinstance(item, dict)]

    events: list[dict[str, Any]] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(item, dict):
            events.append(item)
    return events


def filter_events_by_window(
    events: list[dict[str, Any]],
    start_time: datetime,
    end_time: datetime,
) -> list[dict[str, Any]]:
    filtered: list[dict[str, Any]] = []
    for event in events:
        ts = _parse_timestamp(str(event.get("timestamp_utc") or ""))
        if ts is None:
            continue
        if start_time <= ts <= end_time:
            filtered.append(event)
    return filtered


def run_pattern_detection(
    *,
    window_minutes: int = 60,
    output_dir: Path = Path("pattern_detection_output"),
    critical_threshold: float = 0.8,
    events_file: Path | None = None,
) -> dict[str, Any]:
    end_time = _utc_now()
    start_time = end_time - timedelta(minutes=max(1, int(window_minutes)))

    all_events = collect_events_from_emitter()
    if events_file is not None:
        all_events.extend(collect_events_from_file(events_file))

    window_events = filter_events_by_window(all_events, start_time, end_time)

    detector = PatternDetector()
    patterns = detector.extract_patterns(window_events)

    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = end_time.strftime("%Y%m%d_%H%M%S")
    output_path = output_dir / f"patterns_{stamp}.json"

    payload = {
        "schemaName": "PatternDetectionJobResult",
        "schemaVersion": "1.0.0",
        "generatedUtc": end_time.isoformat().replace("+00:00", "Z"),
        "window": {
            "startUtc": start_time.isoformat().replace("+00:00", "Z"),
            "endUtc": end_time.isoformat().replace("+00:00", "Z"),
            "windowMinutes": int(window_minutes),
        },
        "input": {
            "eventsTotal": len(all_events),
            "eventsInWindow": len(window_events),
            "eventsFile": str(events_file) if events_file else None,
        },
        "patterns": [pattern.to_dict() for pattern in patterns],
    }

    output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    critical_patterns = [p for p in patterns if p.severity_score >= float(critical_threshold)]
    if critical_patterns:
        alert_path = output_dir / f"critical_alert_{stamp}.json"
        alert_payload = {
            "generatedUtc": end_time.isoformat().replace("+00:00", "Z"),
            "criticalThreshold": float(critical_threshold),
            "criticalCount": len(critical_patterns),
            "patterns": [p.to_dict() for p in critical_patterns],
        }
        alert_path.write_text(json.dumps(alert_payload, indent=2), encoding="utf-8")

    return {
        "outputPath": str(output_path),
        "eventsTotal": len(all_events),
        "eventsInWindow": len(window_events),
        "patternCount": len(patterns),
        "criticalCount": len(critical_patterns),
    }


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run scheduled pattern detection")
    parser.add_argument(
        "--window-minutes",
        type=int,
        default=60,
        help="Rolling event window in minutes (default: 60)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("pattern_detection_output"),
        help="Output directory for pattern snapshots",
    )
    parser.add_argument(
        "--critical-threshold",
        type=float,
        default=0.8,
        help="Severity threshold for critical alert output",
    )
    parser.add_argument(
        "--events-file",
        type=Path,
        default=None,
        help="Optional JSON/JSONL event source file",
    )
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    result = run_pattern_detection(
        window_minutes=args.window_minutes,
        output_dir=args.output_dir,
        critical_threshold=args.critical_threshold,
        events_file=args.events_file,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
