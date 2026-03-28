"""Simple queue client for local agent host."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Optional


def main() -> None:
    parser = argparse.ArgumentParser(description="Queue a command for local agent host")
    parser.add_argument("command")
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--task-id", default=None)
    parser.add_argument("--queue-dir", default=None)
    args = parser.parse_args()

    queue_dir = Path(
        args.queue_dir
        or os.getenv("AAS_LOCAL_AGENT_QUEUE_DIR", "artifacts/local_agent/queue")
    )
    queue_dir.mkdir(parents=True, exist_ok=True)
    task_id = args.task_id or f"task_{os.getpid()}"
    payload = {
        "task_id": task_id,
        "command": args.command,
        "timeout_sec": args.timeout,
    }
    path = queue_dir / f"{task_id}.json"
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(str(path))


if __name__ == "__main__":
    main()
