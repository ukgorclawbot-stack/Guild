from __future__ import annotations

import argparse
import datetime as dt
import json
import shlex
import subprocess
import sys
import time
from pathlib import Path
from typing import Any


def _now_utc_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _heartbeat_path(repo_root: Path, slot: int) -> Path:
    return (
        repo_root
        / ".opencode"
        / "runs"
        / "scheduler"
        / "supervisor"
        / f"slot-{int(slot)}.json"
    )


def _launch_scheduler(
    repo_root: Path,
    python_exe: str,
    slot: int,
    passthrough: list[str],
) -> int:
    cmd = [
        python_exe,
        str(repo_root / "scripts" / "guild_idle_scheduler.py"),
        "--repo-root",
        str(repo_root),
        "--slot",
        str(int(slot)),
        *passthrough,
    ]
    proc = subprocess.Popen(cmd, cwd=str(repo_root))
    return int(proc.wait())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Crash-restart supervisor for guild_idle_scheduler.py",
    )
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--python", default=sys.executable)
    parser.add_argument("--slot", type=int, default=1)
    parser.add_argument("--max-restarts", type=int, default=0)
    parser.add_argument("--restart-backoff-sec", type=int, default=15)
    parser.add_argument(
        "--passthrough",
        default="",
        help="Quoted args passed to guild_idle_scheduler.py",
    )
    args = parser.parse_args(argv)

    repo_root = Path(args.repo_root).resolve()
    restart_count = 0
    backoff = max(1, int(args.restart_backoff_sec))
    max_restarts = int(args.max_restarts)
    passthrough = shlex.split(str(args.passthrough), posix=(sys.platform != "win32"))

    hb = _heartbeat_path(repo_root, int(args.slot))

    while True:
        _write_json(
            hb,
            {
                "slot": int(args.slot),
                "status": "scheduler_starting",
                "restart_count": int(restart_count),
                "ts_utc": _now_utc_iso(),
            },
        )

        rc = _launch_scheduler(
            repo_root=repo_root,
            python_exe=str(args.python),
            slot=int(args.slot),
            passthrough=passthrough,
        )

        if rc == 0:
            _write_json(
                hb,
                {
                    "slot": int(args.slot),
                    "status": "scheduler_exited_clean",
                    "restart_count": int(restart_count),
                    "exit_code": int(rc),
                    "ts_utc": _now_utc_iso(),
                },
            )
            return 0

        restart_count += 1
        _write_json(
            hb,
            {
                "slot": int(args.slot),
                "status": "scheduler_crashed_restarting",
                "restart_count": int(restart_count),
                "exit_code": int(rc),
                "backoff_sec": int(backoff),
                "ts_utc": _now_utc_iso(),
            },
        )

        if max_restarts > 0 and restart_count >= max_restarts:
            _write_json(
                hb,
                {
                    "slot": int(args.slot),
                    "status": "max_restarts_exceeded",
                    "restart_count": int(restart_count),
                    "exit_code": int(rc),
                    "ts_utc": _now_utc_iso(),
                },
            )
            return rc

        time.sleep(backoff)


if __name__ == "__main__":
    raise SystemExit(main())
