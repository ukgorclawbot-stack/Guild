import argparse
import json
import sys
from pathlib import Path
from datetime import datetime, timezone

# Force utf-8 stdout to avoid charmap errors
if sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

REPO_ROOT = Path(__file__).parent.parent.parent
QUEUE_PATH = REPO_ROOT / "docs/planning/prompting/queue/WORK_ORDER_QUEUE_V1.json"


def load_queue() -> dict:
    with open(QUEUE_PATH, "r", encoding="utf-8") as handle:
        return json.load(handle)


def save_queue(queue: dict) -> None:
    queue["updated_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(QUEUE_PATH, "w", encoding="utf-8") as handle:
        json.dump(queue, handle, indent=2)


def add_item(args: argparse.Namespace) -> int:
    queue = load_queue()
    work_ids = {item.get("work_id") for item in queue.get("items", [])}
    if args.work_id in work_ids:
        print(f"work_id already exists: {args.work_id}")
        return 1

    item = {
        "work_id": args.work_id,
        "state": args.state,
        "priority": args.priority,
        "lane": args.lane,
        "objective": args.objective,
        "file_scope": args.file_scope,
        "validation_commands": args.validation,
    }
    queue.setdefault("items", []).append(item)
    save_queue(queue)
    print(f"Added item: {args.work_id}")
    return 0


def set_state(args: argparse.Namespace) -> int:
    queue = load_queue()
    for item in queue.get("items", []):
        if item.get("work_id") == args.work_id:
            item["state"] = args.state
            save_queue(queue)
            print(f"Updated {args.work_id} -> {args.state}")
            return 0
    print(f"work_id not found: {args.work_id}")
    return 1


def list_items(_: argparse.Namespace) -> int:
    queue = load_queue()
    for item in queue.get("items", []):
        print(
            f"{item.get('work_id')} | {item.get('state')} | {item.get('priority')} | {item.get('objective')}"
        )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Helper to update prompt ops queue safely"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    add = sub.add_parser("add", help="Add a new queue item")
    add.add_argument("--work-id", required=True)
    add.add_argument("--lane", required=True)
    add.add_argument("--objective", required=True)
    add.add_argument("--priority", default="medium", choices=["high", "medium", "low"])
    add.add_argument(
        "--state",
        default="pending",
        choices=["pending", "in_progress", "done", "blocked", "deferred", "shutdown"],
    )
    add.add_argument("--file-scope", nargs="+", required=True)
    add.add_argument("--validation", nargs="+", required=True)
    add.set_defaults(func=add_item)

    set_state_cmd = sub.add_parser("set-state", help="Update item state")
    set_state_cmd.add_argument("--work-id", required=True)
    set_state_cmd.add_argument(
        "--state",
        required=True,
        choices=["pending", "in_progress", "done", "blocked", "deferred", "shutdown"],
    )
    set_state_cmd.set_defaults(func=set_state)

    list_cmd = sub.add_parser("list", help="List queue items")
    list_cmd.set_defaults(func=list_items)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
