import argparse
import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List

from core.integrations.maelstrom_ipc import MaelstromIpcClient


def _parse_timestamp(value: str | None) -> datetime:
    if not value:
        return datetime.min
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return datetime.min


def _iter_event_files(paths: List[str]) -> Iterable[Path]:
    for raw in paths:
        path = Path(raw)
        if path.is_file():
            yield path
        elif path.is_dir():
            yield from sorted(path.glob("*.jsonl"))


def _load_events(paths: List[str], session_id: str | None) -> List[Dict[str, Any]]:
    events: List[Dict[str, Any]] = []
    for file_path in _iter_event_files(paths):
        for line in file_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if event.get("schema") != "MerlinSessionEvent":
                continue
            if session_id and event.get("session_id") != session_id:
                continue
            events.append(event)
    events.sort(key=lambda item: _parse_timestamp(item.get("timestamp")))
    return events


def _write_dataset(events: List[Dict[str, Any]], output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        for event in events:
            handle.write(json.dumps(event, ensure_ascii=True) + "\n")


def _write_summary(events: List[Dict[str, Any]], output: Path | None) -> None:
    summary = {
        "count": len(events),
        "event_types": dict(Counter(event.get("event_type") for event in events)),
    }
    payload = json.dumps(summary, indent=2, ensure_ascii=True)
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(payload, encoding="utf-8")
    else:
        print(payload)


def _emit_ipc(events: List[Dict[str, Any]], ipc_root: str) -> None:
    client = MaelstromIpcClient(ipc_root)
    for event in events:
        client.send_event_envelope(
            event_type="merlin.session_event",
            payload=event,
            correlation_id=event.get("session_id"),
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build Merlin session dataset from event logs"
    )
    parser.add_argument(
        "--events-dir",
        action="append",
        required=True,
        help="Event log directory or file",
    )
    parser.add_argument(
        "--output", default="artifacts/merlin/datasets/merlin_events.jsonl"
    )
    parser.add_argument(
        "--summary", default=None, help="Optional summary JSON output path"
    )
    parser.add_argument(
        "--session-id", default=None, help="Filter to a specific session id"
    )
    parser.add_argument(
        "--emit-ipc", action="store_true", help="Emit events to Maelstrom IPC"
    )
    parser.add_argument(
        "--ipc-root", default="artifacts/ipc", help="IPC root for Maelstrom events"
    )
    args = parser.parse_args()

    events = _load_events(args.events_dir, args.session_id)
    if not events:
        print("No MerlinSessionEvent entries found.")
        return

    output_path = Path(args.output)
    _write_dataset(events, output_path)
    _write_summary(events, Path(args.summary) if args.summary else None)

    if args.emit_ipc:
        _emit_ipc(events, args.ipc_root)


if __name__ == "__main__":
    main()
