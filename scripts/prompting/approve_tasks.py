import json
import argparse
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent.parent
BACKLOG_PATH = REPO_ROOT / "docs/planning/prompting/queue/BACKLOG_POOL_V1.json"

def approve_tasks(task_ids=None, all_pending=False):
    print("Running Task Approval Gate...")
    
    if not BACKLOG_PATH.exists():
        print("Backlog pool not found.")
        return

    try:
        with open(BACKLOG_PATH, "r", encoding="utf-8") as f:
            backlog = json.load(f)
    except Exception as e:
        print(f"Error loading backlog: {e}")
        return

    modified = False
    for item in backlog.get("items", []):
        if all_pending or (task_ids and item.get("template_id") in task_ids):
            if item.get("state") == "pending_approval":
                print(f"Approving task: {item.get('template_id')}")
                item["state"] = "approved"
                modified = True

    if modified:
        with open(BACKLOG_PATH, "w", encoding="utf-8") as f:
            json.dump(backlog, f, indent=2)
        print("Backlog updated.")
    else:
        print("No tasks approved.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ids", nargs="+", help="Task IDs to approve")
    parser.add_argument("--all", action="store_true", help="Approve all pending tasks")
    args = parser.parse_args()
    approve_tasks(args.ids, args.all)
