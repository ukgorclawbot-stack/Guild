import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


REPO_ROOT = Path(__file__).parent.parent.parent
QUEUE_PATH = REPO_ROOT / "docs/planning/prompting/queue/WORK_ORDER_QUEUE_V1.json"
APPROVED_PATH = (
    REPO_ROOT / "docs/planning/prompting/research/APPROVED_RESEARCH_ITEMS.jsonl"
)
D_DRIVE_PATH = Path("D:/AAS_Research/knowledge/research/APPROVED_RESEARCH_ITEMS.jsonl")
if D_DRIVE_PATH.exists():
    APPROVED_PATH = D_DRIVE_PATH

LOG_PATH = REPO_ROOT / "docs/planning/prompting/queue/SESSION_LOG.md"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_json(path: Path) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def save_json(path: Path, data: Dict[str, Any]) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2)


def append_log(message: str) -> None:
    with open(LOG_PATH, "a", encoding="utf-8") as handle:
        handle.write(f"{utc_now()} {message}\n")


def load_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    rows: List[Dict[str, Any]] = []
    with open(path, "r", encoding="utf-8") as handle:
        for line in handle:
            text = line.strip()
            if not text:
                continue
            try:
                rows.append(json.loads(text))
            except json.JSONDecodeError:
                continue
    return rows


def _next_work_id(queue_items: List[Dict[str, Any]]) -> str:
    max_n = 0
    for item in queue_items:
        wid = item.get("work_id", "")
        if wid.startswith("wpk-rsch-"):
            try:
                max_n = max(max_n, int(wid.split("-")[-1]))
            except Exception:
                pass
    return f"wpk-rsch-{max_n + 1:03d}"


def _approved(item: Dict[str, Any]) -> bool:
    state = str(item.get("approval_state", "approved")).lower()
    return state in {"approved", "accept", "accepted", "ready"}


def ingest(limit: int) -> int:
    if not QUEUE_PATH.exists():
        print(f"Queue file missing: {QUEUE_PATH}")
        return 1

    queue = load_json(QUEUE_PATH)
    queue_items = queue.get("items", [])

    if len(queue_items) <= 2:
        backlog_path = REPO_ROOT / "docs/planning/prompting/queue/BACKLOG_POOL_V1.json"
        if backlog_path.exists():
            backlog = load_json(backlog_path)
            for item in backlog.get("items", []):
                if item.get("state") in {"active", "backlog", "scheduled"}:
                    queue_items.append(
                        {
                            "work_id": item.get(
                                "template_id", _next_work_id(queue_items)
                            ),
                            "state": "pending",
                            "priority": item.get("priority", "medium"),
                            "lane": item.get("lane", "B"),
                            "objective": item.get("objective", "Backlog work item"),
                            "file_scope": item.get(
                                "file_scope", ["scripts/prompting/**"]
                            ),
                            "validation_commands": item.get(
                                "validation_commands",
                                ["python scripts/prompting/validate_live_queue.py"],
                            ),
                        }
                    )
            append_log("Queue bootstrap: restored pending work from backlog pool")
    approved_rows = load_jsonl(APPROVED_PATH)

    existing_refs = {
        str(i.get("research_ref", "")) for i in queue_items if i.get("research_ref")
    }
    added = 0

    for row in approved_rows:
        if added >= limit:
            break
        if not _approved(row):
            continue

        research_ref = str(
            row.get("research_id")
            or row.get("candidate_id")
            or row.get("decision_id")
            or ""
        )
        if research_ref and research_ref in existing_refs:
            continue

        objective = row.get("objective") or row.get("decision") or row.get("title")
        if not objective:
            continue

        work_item = {
            "work_id": _next_work_id(queue_items),
            "state": "pending",
            "priority": row.get("priority", "medium"),
            "lane": row.get("lane", "B"),
            "objective": objective,
            "file_scope": row.get(
                "file_scope", ["scripts/prompting/**", "docs/planning/prompting/**"]
            ),
            "validation_commands": row.get(
                "validation_commands",
                ["python scripts/prompting/validate_live_queue.py"],
            ),
        }

        if research_ref:
            work_item["research_ref"] = research_ref
            existing_refs.add(research_ref)

        queue_items.append(work_item)
        added += 1
        append_log(
            f"Ingested approved research into queue: {work_item['work_id']} ({objective})"
        )

    queue["items"] = queue_items
    queue["updated_utc"] = utc_now()
    save_json(QUEUE_PATH, queue)
    print(f"Added {added} approved research items to queue")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Ingest approved research items into prompt work queue"
    )
    parser.add_argument("--limit", type=int, default=8)
    args = parser.parse_args()
    return ingest(max(1, args.limit))


if __name__ == "__main__":
    raise SystemExit(main())
