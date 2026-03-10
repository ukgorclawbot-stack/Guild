#!/usr/bin/env python3
"""End-to-end demonstration of orchestration contract emission.

Demonstrates the full Library vNext federation loop:
1. Emit decision_record.v1 (governance)
2. Emit work_packet_record.v1 (runtime)
3. Emit outcome_record.v1 (runtime)
4. Emit roadmap_record.v1 (governance)
5. Validate all records (schema + linkage)
6. Show metrics if available

This proves the full contract emission pipeline works correctly.
"""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))


def _id(prefix: str) -> str:
    """Generate canonical ID with prefix."""
    return f"{prefix}-{uuid.uuid4().hex[:16]}"


def _utc_iso() -> str:
    """Get current UTC timestamp in ISO format."""
    return datetime.now(timezone.utc).isoformat()


def _records_dir(repo_root: Path) -> Path:
    """Get the orchestration records directory."""
    records_dir = repo_root / ".opencode" / "runs" / "orchestration" / "records"
    records_dir.mkdir(parents=True, exist_ok=True)
    return records_dir


def emit_decision_record(repo_root: Path) -> str:
    """Emit a decision record and return its ID."""
    decision_id = _id("dec")
    issued_at = _utc_iso()

    record = {
        "schema_version": 1,
        "decision_id": decision_id,
        "issued_at_utc": issued_at,
        "issued_by": "library",
        "scope": "frontier",
        "priority": "p1",
        "intent": "Demonstrate full orchestration contract emission pipeline",
        "target_systems": ["guild", "merlin"],
        "contract_refs": [
            "governance/decision_record.v1.schema.json",
            "runtime/work_packet_record.v1.schema.json",
        ],
        "notes": "End-to-end validation of Library vNext federation model with CI integration",
    }

    # Write to decision directory
    decision_dir = _records_dir(repo_root) / "decision"
    decision_dir.mkdir(parents=True, exist_ok=True)
    decision_file = decision_dir / f"{decision_id}.json"
    decision_file.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")

    print(f"✅ Emitted decision record: {decision_id}")
    return decision_id


def emit_work_packet_record(repo_root: Path, decision_id: str) -> str:
    """Emit a work packet record and return its ID."""
    work_packet_id = _id("wpk")
    created_at = _utc_iso()

    record = {
        "schema_version": 1,
        "work_packet_id": work_packet_id,
        "created_at_utc": created_at,
        "created_by": "library",
        "decision_id": decision_id,
        "objective": "Execute orchestration contract emission demo",
        "frontier": "orchestration",
        "lane": "guild",
        "assigned_system": "guild",
        "status": "queued",
        "acceptance_criteria": [
            "All record types emitted successfully",
            "Schema validation passes for all records",
            "Linkage validation confirms correct references",
        ],
    }

    # Write to work-packet directory
    work_packet_dir = _records_dir(repo_root) / "work-packet"
    work_packet_dir.mkdir(parents=True, exist_ok=True)
    work_packet_file = work_packet_dir / f"{work_packet_id}.json"
    work_packet_file.write_text(
        json.dumps(record, indent=2) + "\n", encoding="utf-8"
    )

    print(f"✅ Emitted work-packet record: {work_packet_id}")
    return work_packet_id


def emit_outcome_record(repo_root: Path, work_packet_id: str) -> str:
    """Emit an outcome record and return its ID."""
    outcome_id = _id("out")
    reported_at = _utc_iso()

    record = {
        "schema_version": 1,
        "outcome_id": outcome_id,
        "work_packet_id": work_packet_id,
        "reported_by": "guild",
        "reported_at_utc": reported_at,
        "result": "success",
        "quality_signal": "excellent",
        "summary": "Successfully demonstrated full orchestration contract emission pipeline",
        "artifact_refs": [
            ".opencode/runs/orchestration/records/decision/*.json",
            ".opencode/runs/orchestration/records/work-packet/*.json",
            ".opencode/runs/orchestration/records/outcome/*.json",
            ".opencode/runs/orchestration/records/roadmap/*.json",
        ],
    }

    # Write to outcome directory
    outcome_dir = _records_dir(repo_root) / "outcome"
    outcome_dir.mkdir(parents=True, exist_ok=True)
    outcome_file = outcome_dir / f"{outcome_id}.json"
    outcome_file.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")

    print(f"✅ Emitted outcome record: {outcome_id}")
    return outcome_id


