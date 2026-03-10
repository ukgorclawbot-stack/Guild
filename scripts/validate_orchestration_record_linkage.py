#!/usr/bin/env python3
"""Validate orchestration record linkage between work-packet and outcome records.

Checks that each outcome record references an existing work packet id.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate orchestration work-packet/outcome linkage"
    )
    parser.add_argument(
        "--repo-root",
        default=".",
        help="Repository root containing .opencode/runs/orchestration/records",
    )
    parser.add_argument(
        "--records-root",
        default=None,
        help="Optional explicit records root (overrides --repo-root default path)",
    )
    parser.add_argument(
        "--require-work-packets",
        action="store_true",
        default=False,
        help="Fail if no work-packet records are present",
    )
    return parser.parse_args()


def _load_json(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    if isinstance(data, dict):
        return data
    return None


def main() -> int:
    args = parse_args()
    repo_root = Path(args.repo_root).resolve()
    records_root = (
        Path(args.records_root).resolve()
        if args.records_root
        else repo_root / ".opencode" / "runs" / "orchestration" / "records"
    )

    work_packet_dir = records_root / "work-packet"
    outcome_dir = records_root / "outcome"

    if not records_root.exists():
        print(f"linkage validation failed\n - records root not found: {records_root}")
        return 1

    work_packet_files = sorted(work_packet_dir.glob("*.json")) if work_packet_dir.exists() else []
    outcome_files = sorted(outcome_dir.glob("*.json")) if outcome_dir.exists() else []

    if args.require_work_packets and not work_packet_files:
        print("linkage validation failed\n - no work-packet records found")
        return 1

    known_work_packet_ids: set[str] = set()
    invalid_work_packet_files: list[str] = []
    for path in work_packet_files:
        row = _load_json(path)
        if row is None:
            invalid_work_packet_files.append(str(path))
            continue
        wpk = str(row.get("work_packet_id") or "").strip()
        if not wpk:
            invalid_work_packet_files.append(str(path))
            continue
        known_work_packet_ids.add(wpk)

    invalid_outcome_files: list[str] = []
    orphan_outcomes: list[tuple[str, str]] = []
    for path in outcome_files:
        row = _load_json(path)
        if row is None:
            invalid_outcome_files.append(str(path))
            continue
        out_id = str(row.get("outcome_id") or path.stem).strip()
        wpk = str(row.get("work_packet_id") or "").strip()
        if not wpk:
            invalid_outcome_files.append(str(path))
            continue
        if wpk not in known_work_packet_ids:
            orphan_outcomes.append((out_id, wpk))

    print(
        "linkage validation summary"
        + f"\n - records_root: {records_root}"
        + f"\n - work_packet_files: {len(work_packet_files)}"
        + f"\n - outcome_files: {len(outcome_files)}"
        + f"\n - known_work_packet_ids: {len(known_work_packet_ids)}"
    )

    if invalid_work_packet_files:
        print(f" - invalid_work_packet_files: {len(invalid_work_packet_files)}")
    if invalid_outcome_files:
        print(f" - invalid_outcome_files: {len(invalid_outcome_files)}")
    if orphan_outcomes:
        print(f" - orphan_outcomes: {len(orphan_outcomes)}")
        for out_id, wpk in orphan_outcomes[:20]:
            print(f"   - outcome {out_id} references unknown work_packet_id {wpk}")

    if invalid_work_packet_files or invalid_outcome_files or orphan_outcomes:
        print("linkage validation failed")
        return 1

    print("linkage validation passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
