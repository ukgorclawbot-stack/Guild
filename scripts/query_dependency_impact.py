#!/usr/bin/env python3
"""Query dependency impact from AAS mirrored Library dependency read models."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_MIRROR_PATH = Path("artifacts/diagnostics/library_dependency_mirror.json")

CRITICALITY_RANK = {
    "unknown": 0,
    "low": 1,
    "medium": 2,
    "high": 3,
    "critical": 4,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Query impacted consumers and alternatives for a dependency from mirrored "
            "Library dependency artifacts."
        )
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root path.",
    )
    parser.add_argument(
        "--mirror-json",
        type=Path,
        default=DEFAULT_MIRROR_PATH,
        help=f"Dependency mirror artifact path (default: {DEFAULT_MIRROR_PATH}).",
    )
    parser.add_argument(
        "--dependency-id",
        required=True,
        help="Dependency identifier to query.",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        help="Optional output path for query result JSON.",
    )
    return parser.parse_args()


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve(root: Path, path: Path | None) -> Path | None:
    if path is None:
        return None
    if path.is_absolute():
        return path
    return root / path


def _criticality_sort_key(value: str) -> tuple[int, str]:
    normalized = str(value or "").strip().lower()
    return (CRITICALITY_RANK.get(normalized, 0), normalized)


def _load_json(path: Path) -> tuple[Any | None, str | None]:
    if not path.exists():
        return None, "missing"
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except Exception:
        return None, "invalid_json"


def _as_list(value: Any, *, field: str, errors: list[str]) -> list[Any]:
    if not isinstance(value, list):
        errors.append(f"{field}:expected_list")
        return []
    return value


def main() -> int:
    args = parse_args()
    repo_root = args.repo_root.resolve()
    mirror_path = _resolve(repo_root, args.mirror_json)
    out_path = _resolve(repo_root, args.json_out)
    assert mirror_path is not None

    warnings: list[str] = []
    errors: list[str] = []

    raw, err = _load_json(mirror_path)
    if err:
        errors.append(f"mirror_json:{err}:{mirror_path}")
        payload = {
            "schemaName": "DependencyImpactQueryResult",
            "schemaVersion": "1.0.0",
            "generatedUtc": _now_utc(),
            "dependencyId": args.dependency_id,
            "mirrorPath": str(mirror_path),
            "warnings": warnings,
            "errors": errors,
            "ok": False,
        }
        if out_path is not None:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print("dependency-impact-query")
        print(f"dependency_id: {args.dependency_id}")
        print(f"status: failed")
        print(f"errors: {len(errors)}")
        return 2

    if not isinstance(raw, dict):
        errors.append("mirror_json:expected_top_level_object")
        mirror = {}
    else:
        mirror = raw

    read_models = mirror.get("readModels")
    if not isinstance(read_models, dict):
        errors.append("mirror_json.readModels:expected_object")
        read_models = {}

    consumer_dependencies = _as_list(
        read_models.get("consumer_dependencies"),
        field="mirror_json.readModels.consumer_dependencies",
        errors=errors,
    )
    dependency_consumers = _as_list(
        read_models.get("dependency_consumers"),
        field="mirror_json.readModels.dependency_consumers",
        errors=errors,
    )
    dependency_alternatives = _as_list(
        read_models.get("dependency_alternatives"),
        field="mirror_json.readModels.dependency_alternatives",
        errors=errors,
    )

    dependency_id = args.dependency_id.strip()
    if not dependency_id:
        errors.append("dependency_id:expected_non_empty_string")

    impacted_rows: list[dict[str, Any]] = []
    for row in consumer_dependencies:
        if not isinstance(row, dict):
            continue
        if str(row.get("dependencyId") or "") != dependency_id:
            continue
        impacted_rows.append(
            {
                "consumerId": str(row.get("consumerId") or ""),
                "relationship": str(row.get("relationship") or ""),
                "criticality": str(row.get("criticality") or "unknown"),
                "reason": str(row.get("reason") or ""),
                "alternatives": sorted(
                    {
                        str(item)
                        for item in list(row.get("alternatives") or [])
                        if isinstance(item, str) and item.strip()
                    }
                ),
            }
        )

    impacted_rows = sorted(
        impacted_rows,
        key=lambda item: (
            item["consumerId"],
            item["relationship"],
            _criticality_sort_key(item["criticality"]),
        ),
    )

    consumers_lookup = {
        str(row.get("dependencyId") or ""): row
        for row in dependency_consumers
        if isinstance(row, dict)
    }
    alternatives_lookup = {
        str(row.get("dependencyId") or ""): row
        for row in dependency_alternatives
        if isinstance(row, dict)
    }

    dependency_consumers_row = consumers_lookup.get(dependency_id) or {}
    alternatives_row = alternatives_lookup.get(dependency_id) or {}

    aggregated_consumers = sorted(
        {
            str(item)
            for item in list(dependency_consumers_row.get("consumers") or [])
            if isinstance(item, str) and item.strip()
        }
    )
    if not aggregated_consumers:
        aggregated_consumers = sorted(
            {
                str(item.get("consumerId") or "")
                for item in impacted_rows
                if str(item.get("consumerId") or "").strip()
            }
        )

    alternatives = sorted(
        {
            str(item)
            for item in list(alternatives_row.get("alternatives") or [])
            if isinstance(item, str) and item.strip()
        }
    )
    if not alternatives:
        alternatives = sorted(
            {
                alt
                for row in impacted_rows
                for alt in list(row.get("alternatives") or [])
                if isinstance(alt, str) and alt.strip()
            }
        )

    criticalities = [str(row.get("criticality") or "unknown") for row in impacted_rows]
    max_criticality = (
        str(dependency_consumers_row.get("maxCriticality") or "").strip() or "unknown"
    )
    if max_criticality == "unknown" and criticalities:
        max_criticality = sorted(criticalities, key=_criticality_sort_key)[-1]

    if not impacted_rows and dependency_id not in alternatives_lookup:
        errors.append(f"dependency_not_found:{dependency_id}")

    payload = {
        "schemaName": "DependencyImpactQueryResult",
        "schemaVersion": "1.0.0",
        "generatedUtc": _now_utc(),
        "dependencyId": dependency_id,
        "mirrorPath": str(mirror_path),
        "impact": {
            "consumerCount": len(aggregated_consumers),
            "consumers": aggregated_consumers,
            "maxCriticality": max_criticality,
            "consumerDependencies": impacted_rows,
            "alternatives": alternatives,
            "alternativeCount": len(alternatives),
        },
        "warnings": warnings,
        "errors": errors,
        "ok": len(errors) == 0,
    }

    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    print("dependency-impact-query")
    print(f"dependency_id: {dependency_id}")
    print(f"consumer_count: {payload['impact']['consumerCount']}")
    print(f"alternative_count: {payload['impact']['alternativeCount']}")
    print(f"max_criticality: {payload['impact']['maxCriticality']}")
    print(f"errors: {len(errors)}")
    print(f"status: {'ok' if payload['ok'] else 'failed'}")
    if out_path is not None:
        print(f"wrote: {out_path}")

    if payload["ok"]:
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
