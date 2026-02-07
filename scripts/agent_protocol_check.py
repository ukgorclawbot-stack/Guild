#!/usr/bin/env python3
"""Record agent protocol acknowledgements for guild tasks."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


def _root_dir() -> Path:
    return Path(__file__).resolve().parents[1]


def _append_line(path: Path, line: str) -> None:
    prefix = ""
    if path.exists():
        with path.open("rb") as handle:
            handle.seek(0, 2)
            if handle.tell() > 0:
                handle.seek(-1, 2)
                if handle.read(1) != b"\n":
                    prefix = "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(f"{prefix}{line}\n")


def write_ack(agent: str, lane: str, task: str) -> tuple[Path, str]:
    timestamp = datetime.now(timezone.utc).isoformat()
    payload = {
        "agent": agent,
        "lane": lane,
        "task": task,
        "time": timestamp,
    }
    out_dir = _root_dir() / "artifacts" / "guild" / "agent_protocol"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{agent}.json"
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return out_path, timestamp


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Record agent protocol acknowledgement."
    )
    parser.add_argument("--agent", required=True, help="Agent identifier")
    parser.add_argument("--lane", required=True, help="Lane name")
    parser.add_argument("--task", required=True, help="Task identifier")
    parser.add_argument(
        "--append-checkin",
        action="store_true",
        help="Append a protocol ack line to guild/AGENT_CHECKINS.md",
    )
    args = parser.parse_args()

    out_path, timestamp = write_ack(args.agent, args.lane, args.task)
    print(f"Protocol acknowledgement written: {out_path}")

    if args.append_checkin:
        checkin_path = _root_dir() / "guild" / "AGENT_CHECKINS.md"
        line = (
            f"- Protocol Ack: agent={args.agent} lane={args.lane} "
            f"task={args.task} time={timestamp}"
        )
        _append_line(checkin_path, line)
        print(f"Check-in appended: {checkin_path}")


if __name__ == "__main__":
    main()
