import json
import sys
from pathlib import Path
from collections import defaultdict

REPO_ROOT = Path(__file__).parent.parent.parent
QUEUE_PATH = REPO_ROOT / "docs/planning/prompting/queue/WORK_ORDER_QUEUE_V1.json"
ARCHIVE_PATH = REPO_ROOT / "docs/planning/prompting/queue/ARCHIVE_DONE_V1.json"

def load_json(path: Path):
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return None

def show_progress():
    queue = load_json(QUEUE_PATH)
    archive = load_json(ARCHIVE_PATH)

    items = []
    if queue: items.extend(queue.get("items", []))
    if archive: items.extend(archive.get("items", []))

    if not items:
        print("No work items found.")
        return

    # Lane -> Status -> Count
    stats = defaultdict(lambda: defaultdict(int))
    
    for item in items:
        lane = item.get("lane", "Unknown")
        state = item.get("state", "pending")
        stats[lane][state] += 1

    print("=" * 60)
    print(f"{'LANE':<10} | {'DONE':<10} | {'PENDING':<10} | {'TOTAL':<10} | {'PROGRESS':<10}")
    print("-" * 60)

    all_done = 0
    all_total = 0

    for lane in sorted(stats.keys()):
        done = stats[lane]["done"]
        pending = stats[lane]["pending"] + stats[lane]["in_progress"]
        blocked = stats[lane]["blocked"]
        total = sum(stats[lane].values())
        
        rate = (done / total * 100) if total > 0 else 0
        print(f"{lane:<10} | {done:<10} | {pending:<10} | {total:<10} | {rate:>8.1f}%")
        
        all_done += done
        all_total += total

    print("-" * 60)
    overall_rate = (all_done / all_total * 100) if all_total > 0 else 0
    print(f"{'OVERALL':<10} | {all_done:<10} | {'':<10} | {all_total:<10} | {overall_rate:>8.1f}%")
    print("=" * 60)

if __name__ == "__main__":
    show_progress()
