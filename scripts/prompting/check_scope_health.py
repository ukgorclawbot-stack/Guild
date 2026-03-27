import json
import sys
from pathlib import Path
import glob

REPO_ROOT = Path(__file__).parent.parent.parent
QUEUE_PATH = REPO_ROOT / "docs/planning/prompting/queue/WORK_ORDER_QUEUE_V1.json"

def load_json(path: Path):
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return None

def check_scope_health():
    queue = load_json(QUEUE_PATH)
    if not queue:
        print("Queue not found.")
        return True

    healthy = True
    for item in queue.get("items", []):
        if item.get("state") == "pending":
            work_id = item["work_id"]
            file_scope = item.get("file_scope", [])
            for pattern in file_scope:
                # Ensure pattern is relative to repo root
                matches = glob.glob(str(REPO_ROOT / pattern), recursive=True)
                if not matches:
                    print(f"Health Check FAILED for {work_id}: Glob '{pattern}' matches 0 files.")
                    healthy = False
                else:
                    print(f"Health Check OK for {work_id}: Glob '{pattern}' matches {len(matches)} files.")

    return healthy

if __name__ == "__main__":
    if check_scope_health():
        print("All pending scopes are healthy.")
        sys.exit(0)
    else:
        sys.exit(1)
