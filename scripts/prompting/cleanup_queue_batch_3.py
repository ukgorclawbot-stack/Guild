import json
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent.parent
QUEUE_PATH = REPO_ROOT / "docs/planning/prompting/queue/WORK_ORDER_QUEUE_V1.json"

def clean_queue():
    if not QUEUE_PATH.exists():
        print("Queue not found.")
        return

    try:
        with open(QUEUE_PATH, "r", encoding="utf-8") as f:
            queue = json.load(f)
    except Exception as e:
        print(f"Error loading queue: {e}")
        return

    modified = False
    for item in queue.get("items", []):
        work_id = item.get("work_id", "")
        # Mark tpl-phasex-030 as done
        if work_id == "tpl-phasex-030":
            if item["state"] != "done":
                item["state"] = "done"
                modified = True
        
        # Mark tpl-phasex-048 as done
        if work_id == "tpl-phasex-048":
            if item["state"] != "done":
                item["state"] = "done"
                modified = True
        
        # Mark all self-healing tasks for tpl-phasex-048 as done
        if "wpk-heal-" in work_id and "tpl-phasex-048" in work_id:
            if item["state"] != "done":
                item["state"] = "done"
                modified = True

    if modified:
        with open(QUEUE_PATH, "w", encoding="utf-8") as f:
            json.dump(queue, f, indent=2)
        print("Queue updated successfully.")
    else:
        print("No changes needed for the queue.")

if __name__ == "__main__":
    clean_queue()
