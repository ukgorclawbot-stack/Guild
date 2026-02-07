import argparse
import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Set


def _event_path(ipc_root: str, channel: str, box: str) -> Path:
    return Path(ipc_root) / channel / box


def _summarize_event(event: Dict[str, Any]) -> str:
    schema = event.get("schemaName") or event.get("schema")
    if schema == "EventEnvelope":
        emitted = event.get("emittedUtc") or event.get("timestamp") or "-"
        event_type = event.get("eventType") or "-"
        correlation = event.get("correlationId") or event.get("traceId") or "-"
        source = event.get("source") if isinstance(event.get("source"), dict) else {}
        source_label = f"{source.get('service', '-')}/{source.get('component', '-')}"
        payload = event.get("payload") if isinstance(event.get("payload"), dict) else {}
        payload_type = (
            payload.get("event_type")
            or payload.get("eventType")
            or payload.get("schemaName")
            or "-"
        )
        session_id = (
            payload.get("session_id") or payload.get("sessionId") or correlation
        )
        return (
            f"[{emitted}] {event_type} session={session_id} "
            f"payload={payload_type} source={source_label}"
        )
    return json.dumps(event, ensure_ascii=True)


def _list_json_files(path: Path) -> List[Path]:
    if not path.exists():
        return []
    return sorted(path.glob("*.json"), key=lambda p: p.stat().st_mtime)


def main() -> None:
    parser = argparse.ArgumentParser(description="Tail Maelstrom IPC output files")
    parser.add_argument("--ipc-root", default="artifacts/ipc")
    parser.add_argument("--channel", default="events")
    parser.add_argument("--box", default="inbox")
    parser.add_argument("--poll-sec", type=float, default=1.0)
    parser.add_argument(
        "--from-start", action="store_true", help="Print existing files"
    )
    parser.add_argument("--once", action="store_true", help="Process once and exit")
    parser.add_argument("--raw", action="store_true", help="Print raw JSON")
    parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON")
    args = parser.parse_args()

    path = _event_path(args.ipc_root, args.channel, args.box)
    path.mkdir(parents=True, exist_ok=True)

    seen: Set[str] = set()
    if not args.from_start:
        for file_path in _list_json_files(path):
            seen.add(str(file_path))

    while True:
        files = _list_json_files(path)
        for file_path in files:
            key = str(file_path)
            if key in seen:
                continue
            seen.add(key)
            try:
                payload = json.loads(file_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            if args.raw:
                print(json.dumps(payload, ensure_ascii=True))
            elif args.pretty:
                print(json.dumps(payload, indent=2, ensure_ascii=True))
            else:
                print(_summarize_event(payload))
        if args.once:
            break
        time.sleep(max(0.1, args.poll_sec))


if __name__ == "__main__":
    main()