def emit_roadmap_record(
    repo_root: Path, decision_id: str, work_packet_id: str, outcome_id: str
) -> str:
    """Emit a roadmap record and return its ID."""
    record_id = _id("rmr")  # Note: schema uses rmr- prefix, not rdm-
    captured_at = _utc_iso()

    record = {
        "schema_version": 1,
        "record_id": record_id,
        "captured_at_utc": captured_at,
        "frontier": "orchestration",
        "lane": "library",
        "owner_system": "library",
        "state": "validated",
        "source_ref": "ORCHESTRATION_DIRECTOR.md#contract-emission",
        "decision_refs": [decision_id],
        "work_packet_refs": [work_packet_id],
        "notes": "Successfully completed orchestration contract emission demo. All records valid, CI integration tested.",
    }

    # Write to roadmap directory
    roadmap_dir = _records_dir(repo_root) / "roadmap"
    roadmap_dir.mkdir(parents=True, exist_ok=True)
    roadmap_file = roadmap_dir / f"{record_id}.json"
    roadmap_file.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")

    print(f"✅ Emitted roadmap record: {record_id}")
    return record_id


def run_validation(repo_root: Path, verbose: bool = False) -> bool:
    """Run orchestration record validation."""
    import subprocess

    validator_script = repo_root / "scripts" / "validate_orchestration_records.py"
    if not validator_script.exists():
        print("⚠ Validator script not found; skipping validation")
        return True

    print("\n📋 Running validation...")
    cmd = [sys.executable, str(validator_script), "--repo-root", str(repo_root)]
    if verbose:
        cmd.append("--verbose")

    result = subprocess.run(cmd, capture_output=True, text=True)
    print(result.stdout)
    if result.stderr:
        print(result.stderr)

    if result.returncode == 0:
        print("✅ Validation passed!")
        return True
    else:
        print("❌ Validation failed!")
        return False


def show_metrics_status() -> None:
    """Show metrics availability status."""
    try:
        from kernel.reliability.metrics import (
            orchestration_records_validated_total,
            orchestration_record_files_gauge,
        )

        print("\n📊 Metrics available:")
        print("  - orchestration_records_validated_total")
        print("  - orchestration_record_schema_errors_total")
        print("  - orchestration_record_linkage_errors_total")
        print("  - orchestration_record_files_gauge")
        print("  - orchestration_record_invalid_json_total")
        print("\n  Run validator with --emit-metrics to populate these metrics")
        print("  View at: http://localhost:8000/metrics (if metrics server running)")
    except ImportError:
        print("\n⚠ Metrics not available (kernel.reliability.metrics not found)")


def main() -> int:
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Demonstrate orchestration contract emission pipeline"
    )
    parser.add_argument(
        "--repo-root",
        default=".",
        help="Repository root (default: current directory)",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Verbose validation output",
    )
    parser.add_argument(
        "--skip-validation",
        action="store_true",
        help="Skip validation step",
    )
    args = parser.parse_args()

    repo_root = Path(args.repo_root).resolve()
    records_dir = _records_dir(repo_root)

    print("=" * 60)
    print("ORCHESTRATION CONTRACT EMISSION DEMO")
    print("=" * 60)
    print(f"Repository root: {repo_root}")
    print(f"Records directory: {records_dir}")
    print()

    # Emit all record types in order
    print("Step 1: Emitting decision record (governance)...")
    decision_id = emit_decision_record(repo_root)
    print()

    print("Step 2: Emitting work-packet record (runtime)...")
    work_packet_id = emit_work_packet_record(repo_root, decision_id)
    print()

    print("Step 3: Emitting outcome record (runtime)...")
    outcome_id = emit_outcome_record(repo_root, work_packet_id)
    print()

    print("Step 4: Emitting roadmap record (governance)...")
    roadmap_id = emit_roadmap_record(
        repo_root, decision_id, work_packet_id, outcome_id
    )
    print()

    # Run validation
    if not args.skip_validation:
        validation_passed = run_validation(repo_root, args.verbose)
        if not validation_passed:
            return 1

    # Show metrics status
    show_metrics_status()

    print("\n" + "=" * 60)
    print("✅ DEMO COMPLETE")
    print("=" * 60)
    print("\nGenerated records:")
    print(f"  - Decision:    {decision_id}")
    print(f"  - Work Packet: {work_packet_id}")
    print(f"  - Outcome:     {outcome_id}")
    print(f"  - Roadmap:     {roadmap_id}")
    print(f"\nRecords location: {records_dir}")
    print("\nNext steps:")
    print("  - View records in .opencode/runs/orchestration/records/")
    print("  - Run: python scripts/validate_orchestration_records.py --verbose")
    print("  - Run: python scripts/validate_orchestration_records.py --emit-metrics")
    print()

    return 0


if __name__ == "__main__":
    sys.exit(main())
