import json
from datetime import datetime, timezone
from pathlib import Path


REPO_ROOT = Path(__file__).parent.parent.parent
BACKLOG_PATH = REPO_ROOT / "docs/planning/prompting/queue/BACKLOG_POOL_V1.json"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main() -> int:
    if not BACKLOG_PATH.exists():
        print("Backlog not found")
        return 1

    with open(BACKLOG_PATH, "r", encoding="utf-8") as handle:
        backlog = json.load(handle)

    reset = 0
    for item in backlog.get("items", []):
        if item.get("state") != "backlog":
            item["state"] = "backlog"
            reset += 1

    backlog["updated_utc"] = utc_now()
    with open(BACKLOG_PATH, "w", encoding="utf-8") as handle:
        json.dump(backlog, handle, indent=2)

    print(f"Reset {reset} backlog items to backlog state")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
