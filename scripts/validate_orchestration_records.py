#!/usr/bin/env python3
"""Unified orchestration record validation (schema + linkage).

Validates all orchestration canonical records:
- Schema validation for decision, work-packet, outcome, roadmap records
- Linkage validation (outcomes reference valid work-packets)
- CI-friendly exit codes and summary reporting
- Optional Prometheus metrics emission
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.orchestration_validation import (
    METRICS_AVAILABLE,
    JSONSCHEMA_AVAILABLE,
    default_records_root,
    print_summary,
    run_validation,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate orchestration records (schema + linkage)"
    )
    parser.add_argument(
        "--repo-root",
        default=".",
        help="Repository root containing Library/contracts and .opencode/runs",
    )
    parser.add_argument(
        "--records-root",
        default=None,
        help="Optional explicit records root (overrides default path)",
    )
    parser.add_argument(
        "--skip-schema",
        action="store_true",
        help="Skip schema validation (linkage only)",
    )
    parser.add_argument(
        "--skip-linkage",
        action="store_true",
        help="Skip linkage validation (schema only)",
    )
    parser.add_argument(
        "--emit-metrics",
        action="store_true",
        help="Emit Prometheus metrics (requires kernel.reliability.metrics)",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Verbose output with per-file validation details",
    )
    return parser.parse_args()

def main() -> int:
    args = parse_args()
    repo_root = Path(args.repo_root).resolve()
    records_root = Path(args.records_root).resolve() if args.records_root else default_records_root(repo_root)

    if not records_root.exists():
        print(f"[X] Records root not found: {records_root}")
        return 1

    if not JSONSCHEMA_AVAILABLE and not args.skip_schema:
        print("[WARN] jsonschema not installed; schema validation will be skipped")
        print("  Install with: pip install jsonschema")
        print()

    if args.emit_metrics and not METRICS_AVAILABLE:
        print("[WARN] Metrics emission requested but kernel.reliability.metrics not available")
        print()

    try:
        results = run_validation(
            repo_root=repo_root,
            records_root=records_root,
            skip_schema=args.skip_schema,
            skip_linkage=args.skip_linkage,
            verbose=args.verbose,
            emit_metrics=args.emit_metrics,
        )
    except FileNotFoundError as exc:
        print(f"[X] {exc}")
        return 1

    print_summary(results, records_root)

    return 0 if results.is_valid() else 1


if __name__ == "__main__":
    sys.exit(main())
