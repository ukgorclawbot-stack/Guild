#!/usr/bin/env python3
"""Query impacted consumers and alternatives from mirrored dependency read models."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_MIRROR = Path("artifacts/diagnostics/library_dependency_mirror.json")
DEFAULT_DEP_CONSUMERS = Path("artifacts/diagnostics/dependency_consumers.json")
DEFAULT_ALTERNATIVES = Path("artifacts/diagnostics/dependency_alternatives.json")
DEFAULT_SYNC_SCRIPT = Path("scripts/build_library_dependency_mirror.py")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Answer dependency impact questions from AAS mirrored dependency artifacts."
        )
    )
    parser.add_argument("--dependency-id", required=True)
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument("--mirror-json", type=Path, default=DEFAULT_MIRROR)
    parser.add_argument(
        "--dependency-consumers-json", type=Path, default=DEFAULT_DEP_CONSUMERS
    )
    parser.add_argument(
        "--dependency-alternatives-json", type=Path, default=DEFAULT_ALTERNATIVES
    )
    parser.add_argument(
        "--sync-if-missing",
        action="store_true",
        help="Run mirror sync once if mirrored read models are missing.",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=None,
        help="Optional JSON output path for query result.",
    )
    return parser.parse_args()


def _resolve(root: Path, path: Path | None) -> Path | None:
    if path is None:
        return None
    if path.is_absolute():
        return path
    return root / path


def _read_json(path: Path) -> tuple[Any | None, str | None]:
    if not path.exists():
        return None, "missing"
    try:
        return json.loads(path.read_text(encoding="utf-8-sig")), None
    except Exception:
        return None, "invalid_json"


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _row_by_dependency(rows: list[Any], dependency_id: str) -> dict[str, Any] | None:
    for row_any in rows:
        if not isinstance(row_any, dict):
            continue
        row_dependency_id = str(
            row_any.get("dependencyId") or row_any.get("dependency_id") or ""
        ).strip()
        if row_dependency_id == dependency_id:
            return row_any
    return None


def main() -> int:
    args = parse_args()
    repo_root = args.repo_root.resolve()
    mirror_path = _resolve(repo_root, args.mirror_json)
    dep_consumers_path = _resolve(repo_root, args.dependency_consumers_json)
    alternatives_path = _resolve(repo_root, args.dependency_alternatives_json)
    out_path = _resolve(repo_root, args.json_out)

    assert mirror_path is not None
    assert dep_consumers_path is not None
    assert alternatives_path is not None

    if args.sync_if_missing and (
        not mirror_path.exists()
        or not dep_consumers_path.exists()
        or not alternatives_path.exists()
    ):
        sync_script = _resolve(repo_root, DEFAULT_SYNC_SCRIPT)
        assert sync_script is not None
        proc = subprocess.run(
            [
                sys.executable,
                str(sync_script),
                "--repo-root",
                str(repo_root),
                "--db-write-mode",
                "auto",
            ],
            cwd=repo_root,
            text=True,
            capture_output=True,
            check=False,
        )
        if proc.returncode != 0:
            print("dependency-impact-query")
            print("status: failed")
            print("reason: sync_failed")
            print(proc.stdout)
            if proc.stderr:
                print(proc.stderr)
            return proc.returncode

    mirror_payload, mirror_err = _read_json(mirror_path)
    dep_consumers_payload, dep_consumers_err = _read_json(dep_consumers_path)
    alternatives_payload, alternatives_err = _read_json(alternatives_path)

    errors: list[str] = []
    if mirror_err:
        errors.append(f"mirror:{mirror_err}")
    if dep_consumers_err and dep_consumers_err != "missing":
        errors.append(f"dependency_consumers:{dep_consumers_err}")
    if alternatives_err and alternatives_err != "missing":
        errors.append(f"dependency_alternatives:{alternatives_err}")

    if errors:
        print("dependency-impact-query")
        print("status: failed")
        print("errors:")
        for error in errors:
            print(f"- {error}")
        return 2

    mirror_read_models = (
        mirror_payload.get("readModels", []) if isinstance(mirror_payload, dict) else {}
    )
    dep_rows = []
    if isinstance(dep_consumers_payload, list):
        dep_rows = dep_consumers_payload
    elif isinstance(dep_consumers_payload, dict):
        dep_rows = dep_consumers_payload.get("rows", [])
    elif isinstance(mirror_read_models, dict):
        dep_rows = mirror_read_models.get("dependency_consumers", [])

    alt_rows = []
    if isinstance(alternatives_payload, list):
        alt_rows = alternatives_payload
    elif isinstance(alternatives_payload, dict):
        alt_rows = alternatives_payload.get("rows", [])
    elif isinstance(mirror_read_models, dict):
        alt_rows = mirror_read_models.get("dependency_alternatives", [])

    dependency_id = args.dependency_id.strip()
    dep_row = _row_by_dependency(
        dep_rows if isinstance(dep_rows, list) else [], dependency_id
    )
    alt_row = _row_by_dependency(
        alt_rows if isinstance(alt_rows, list) else [], dependency_id
    )

    result = {
        "schemaName": "DependencyImpactQueryResult",
        "schemaVersion": "1.0.0",
        "generatedUtc": _now_utc(),
        "dependency_id": dependency_id,
        "found": dep_row is not None,
        "affected_consumers": (
            dep_row.get("consumers", dep_row.get("consumer_ids", [])) if dep_row else []
        ),
        "consumer_count": (
            int(dep_row.get("consumerCount", dep_row.get("consumer_count", 0)))
            if dep_row
            else 0
        ),
        "max_criticality": (
            dep_row.get("maxCriticality", dep_row.get("max_criticality", "unknown"))
            if dep_row
            else "unknown"
        ),
        "relationship_types": (
            dep_row.get("relationshipTypes", dep_row.get("relationship_types", []))
            if dep_row
            else []
        ),
        "alternatives": (
            alt_row.get("alternatives", alt_row.get("alternative_dependency_ids", []))
            if alt_row
            else dep_row.get(
                "alternatives", dep_row.get("alternative_dependency_ids", [])
            )
            if dep_row
            else []
        ),
        "mirror_ok": bool(mirror_payload.get("ok"))
        if isinstance(mirror_payload, dict)
        else False,
    }

    print("dependency-impact-query")
    print(f"dependency_id: {dependency_id}")
    print(f"found: {str(result['found']).lower()}")
    print(f"consumer_count: {result['consumer_count']}")
    print(f"max_criticality: {result['max_criticality']}")
    print("affected_consumers:")
    for consumer in result["affected_consumers"]:
        print(f"- {consumer}")
    print("alternatives:")
    for alt in result["alternatives"]:
        print(f"- {alt}")

    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(f"wrote: {out_path}")

    if result["found"]:
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
