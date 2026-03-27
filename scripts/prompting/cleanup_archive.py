import json
import sys
from pathlib import Path
from datetime import datetime, timezone, timedelta

REPO_ROOT = Path(__file__).parent.parent.parent
ARCHIVE_PATH = REPO_ROOT / "docs/planning/prompting/queue/ARCHIVE_DONE_V1.json"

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

def cleanup_archive(days=30):
    archive = load_json(ARCHIVE_PATH)
    if not archive:
        print("Archive not found.")
        return True

    now = datetime.now(timezone.utc)
    threshold = now - timedelta(days=days)
    
    initial_count = len(archive.get("items", []))
    
    # We don't have a per-item 'done_at' timestamp yet in the archive items, 
    # but we can add one in archive_done_items.py.
    # For now, we'll just keep everything since we don't know when they were done,
    # or we can look for a timestamp in the item if we add it.
    
    # Let's improve archive_done_items.py first to add 'archived_at'.
    # But for this script, we'll just implement the logic.
    
    new_items = []
    for item in archive.get("items", []):
        archived_at_str = item.get("archived_at")
        if archived_at_str:
            archived_at = datetime.fromisoformat(archived_at_str.replace('Z', '+00:00'))
            if archived_at > threshold:
                new_items.append(item)
        else:
            # If no timestamp, keep it for now but we should really have one.
            new_items.append(item)

    archive["items"] = new_items
    archive["updated_utc"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    save_json(ARCHIVE_PATH, archive)
    
    removed = initial_count - len(new_items)
    print(f"Removed {removed} old items from archive.")
    return True

if __name__ == "__main__":
    cleanup_archive()
