#!/usr/bin/env python3
"""
Generate LM_STUDIO_MODEL_PRIORITY strings from guild/config/model_routing.json.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import List


def _dedupe(items: List[str]) -> List[str]:
    seen = set()
    result = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            result.append(item)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate LM Studio model priority strings."
    )
    parser.add_argument(
        "--config",
        default="guild/config/model_routing.json",
        help="Path to model routing config",
    )
    parser.add_argument(
        "--category-order",
        default="format,reasoning,code,chat,vision,ocr",
        help="Comma-separated category order",
    )
    parser.add_argument(
        "--output-json",
        default="artifacts/lmstudio_model_priority.json",
        help="Output JSON array file",
    )
    parser.add_argument(
        "--output-text",
        default="artifacts/lmstudio_model_priority.txt",
        help="Output comma-separated file",
    )
    args = parser.parse_args()

    config_path = Path(args.config)
    if not config_path.exists():
        print(f"Config not found: {config_path}")
        return 1

    config = json.loads(config_path.read_text(encoding="utf-8"))
    categories = config.get("categories", {})
    category_order = [c.strip() for c in args.category_order.split(",") if c.strip()]

    priority: List[str] = []
    for category in category_order:
        priority.extend(categories.get(category, []))

    for group in [config.get("fallbacks", [])]:
        priority.extend(group)

    judges = config.get("judges", {})
    priority.extend(judges.get("primary", []))
    priority.extend(judges.get("oracle", []))
    priority.extend(config.get("teachers", []))

    priority = _dedupe(priority)

    output_json = Path(args.output_json)
    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(json.dumps(priority, indent=2), encoding="utf-8")

    output_text = Path(args.output_text)
    output_text.parent.mkdir(parents=True, exist_ok=True)
    output_text.write_text(",".join(priority), encoding="utf-8")

    env_value = json.dumps(priority)
    print(f"LM_STUDIO_MODEL_PRIORITY={env_value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
