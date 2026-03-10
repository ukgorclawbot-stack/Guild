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
import json
import sys
from pathlib import Path
from typing import Any

# Optional jsonschema for schema validation
try:
    from jsonschema import Draft202012Validator  # type: ignore[import-untyped]

    JSONSCHEMA_AVAILABLE = True
except ImportError:
    JSONSCHEMA_AVAILABLE = False

# Optional metrics emission
try:
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from kernel.reliability.metrics import (
        orchestration_records_validated_total,
        orchestration_record_schema_errors_total,
        orchestration_record_linkage_errors_total,
        orchestration_record_files_gauge,
        orchestration_record_invalid_json_total,
    )
    METRICS_AVAILABLE = True
except ImportError:
    METRICS_AVAILABLE = False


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


def _load_json(path: Path) -> dict[str, Any] | None:
    """Load JSON from path, return None on any error."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    if isinstance(data, dict):
        return data
    return None


def _load_schema(schema_path: Path) -> dict[str, Any] | None:
    """Load JSON schema from path, return None on error."""
    if not schema_path.exists():
        return None
    return _load_json(schema_path)


def _validate_against_schema(
    record: dict[str, Any], schema: dict[str, Any]
) -> tuple[bool, str]:
    """Validate record against schema. Returns (is_valid, error_msg)."""
    if not JSONSCHEMA_AVAILABLE:
        return True, ""
    try:
        Draft202012Validator(schema).validate(record)
        return True, ""
    except Exception as e:
        return False, str(e)


class ValidationResults:
    """Tracks validation results across all record types."""

    def __init__(self) -> None:
        self.decision_files: list[Path] = []
        self.decision_invalid_json: list[Path] = []
        self.decision_schema_errors: list[tuple[Path, str]] = []

        self.work_packet_files: list[Path] = []
        self.work_packet_invalid_json: list[Path] = []
        self.work_packet_schema_errors: list[tuple[Path, str]] = []
        self.known_work_packet_ids: set[str] = set()

        self.outcome_files: list[Path] = []
        self.outcome_invalid_json: list[Path] = []
        self.outcome_schema_errors: list[tuple[Path, str]] = []
        self.orphan_outcomes: list[tuple[str, str]] = []

        self.roadmap_files: list[Path] = []
        self.roadmap_invalid_json: list[Path] = []
        self.roadmap_schema_errors: list[tuple[Path, str]] = []

        self.schema_validation_skipped = False
        self.linkage_validation_skipped = False

    def total_files(self) -> int:
        return (
            len(self.decision_files)
            + len(self.work_packet_files)
            + len(self.outcome_files)
            + len(self.roadmap_files)
        )

    def total_errors(self) -> int:
        return (
            len(self.decision_invalid_json)
            + len(self.decision_schema_errors)
            + len(self.work_packet_invalid_json)
            + len(self.work_packet_schema_errors)
            + len(self.outcome_invalid_json)
            + len(self.outcome_schema_errors)
            + len(self.roadmap_invalid_json)
            + len(self.roadmap_schema_errors)
            + len(self.orphan_outcomes)
        )

    def is_valid(self) -> bool:
        return self.total_errors() == 0


def validate_decision_records(
    records_root: Path,
    repo_root: Path,
    skip_schema: bool,
    verbose: bool,
    results: ValidationResults,
    emit_metrics: bool,
) -> None:
    """Validate decision records."""
    decision_dir = records_root / "decision"
    if not decision_dir.exists():
        return

    schema_path = (
        repo_root
        / "Library"
        / "contracts"
        / "governance"
        / "decision_record.v1.schema.json"
    )
    schema = _load_schema(schema_path) if not skip_schema else None

    for path in sorted(decision_dir.glob("*.json")):
        results.decision_files.append(path)
        record = _load_json(path)
        if record is None:
            results.decision_invalid_json.append(path)
            if emit_metrics and METRICS_AVAILABLE:
                orchestration_record_invalid_json_total.labels(record_type="decision").inc()
            if verbose:
                print(f"  [X] {path.name}: invalid JSON")
            continue

        if schema is not None:
            is_valid, error_msg = _validate_against_schema(record, schema)
            if not is_valid:
                results.decision_schema_errors.append((path, error_msg))
                if emit_metrics and METRICS_AVAILABLE:
                    orchestration_records_validated_total.labels(
                        record_type="decision", status="schema_error"
                    ).inc()
                    orchestration_record_schema_errors_total.labels(record_type="decision").inc()
                if verbose:
                    print(f"  [X] {path.name}: schema validation failed")
            else:
                if emit_metrics and METRICS_AVAILABLE:
                    orchestration_records_validated_total.labels(
                        record_type="decision", status="valid"
                    ).inc()
                if verbose:
                    print(f"  [OK] {path.name}: valid")
        elif verbose:
            print(f"  ~ {path.name}: schema check skipped")

    if emit_metrics and METRICS_AVAILABLE:
        orchestration_record_files_gauge.labels(record_type="decision").set(
            len(results.decision_files)
        )


def validate_work_packet_records(
    records_root: Path,
    repo_root: Path,
    skip_schema: bool,
    verbose: bool,
    results: ValidationResults,
    emit_metrics: bool,
) -> None:
    """Validate work-packet records and build known work_packet_ids set."""
    work_packet_dir = records_root / "work-packet"
    if not work_packet_dir.exists():
        return

    schema_path = (
        repo_root
        / "Library"
        / "contracts"
        / "runtime"
        / "work_packet_record.v1.schema.json"
    )
    schema = _load_schema(schema_path) if not skip_schema else None

    for path in sorted(work_packet_dir.glob("*.json")):
        results.work_packet_files.append(path)
        record = _load_json(path)
        if record is None:
            results.work_packet_invalid_json.append(path)
            if emit_metrics and METRICS_AVAILABLE:
                orchestration_record_invalid_json_total.labels(record_type="work_packet").inc()
            if verbose:
                print(f"  [X] {path.name}: invalid JSON")
            continue

        # Extract work_packet_id for linkage validation
        wpk = str(record.get("work_packet_id") or "").strip()
        if wpk:
            results.known_work_packet_ids.add(wpk)

        if schema is not None:
            is_valid, error_msg = _validate_against_schema(record, schema)
            if not is_valid:
                results.work_packet_schema_errors.append((path, error_msg))
                if emit_metrics and METRICS_AVAILABLE:
                    orchestration_records_validated_total.labels(
                        record_type="work_packet", status="schema_error"
                    ).inc()
                    orchestration_record_schema_errors_total.labels(record_type="work_packet").inc()
                if verbose:
                    print(f"  [X] {path.name}: schema validation failed")
            else:
                if emit_metrics and METRICS_AVAILABLE:
                    orchestration_records_validated_total.labels(
                        record_type="work_packet", status="valid"
                    ).inc()
                if verbose:
                    print(f"  [OK] {path.name}: valid")
        elif verbose:
            print(f"  ~ {path.name}: schema check skipped")

    if emit_metrics and METRICS_AVAILABLE:
        orchestration_record_files_gauge.labels(record_type="work_packet").set(
            len(results.work_packet_files)
        )


def validate_outcome_records(
    records_root: Path,
    repo_root: Path,
    skip_schema: bool,
    skip_linkage: bool,
    verbose: bool,
    results: ValidationResults,
    emit_metrics: bool,
) -> None:
    """Validate outcome records (schema + linkage to work-packets)."""
    outcome_dir = records_root / "outcome"
    if not outcome_dir.exists():
        return

    schema_path = (
        repo_root
        / "Library"
        / "contracts"
        / "runtime"
        / "outcome_record.v1.schema.json"
    )
    schema = _load_schema(schema_path) if not skip_schema else None

    for path in sorted(outcome_dir.glob("*.json")):
        results.outcome_files.append(path)
        record = _load_json(path)
        if record is None:
            results.outcome_invalid_json.append(path)
            if emit_metrics and METRICS_AVAILABLE:
                orchestration_record_invalid_json_total.labels(record_type="outcome").inc()
            if verbose:
                print(f"  [X] {path.name}: invalid JSON")
            continue

        outcome_id = str(record.get("outcome_id") or path.stem).strip()
        wpk = str(record.get("work_packet_id") or "").strip()

        # Linkage validation
        if not skip_linkage:
            if not wpk:
                results.orphan_outcomes.append((outcome_id, "<missing>"))
                if emit_metrics and METRICS_AVAILABLE:
                    orchestration_record_linkage_errors_total.inc()
                if verbose:
                    print(f"  [X] {path.name}: missing work_packet_id")
            elif wpk not in results.known_work_packet_ids:
                results.orphan_outcomes.append((outcome_id, wpk))
                if emit_metrics and METRICS_AVAILABLE:
                    orchestration_record_linkage_errors_total.inc()
                if verbose:
                    print(f"  [X] {path.name}: references unknown work_packet {wpk}")

        # Schema validation
        if schema is not None:
            is_valid, error_msg = _validate_against_schema(record, schema)
            if not is_valid:
                results.outcome_schema_errors.append((path, error_msg))
                if emit_metrics and METRICS_AVAILABLE:
                    orchestration_records_validated_total.labels(
                        record_type="outcome", status="schema_error"
                    ).inc()
                    orchestration_record_schema_errors_total.labels(record_type="outcome").inc()
                if verbose:
                    print(f"  [X] {path.name}: schema validation failed")
            else:
                if emit_metrics and METRICS_AVAILABLE:
                    orchestration_records_validated_total.labels(
                        record_type="outcome", status="valid"
                    ).inc()
                if verbose:
                    print(f"  [OK] {path.name}: valid")
        elif verbose:
            print(f"  ~ {path.name}: schema check skipped")

    if emit_metrics and METRICS_AVAILABLE:
        orchestration_record_files_gauge.labels(record_type="outcome").set(
            len(results.outcome_files)
        )


def validate_roadmap_records(
    records_root: Path,
    repo_root: Path,
    skip_schema: bool,
    verbose: bool,
    results: ValidationResults,
    emit_metrics: bool,
) -> None:
    """Validate roadmap records."""
    roadmap_dir = records_root / "roadmap"
    if not roadmap_dir.exists():
        return

    schema_path = (
        repo_root
        / "Library"
        / "contracts"
        / "governance"
        / "roadmap_record.v1.schema.json"
    )
    schema = _load_schema(schema_path) if not skip_schema else None

    for path in sorted(roadmap_dir.glob("*.json")):
        results.roadmap_files.append(path)
        record = _load_json(path)
        if record is None:
            results.roadmap_invalid_json.append(path)
            if emit_metrics and METRICS_AVAILABLE:
                orchestration_record_invalid_json_total.labels(record_type="roadmap").inc()
            if verbose:
                print(f"  [X] {path.name}: invalid JSON")
            continue

        if schema is not None:
            is_valid, error_msg = _validate_against_schema(record, schema)
            if not is_valid:
                results.roadmap_schema_errors.append((path, error_msg))
                if emit_metrics and METRICS_AVAILABLE:
                    orchestration_records_validated_total.labels(
                        record_type="roadmap", status="schema_error"
                    ).inc()
                    orchestration_record_schema_errors_total.labels(record_type="roadmap").inc()
                if verbose:
                    print(f"  [X] {path.name}: schema validation failed")
            else:
                if emit_metrics and METRICS_AVAILABLE:
                    orchestration_records_validated_total.labels(
                        record_type="roadmap", status="valid"
                    ).inc()
                if verbose:
                    print(f"  [OK] {path.name}: valid")
        elif verbose:
            print(f"  ~ {path.name}: schema check skipped")

    if emit_metrics and METRICS_AVAILABLE:
        orchestration_record_files_gauge.labels(record_type="roadmap").set(
            len(results.roadmap_files)
        )


def print_summary(results: ValidationResults, records_root: Path) -> None:
    """Print validation summary."""
    print("=" * 60)
    print("ORCHESTRATION RECORD VALIDATION SUMMARY")
    print("=" * 60)
    print(f"Records root: {records_root}")
    print(f"Total files: {results.total_files()}")
    print()

    print("Decision records:")
    print(f"  - Files: {len(results.decision_files)}")
    print(f"  - Invalid JSON: {len(results.decision_invalid_json)}")
    print(f"  - Schema errors: {len(results.decision_schema_errors)}")
    print()

    print("Work-packet records:")
    print(f"  - Files: {len(results.work_packet_files)}")
    print(f"  - Invalid JSON: {len(results.work_packet_invalid_json)}")
    print(f"  - Schema errors: {len(results.work_packet_schema_errors)}")
    print(f"  - Known work_packet_ids: {len(results.known_work_packet_ids)}")
    print()

    print("Outcome records:")
    print(f"  - Files: {len(results.outcome_files)}")
    print(f"  - Invalid JSON: {len(results.outcome_invalid_json)}")
    print(f"  - Schema errors: {len(results.outcome_schema_errors)}")
    print(f"  - Orphan outcomes: {len(results.orphan_outcomes)}")
    print()

    print("Roadmap records:")
    print(f"  - Files: {len(results.roadmap_files)}")
    print(f"  - Invalid JSON: {len(results.roadmap_invalid_json)}")
    print(f"  - Schema errors: {len(results.roadmap_schema_errors)}")
    print()

    if results.schema_validation_skipped:
        print("[WARN] Schema validation skipped (--skip-schema)")
    if results.linkage_validation_skipped:
        print("[WARN] Linkage validation skipped (--skip-linkage)")
    if not JSONSCHEMA_AVAILABLE and not results.schema_validation_skipped:
        print("[WARN] jsonschema not available; schema validation skipped")
    print()

    print("=" * 60)
    if results.is_valid():
        print("[PASS] VALIDATION PASSED")
    else:
        print(f"[FAIL] VALIDATION FAILED ({results.total_errors()} errors)")
    print("=" * 60)


def main() -> int:
    args = parse_args()
    repo_root = Path(args.repo_root).resolve()
    records_root = (
        Path(args.records_root).resolve()
        if args.records_root
        else repo_root / ".opencode" / "runs" / "orchestration" / "records"
    )

    if not records_root.exists():
        print(f"[X] Records root not found: {records_root}")
        return 1

    if not JSONSCHEMA_AVAILABLE and not args.skip_schema:
        print("[WARN] jsonschema not installed; schema validation will be skipped")
        print("  Install with: pip install jsonschema")
        print()

    results = ValidationResults()
    results.schema_validation_skipped = args.skip_schema
    results.linkage_validation_skipped = args.skip_linkage

    emit_metrics = args.emit_metrics and METRICS_AVAILABLE
    if args.emit_metrics and not METRICS_AVAILABLE:
        print("[WARN] Metrics emission requested but kernel.reliability.metrics not available")
        print()

    if args.verbose:
        print("Validating decision records...")
    validate_decision_records(
        records_root, repo_root, args.skip_schema, args.verbose, results, emit_metrics
    )

    if args.verbose:
        print("Validating work-packet records...")
    validate_work_packet_records(
        records_root, repo_root, args.skip_schema, args.verbose, results, emit_metrics
    )

    if args.verbose:
        print("Validating outcome records...")
    validate_outcome_records(
        records_root,
        repo_root,
        args.skip_schema,
        args.skip_linkage,
        args.verbose,
        results,
        emit_metrics,
    )

    if args.verbose:
        print("Validating roadmap records...")
    validate_roadmap_records(
        records_root, repo_root, args.skip_schema, args.verbose, results, emit_metrics
    )

    print_summary(results, records_root)

    return 0 if results.is_valid() else 1


if __name__ == "__main__":
    sys.exit(main())
