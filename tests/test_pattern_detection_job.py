"""Tests for scheduled pattern detection job."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from scripts.pattern_detection_job import (
    collect_events_from_file,
    filter_events_by_window,
    run_pattern_detection,
)


def _z(dt: datetime) -> str:
    return dt.isoformat().replace("+00:00", "Z")


def test_collect_events_from_file_supports_json_array(tmp_path: Path) -> None:
    events_file = tmp_path / "events.json"
    payload = [
        {"event_id": "evt-1", "timestamp_utc": "2026-03-08T10:00:00Z"},
        {"event_id": "evt-2", "timestamp_utc": "2026-03-08T10:01:00Z"},
    ]
    events_file.write_text(json.dumps(payload), encoding="utf-8")

    events = collect_events_from_file(events_file)

    assert len(events) == 2
    assert events[0]["event_id"] == "evt-1"


def test_collect_events_from_file_supports_jsonl(tmp_path: Path) -> None:
    events_file = tmp_path / "events.jsonl"
    events_file.write_text(
        "\n".join(
            [
                json.dumps({"event_id": "evt-1", "timestamp_utc": "2026-03-08T10:00:00Z"}),
                "not-json",
                json.dumps({"event_id": "evt-2", "timestamp_utc": "2026-03-08T10:01:00Z"}),
            ]
        ),
        encoding="utf-8",
    )

    events = collect_events_from_file(events_file)

    assert len(events) == 2
    assert events[1]["event_id"] == "evt-2"


def test_filter_events_by_window_keeps_only_window_matches() -> None:
    now = datetime.now(timezone.utc)
    start = now - timedelta(minutes=10)
    end = now
    events = [
        {"event_id": "evt-old", "timestamp_utc": _z(now - timedelta(minutes=30))},
        {"event_id": "evt-mid", "timestamp_utc": _z(now - timedelta(minutes=5))},
        {"event_id": "evt-new", "timestamp_utc": _z(now + timedelta(minutes=1))},
    ]

    filtered = filter_events_by_window(events, start, end)

    assert [event["event_id"] for event in filtered] == ["evt-mid"]


def test_run_pattern_detection_writes_output_and_alert(tmp_path: Path) -> None:
    now = datetime.now(timezone.utc)
    events = []
    for i in range(20):
        events.append(
            {
                "event_id": f"evt-pass-{i}",
                "work_packet_id": "wpk-job",
                "event_type": "gate_passed",
                "timestamp_utc": _z(now - timedelta(minutes=5, seconds=i)),
                "execution_time_ms": 200.0,
            }
        )
    for i in range(20, 100):
        events.append(
            {
                "event_id": f"evt-fail-{i}",
                "work_packet_id": "wpk-job",
                "event_type": "gate_failed",
                "timestamp_utc": _z(now - timedelta(minutes=5, seconds=i)),
                "execution_time_ms": 1000.0,
                "error_message": "timeout exceeded",
            }
        )

    events_file = tmp_path / "events.json"
    events_file.write_text(json.dumps(events), encoding="utf-8")

    result = run_pattern_detection(
        window_minutes=60,
        output_dir=tmp_path / "out",
        critical_threshold=0.2,
        events_file=events_file,
    )

    assert result["eventsTotal"] >= 100
    assert result["eventsInWindow"] >= 100
    assert result["patternCount"] >= 1
    assert result["criticalCount"] >= 1

    output_file = Path(result["outputPath"])
    assert output_file.exists()

    snapshot = json.loads(output_file.read_text(encoding="utf-8"))
    assert snapshot["schemaName"] == "PatternDetectionJobResult"
    assert len(snapshot["patterns"]) >= 1

    alert_files = list((tmp_path / "out").glob("critical_alert_*.json"))
    assert len(alert_files) == 1
