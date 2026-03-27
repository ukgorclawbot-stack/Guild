import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


REPO_ROOT = Path(__file__).parent.parent.parent
SEEDS_PATH = REPO_ROOT / "Library/seeds/continuous_research_seeds.jsonl"
OUT_PATH = REPO_ROOT / "docs/planning/prompting/research/RESEARCH_CANDIDATES.jsonl"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not path.exists():
        return rows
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


def map_priority(seed_priority: int) -> str:
    if seed_priority <= 3:
        return "high"
    if seed_priority <= 6:
        return "medium"
    return "low"


def map_lane(topic: str) -> str:
    t = topic.lower()
    if any(k in t for k in ["governance", "contract", "policy"]):
        return "A"
    if any(k in t for k in ["runtime", "automation", "workflow", "orchestration"]):
        return "C"
    if any(k in t for k in ["reliability", "incident", "health", "sre"]):
        return "D"
    return "B"


def build(max_items: int) -> int:
    seeds = load_jsonl(SEEDS_PATH)
    selected = seeds[: max(1, max_items)]
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    with open(OUT_PATH, "w", encoding="utf-8") as handle:
        for idx, seed in enumerate(selected, start=1):
            topic = str(seed.get("topic", "Research topic"))
            entry = {
                "candidate_id": f"RCH-{idx:04d}",
                "source": "Library/seeds/continuous_research_seeds.jsonl",
                "topic": topic,
                "objective": f"Implement improvement from research topic: {topic}",
                "lane": map_lane(topic),
                "priority": map_priority(int(seed.get("priority", 5))),
                "file_scope": ["scripts/prompting/**", "docs/planning/prompting/**"],
                "validation_commands": [
                    "python scripts/prompting/validate_live_queue.py"
                ],
                "approval_state": "proposed",
                "created_at_utc": utc_now(),
            }
            handle.write(json.dumps(entry, ensure_ascii=True) + "\n")

    print(f"Wrote research candidates: {OUT_PATH}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build research candidates from research outputs"
    )
    parser.add_argument("--max-items", type=int, default=25)
    args = parser.parse_args()
    return build(args.max_items)


if __name__ == "__main__":
    raise SystemExit(main())
