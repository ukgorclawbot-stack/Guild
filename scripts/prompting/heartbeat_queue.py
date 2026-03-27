import json
import argparse
import sys
from pathlib import Path
from datetime import datetime, timezone

REPO_ROOT = Path(__file__).parent.parent.parent
STATUS_PATH = REPO_ROOT / "docs/planning/prompting/queue/WORK_ORDER_STATUS_V1.json"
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


def heartbeat():
    status = load_json(STATUS_PATH)
    if not status:
        print(f"Error: Status not found at {STATUS_PATH}")
        return False

    status["last_heartbeat_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    save_json(STATUS_PATH, status)
    append_log("Heartbeat emitted.")
    print("Heartbeat emitted.")
    return True


def main():
    parser = argparse.ArgumentParser(description="Emit a heartbeat for the Gemini queue.")
    parser.add_argument("--once", action="store_true", help="Emit once and exit.")
    args = parser.parse_args()

    if heartbeat():
        sys.exit(0)
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()
