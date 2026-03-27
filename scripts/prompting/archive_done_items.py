import json
from datetime import datetime, timezone
from pathlib import Path


REPO_ROOT = Path(__file__).parent.parent.parent
QUEUE_PATH = REPO_ROOT / "docs/planning/prompting/queue/WORK_ORDER_QUEUE_V1.json"
ARCHIVE_PATH = REPO_ROOT / "docs/planning/prompting/queue/WORK_ORDER_ARCHIVE_V1.jsonl"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main() -> int:
    if not QUEUE_PATH.exists():
        print("Queue not found")
        return 1

    with open(QUEUE_PATH, "r", encoding="utf-8") as handle:
        queue = json.load(handle)

    keep = []
    archived = 0
    with open(ARCHIVE_PATH, "a", encoding="utf-8") as out:
        for item in queue.get("items", []):
            if item.get("state") == "done":
                record = {"archived_at_utc": utc_now(), "item": item}
                out.write(json.dumps(record, ensure_ascii=True) + "\n")
                archived += 1
            else:
                keep.append(item)

    queue["items"] = keep
    queue["updated_utc"] = utc_now()
    with open(QUEUE_PATH, "w", encoding="utf-8") as handle:
        json.dump(queue, handle, indent=2)

    print(f"Archived {archived} done items")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
