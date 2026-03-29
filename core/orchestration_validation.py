from __future__ import annotations

import json
from pathlib import Path
from typing import Any

try:
    from jsonschema import Draft202012Validator  # type: ignore[import-untyped]

    JSONSCHEMA_AVAILABLE = True
except ImportError:
    JSONSCHEMA_AVAILABLE = False

try:
    from kernel.reliability.metrics import (
        orchestration_record_files_gauge,
        orchestration_record_invalid_json_total,
        orchestration_record_linkage_errors_total,
        orchestration_record_schema_errors_total,
        orchestration_records_validated_total,
    )

    METRICS_AVAILABLE = True
except ImportError:
    METRICS_AVAILABLE = False


class ValidationResults:
    """Tracks validation results across all orchestration record types."""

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


def default_records_root(repo_root: Path) -> Path:
    return repo_root / ".opencode" / "runs" / "orchestration" / "records"


def _load_json(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    if isinstance(data, dict):
        return data
    return None


def _load_schema(schema_path: Path) -> dict[str, Any] | None:
    if not schema_path.exists():
        return None
    return _load_json(schema_path)


def _validate_against_schema(
    record: dict[str, Any], schema: dict[str, Any]
) -> tuple[bool, str]:
    if not JSONSCHEMA_AVAILABLE:
        return True, ""
    try:
        Draft202012Validator(schema).validate(record)
        return True, ""
    except Exception as exc:
        return False, str(exc)


def validate_decision_records(
    records_root: Path,
    repo_root: Path,
    skip_schema: bool,
    verbose: bool,
    results: ValidationResults,
    emit_metrics: bool,
) -> None:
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

        work_packet_id = str(record.get("work_packet_id") or "").strip()
        if work_packet_id:
            results.known_work_packet_ids.add(work_packet_id)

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
        work_packet_id = str(record.get("work_packet_id") or "").strip()

        if not skip_linkage:
            if not work_packet_id:
                results.orphan_outcomes.append((outcome_id, "<missing>"))
                if emit_metrics and METRICS_AVAILABLE:
                    orchestration_record_linkage_errors_total.inc()
                if verbose:
                    print(f"  [X] {path.name}: missing work_packet_id")
            elif work_packet_id not in results.known_work_packet_ids:
                results.orphan_outcomes.append((outcome_id, work_packet_id))
                if emit_metrics and METRICS_AVAILABLE:
                    orchestration_record_linkage_errors_total.inc()
                if verbose:
                    print(
                        f"  [X] {path.name}: references unknown work_packet {work_packet_id}"
                    )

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


def run_validation(
    repo_root: Path,
    records_root: Path | None = None,
    *,
    skip_schema: bool = False,
    skip_linkage: bool = False,
    verbose: bool = False,
    emit_metrics: bool = False,
) -> ValidationResults:
    repo_root = Path(repo_root).resolve()
    resolved_records_root = (
        Path(records_root).resolve()
        if records_root is not None
        else default_records_root(repo_root)
    )
    if not resolved_records_root.exists():
        raise FileNotFoundError(f"Records root not found: {resolved_records_root}")

    results = ValidationResults()
    results.schema_validation_skipped = skip_schema
    results.linkage_validation_skipped = skip_linkage

    metrics_enabled = emit_metrics and METRICS_AVAILABLE

    validate_decision_records(
        resolved_records_root,
        repo_root,
        skip_schema,
        verbose,
        results,
        metrics_enabled,
    )
    validate_work_packet_records(
        resolved_records_root,
        repo_root,
        skip_schema,
        verbose,
        results,
        metrics_enabled,
    )
    validate_outcome_records(
        resolved_records_root,
        repo_root,
        skip_schema,
        skip_linkage,
        verbose,
        results,
        metrics_enabled,
    )
    validate_roadmap_records(
        resolved_records_root,
        repo_root,
        skip_schema,
        verbose,
        results,
        metrics_enabled,
    )
    return results


def print_summary(results: ValidationResults, records_root: Path) -> None:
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
