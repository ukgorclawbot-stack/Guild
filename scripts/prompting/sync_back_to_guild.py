import json
import sys
from pathlib import Path
from datetime import datetime, timezone

REPO_ROOT = Path(__file__).parent.parent.parent
ARCHIVE_PATH = REPO_ROOT / "docs/planning/prompting/queue/ARCHIVE_DONE_V1.json"
# Placeholder for Guild canonical task path - in AAS this is usually tracked in core/managers/tasks or a specific json
GUILD_TASKS_PATH = REPO_ROOT / "core/data/guild_tasks.json" 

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

def sync_back():
    archive = load_json(ARCHIVE_PATH)
    if not archive:
        print("No archive found to sync.")
        return True

    # In a real AAS implementation, this would interact with the FCFS task manager.
    # For this foundation, we ensure outcomes are logged where the Guild can see them.
    
    sync_log_path = REPO_ROOT / "docs/planning/prompting/queue/GUILD_SYNC_LOG.jsonl"
    unsynced_items = [i for i in archive.get("items", []) if not i.get("guild_synced")]
    
    if not unsynced_items:
        print("All archived items already synced to Guild.")
        return True

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    
    with open(sync_log_path, "a", encoding="utf-8") as f:
        for item in unsynced_items:
            sync_record = {
                "work_id": item["work_id"],
                "outcome": "done",
                "synced_at": timestamp,
                "objective": item["objective"]
            }
            f.write(json.dumps(sync_record) + "\n")
            item["guild_synced"] = True

    save_json(ARCHIVE_PATH, archive)
    print(f"Synced {len(unsynced_items)} items back to Guild log.")
    return True

if __name__ == "__main__":
    if sync_back():
        sys.exit(0)
    else:
        sys.exit(1)
