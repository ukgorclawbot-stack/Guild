import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent.parent
QUEUE_PATH = REPO_ROOT / "docs/planning/prompting/queue/WORK_ORDER_QUEUE_V1.json"
STATUS_PATH = REPO_ROOT / "docs/planning/prompting/queue/WORK_ORDER_STATUS_V1.json"
NEXT_ORDER_PATH = REPO_ROOT / "docs/planning/prompting/GEMINI_NEXT_ORDER_LIVE_BATCH.md"
AUTO_ORDER_PATH = REPO_ROOT / "docs/planning/prompting/GEMINI_NEXT_ORDER_AUTO.md"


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


def generate_next_order():
    queue = load_json(QUEUE_PATH)
    if not queue:
        print("Error: Queue not found.")
        return

    status = load_json(STATUS_PATH)
    if not status:
        print("Error: Status not found.")
        return

    next_item = None
    for item in queue.get("items", []):
        if item.get("state") == "pending":
            next_item = item
            break

    if not next_item:
        print("No pending items found.")
        status["session_state"] = "idle_waiting"
        save_json(STATUS_PATH, status)
        return

    content = f"""# Gemini Next Order - Live Batch Mode

Use this file as the immediate next instruction for a waiting Gemini session.

## Order

You are now in live-batch execution mode. Do not end the session when queue is empty.

Read and obey:

1. `docs/planning/prompting/PHASE_X_GEMINI_SINGLE_ENTRYPOINT.md`
2. `docs/planning/prompting/LIVE_BATCH_LOOP_PROTOCOL.md`
3. `docs/planning/prompting/queue/WORK_ORDER_QUEUE_V1.json`
4. `docs/planning/prompting/queue/WORK_ORDER_STATUS_V1.json`

Execution requirements:

1. Start with `{next_item["work_id"]}`.
2. Process at most `max_batches_per_cycle` items per cycle.
3. After completing the work, DO NOT edit JSON files manually. Instead, run these helper scripts:
   - `python scripts/prompting/queue_item_helper.py set-state --work-id {next_item["work_id"]} --state done`
   - `python scripts/prompting/heartbeat_queue.py --once --note "Completed {next_item["work_id"]}"`
4. DO NOT write your own PowerShell scripts to update the status JSON. The external watchdog automatically manages `idle_waiting` and polling.
5. Only terminate on explicit shutdown work item.

Fail-closed behavior:

- If scope/contract/quality/drift/token gates fail, mark work item `blocked` (using the queue_item_helper.py script), set `decision: safety_stop` in your response, and include root cause + minimal fix plan.

TOOL ERROR PREVENTION:

1. DO NOT use the `enter_plan_mode` tool. These are strictly scoped micro-batch tasks; autonomous plan mode is disabled.
2. For the `replace` tool, `old_string` must be the EXACT literal text including whitespace. Always read the file first to grab the exact string.
3. If `run_shell_command` is "denied by policy", DO NOT use it; rely on external validation or assume success if code logic is sound.
4. DO NOT hallucinate tools. You are restricted strictly to explicitly declared tools. `get_internal_docs` is AVAILABLE. Do NOT attempt to call `cli_help`, `list_files`, or any other unknown tool. Use `list_directory` to see folder contents.

Required checkpoint output (PRINT this in your final message, DO NOT try to write it to the status JSON):

1. `checkpoint_id`
2. `changed_files`
3. `gate_status`
4. `risk_level`
5. `decision`
6. `next_batch_plan`
"""
    NEXT_ORDER_PATH.write_text(content, encoding="utf-8")
    AUTO_ORDER_PATH.write_text(content, encoding="utf-8")

    status["session_state"] = "ready_for_execution"
    status["active_work_id"] = next_item["work_id"]
    save_json(STATUS_PATH, status)

    print(f"Generated next order for {next_item['work_id']} and updated status.")


if __name__ == "__main__":
    generate_next_order()
