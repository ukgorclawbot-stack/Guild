import json
import argparse
import sys
from pathlib import Path
from datetime import datetime, timezone

REPO_ROOT = Path(__file__).parent.parent.parent
QUEUE_PATH = REPO_ROOT / "docs/planning/prompting/queue/WORK_ORDER_QUEUE_V1.json"
BACKLOG_PATH = REPO_ROOT / "docs/planning/prompting/queue/BACKLOG_POOL_V1.json"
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
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(f"{timestamp} {message}\n")


def check_scope_collision(new_scope, existing_items):
    """Ensure no overlapping file scopes for concurrent pending items."""
    for item in existing_items:
        if item.get("state") == "pending":
            existing_scope = item.get("file_scope", [])
            for ns in new_scope:
                for es in existing_scope:
                    # Simple overlap check: if one is a prefix of the other (for globs)
                    if ns in es or es in ns:
                        return True
    return False


def refill(min_pending: int):
    queue = load_json(QUEUE_PATH)
    backlog = load_json(BACKLOG_PATH)

    if not queue or not backlog:
        print("Error: Queue or Backlog not found.")
        return False

    pending_items = [i for i in queue.get("items", []) if i.get("state") == "pending"]
    
    existing_template_refs = set()
    for queued in queue.get("items", []):
        template_ref = queued.get("template_ref")
        if template_ref:
            existing_template_refs.add(str(template_ref))
        work_id = str(queued.get("work_id", ""))
        if work_id.startswith("tpl-"):
            existing_template_refs.add(work_id.split("-refilled")[0])
            
    # Check archive for completed template IDs
    archive = load_json(REPO_ROOT / "docs/planning/prompting/queue/ARCHIVE_DONE_V1.json")
    archived_template_refs = set()
    if archive:
        for item in archive.get("items", []):
            ref = item.get("template_ref")
            if ref: archived_template_refs.add(ref)
            wid = item.get("work_id", "")
            if wid.startswith("tpl-"): archived_template_refs.add(wid.split("-refilled")[0])

    refill_count = min_pending - len(pending_items)

    if refill_count <= 0:
        print(
            f"Queue already has {len(pending_items)} pending items. No refill needed."
        )
        return True

    added_count = 0
    remaining_backlog = []

    for item in backlog.get("items", []):
        template_id = str(item.get("template_id", ""))
        allowed_state = item.get("state") in ["backlog", "active"]
        if added_count < refill_count and allowed_state:
            if template_id and (template_id in existing_template_refs or template_id in archived_template_refs):
                continue
            
            # COLLISION CHECK
            if check_scope_collision(item.get("file_scope", []), queue.get("items", [])):
                continue

            # Move to queue
            work_id = item.get(
                "template_id",
                f"wpk-refill-{datetime.now(timezone.utc).strftime('%H%M%S')}",
            )
            # Ensure unique work_id
            if any(i["work_id"] == work_id for i in queue["items"]):
                work_id = f"{work_id}-refilled"

            new_item = {
                "work_id": work_id,
                "state": "pending",
                "priority": item.get("priority", "medium"),
                "lane": item.get("lane", "A"),
                "objective": item.get("objective", "Refilled task"),
                "file_scope": item.get("file_scope", []),
                "validation_commands": item.get("validation_commands", []),
                "template_ref": template_id if template_id else work_id,
            }
            queue["items"].append(new_item)
            item["state"] = "active"
            added_count += 1
            if template_id:
                existing_template_refs.add(template_id)
            append_log(f"Refilled {work_id} from backlog pool.")

        remaining_backlog.append(item)

    if added_count > 0:
        queue["updated_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        backlog["updated_utc"] = datetime.now(timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
        save_json(QUEUE_PATH, queue)
        save_json(BACKLOG_PATH, backlog)
        print(f"Successfully refilled {added_count} items.")
    else:
        print("No items available in backlog to refill.")

    return True


def main():
    parser = argparse.ArgumentParser(
        description="Refill the Gemini Work Order Queue from the Backlog Pool."
    )
    parser.add_argument(
        "--min-pending",
        type=int,
        default=4,
        help="Minimum number of pending items to maintain.",
    )
    args = parser.parse_args()

    if refill(args.min_pending):
        sys.exit(0)
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()
