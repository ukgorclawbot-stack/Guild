import json
import argparse
import subprocess
import time
import sys
from pathlib import Path
from datetime import datetime

REPO_ROOT = Path(__file__).parent.parent.parent
QUEUE_PATH = REPO_ROOT / "docs/planning/prompting/queue/WORK_ORDER_QUEUE_V1.json"
STATUS_PATH = REPO_ROOT / "docs/planning/prompting/queue/WORK_ORDER_STATUS_V1.json"
LOG_PATH = REPO_ROOT / "docs/planning/prompting/queue/SESSION_LOG.md"


def load_json(path: Path):
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return None


def save_json(path: Path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def append_log(message: str):
    timestamp = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(f"{timestamp} {message}\n")


def emit_orchestration_records(item, success, error_msg=""):
    work_id = item["work_id"]
    timestamp = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")

    # Work Packet Record
    wpk_record = {
        "schema_version": 1,
        "work_packet_id": work_id,
        "objective": item["objective"],
        "lane": item["lane"],
        "emitted_utc": timestamp,
        "status": "completed" if success else "failed",
    }
    wpk_path = (
        REPO_ROOT
        / ".opencode/runs/orchestration/records/work-packet"
        / f"{work_id}.json"
    )
    wpk_path.parent.mkdir(parents=True, exist_ok=True)
    save_json(wpk_path, wpk_record)

    # Outcome Record
    outcome_id = f"out-{work_id}-{datetime.utcnow().strftime('%H%M%S')}"
    outcome_record = {
        "schema_version": 1,
        "outcome_id": outcome_id,
        "work_packet_id": work_id,
        "status": "success" if success else "failure",
        "emitted_utc": timestamp,
        "details": f"Processed via prompt-ops live batch cycle. {error_msg}".strip(),
    }
    outcome_path = (
        REPO_ROOT
        / ".opencode/runs/orchestration/records/outcome"
        / f"{outcome_id}.json"
    )
    outcome_path.parent.mkdir(parents=True, exist_ok=True)
    save_json(outcome_path, outcome_record)

    append_log(f"Emitted orchestration records for {work_id}")


def run_queue_cycle(once=False):
    queue = load_json(QUEUE_PATH)
    if not queue:
        print(f"Error: Queue not found or invalid at {QUEUE_PATH}")
        return

    status = load_json(STATUS_PATH) or {
        "schema_version": 1,
        "queue_id": queue["queue_id"],
        "session_state": "idle_waiting",
        "last_heartbeat_utc": "",
        "last_result": {},
    }

    max_batches = queue.get("max_batches_per_cycle", 1)
    processed_count = 0

    append_log(f"Starting queue cycle (max_batches={max_batches})")
    status["session_state"] = "running"
    status["last_heartbeat_utc"] = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
    save_json(STATUS_PATH, status)

    for item in queue.get("items", []):
        if item.get("state") == "pending":
            if processed_count >= max_batches:
                break

            work_id = item["work_id"]
            append_log(f"Processing {work_id}: {item['objective']}")
            item["state"] = "in_progress"
            status["active_work_id"] = work_id
            save_json(QUEUE_PATH, queue)
            save_json(STATUS_PATH, status)

            # Validation
            success = True
            error_msg = ""
            for cmd in item.get("validation_commands", []):
                append_log(f"Running validation: {cmd}")
                try:
                    subprocess.run(
                        cmd, shell=True, check=True, capture_output=True, text=True
                    )
                except subprocess.CalledProcessError as e:
                    error_msg = f"Command '{cmd}' failed: {e.stderr or str(e)}"
                    append_log(f"Validation FAILED for {work_id}: {error_msg}")
                    item["state"] = "blocked"
                    status["last_result"] = {
                        "decision": "safety_stop",
                        "notes": f"{work_id} blocked: {error_msg}",
                    }
                    success = False
                    
                    # SELF-HEALING: Create a healing task
                    heal_id = f"wpk-heal-{work_id}-{datetime.utcnow().strftime('%H%M%S')}"
                    heal_task = {
                        "work_id": heal_id,
                        "state": "pending",
                        "priority": "high",
                        "lane": item.get("lane", "D"),
                        "objective": f"FIX ERROR in {work_id}: {error_msg}",
                        "file_scope": item.get("file_scope", []),
                        "validation_commands": item.get("validation_commands", []),
                        "notes": f"Auto-generated self-healing task for {work_id}."
                    }
                    queue["items"].append(heal_task)
                    append_log(f"Self-healing task created: {heal_id}")
                    break

            if success:
                item["state"] = "done"
                append_log(f"Successfully completed {work_id}")

            # Emit orchestration records
            emit_orchestration_records(item, success, error_msg)

            processed_count += 1
            save_json(QUEUE_PATH, queue)

    # Update final status
    has_pending = any(i["state"] == "pending" for i in queue["items"])
    status["session_state"] = (
        "idle_waiting" if not has_pending else "ready_for_execution"
    )
    status["active_work_id"] = None
    status["last_heartbeat_utc"] = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
    if status.get("last_result", {}).get("decision") != "safety_stop":
        status["last_result"] = {
            "decision": "continue",
            "notes": f"Processed {processed_count} items.",
        }
    save_json(STATUS_PATH, status)
    append_log(f"Cycle complete. Processed {processed_count} items.")

    # Trigger Omni Achievements Sync if items were processed
    if processed_count > 0:
        append_log("Triggering Omni Achievements sync...")
        sync_script = REPO_ROOT / "scripts/governance/sync_omni_achievements.py"
        if sync_script.exists():
            subprocess.run([sys.executable, str(sync_script)], capture_output=True)
            append_log("Omni Achievements sync complete.")


def main():
    parser = argparse.ArgumentParser(
        description="Run the Gemini Work Order Queue cycle."
    )
    parser.add_argument(
        "--once", action="store_true", help="Run only one cycle and exit."
    )
    parser.add_argument(
        "--live", action="store_true", help="Run continuously and poll queue interval."
    )
    args = parser.parse_args()

    if args.live and not args.once:
        while True:
            run_queue_cycle(once=True)
            queue = load_json(QUEUE_PATH) or {}
            interval = queue.get("poll_interval_sec", 45)
            time.sleep(max(5, int(interval)))
    else:
        run_queue_cycle(once=args.once)


if __name__ == "__main__":
    main()
