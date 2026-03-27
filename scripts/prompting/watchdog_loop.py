import argparse
import subprocess
import sys
import time
import json
from datetime import datetime, timezone
from pathlib import Path


REPO_ROOT = Path(__file__).parent.parent.parent
LOG_PATH = REPO_ROOT / "docs/planning/prompting/queue/SESSION_LOG.md"


def append_log(message: str) -> None:
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(LOG_PATH, "a", encoding="utf-8") as handle:
        handle.write(f"{stamp} {message}\n")


def run_step(args: list[str], label: str) -> tuple[bool, str]:
    cmd = [sys.executable, *args]
    result = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True)
    if result.returncode != 0:
        err = result.stderr.strip() if result.stderr else "Unknown error"
        append_log(f"WATCHDOG step failed: {label} rc={result.returncode}")
        if result.stderr:
            append_log(f"WATCHDOG stderr: {err}")
        return False, err
    append_log(f"WATCHDOG step ok: {label}")
    return True, ""


def create_heal_task(label: str, error_msg: str) -> None:
    queue_path = REPO_ROOT / "docs/planning/prompting/queue/WORK_ORDER_QUEUE_V1.json"
    if not queue_path.exists():
        return

    with open(queue_path, "r", encoding="utf-8") as f:
        queue = json.load(f)

    heal_id = f"wpk-heal-{label}-{int(time.time())}"
    heal_task = {
        "work_id": heal_id,
        "state": "pending",
        "priority": "high",
        "lane": "D",
        "objective": f"FIX WATCHDOG FAILURE in {label}: {error_msg}",
        "file_scope": ["scripts/prompting/**"],
        "validation_commands": [f"python scripts/prompting/validate_live_queue.py"],
        "notes": "Auto-generated self-healing task from watchdog_loop."
    }
    
    # Avoid duplicate heal tasks for the same label
    if any(heal_id in i.get("work_id", "") for i in queue.get("items", [])):
        return

    queue["items"].append(heal_task)
    with open(queue_path, "w", encoding="utf-8") as f:
        json.dump(queue, f, indent=2)
    append_log(f"Created self-healing task: {heal_id}")


def run_loop(min_pending: int, sleep_sec: int, max_cycles: int) -> int:
    append_log(
        f"WATCHDOG started (min_pending={min_pending}, sleep_sec={sleep_sec}, max_cycles={max_cycles})"
    )

    cycle = 0
    while True:
        cycle += 1
        append_log(f"WATCHDOG cycle {cycle} begin")

        steps = [
            (["scripts/prompting/archive_done_items.py"], "archive-done"),
            (["scripts/prompting/sync_back_to_guild.py"], "sync-back-guild"),
            (
                [
                    "scripts/prompting/autopopulate_queue.py",
                    "--target-pending",
                    str(min_pending),
                    "--max-add",
                    str(min_pending),
                ],
                "autopopulate",
            ),
            (
                ["scripts/prompting/refill_queue.py", "--min-pending", str(min_pending)],
                "refill",
            ),
            (["scripts/prompting/run_queue_cycle.py", "--once"], "queue-cycle"),
            (["scripts/prompting/validate_live_queue.py"], "validate-live-queue"),
            (["scripts/prompting/generate_next_order.py"], "next-order"),
        ]

        for args, label in steps:
            ok, err = run_step(args, label)
            if not ok:
                create_heal_task(label, err)

        append_log(f"WATCHDOG cycle {cycle} complete")

        if max_cycles > 0 and cycle >= max_cycles:
            append_log("WATCHDOG reached max cycles and is exiting")
            return 0

        time.sleep(max(5, sleep_sec))


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Prompt ops constant-progress watchdog"
    )
    parser.add_argument("--min-pending", type=int, default=4)
    parser.add_argument("--sleep-sec", type=int, default=20)
    parser.add_argument("--max-cycles", type=int, default=0)
    args = parser.parse_args()

    return run_loop(
        max(1, args.min_pending), max(5, args.sleep_sec), max(0, args.max_cycles)
    )


if __name__ == "__main__":
    raise SystemExit(main())
