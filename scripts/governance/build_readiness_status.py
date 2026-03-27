#!/usr/bin/env python3
"""Build a consolidated orchestrator readiness artifact."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT_FOR_IMPORTS = Path(__file__).resolve().parents[2]
if str(REPO_ROOT_FOR_IMPORTS) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT_FOR_IMPORTS))

from core.chimera_manager import ChimeraManager

DEFAULT_TRANSPORT_DIAGNOSTICS = Path(
    "artifacts/diagnostics/usurper_transport_diagnostics.json"
)
DEFAULT_GOVERNANCE_STATUS = Path("artifacts/diagnostics/governance_guardrails_status.json")
DEFAULT_SINGLE_WRITER_STATUS = Path(
    "artifacts/diagnostics/single_writer_capability_status.json"
)
DEFAULT_JSON_OUT = Path("artifacts/diagnostics/readiness_status.json")
DEFAULT_REQUIRED_GOVERNANCE_CHECKS = (
    "component_registry",
    "next_agent_prompt",
    "step_back_playbooks",
    "host_control_policy_packs",
    "salvage_manifests",
    "library_consumption_contract",
    "single_writer_capability",
    "lifecycle_change_guard",
    "architecture_boundary",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Build readiness status from governance, single-writer, and transport diagnostics."
        )
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root path.",
    )
    parser.add_argument(
        "--transport-diagnostics",
        type=Path,
        default=DEFAULT_TRANSPORT_DIAGNOSTICS,
        help=f"Transport diagnostics JSON path (default: {DEFAULT_TRANSPORT_DIAGNOSTICS}).",
    )
    parser.add_argument(
        "--governance-status",
        type=Path,
        default=DEFAULT_GOVERNANCE_STATUS,
        help=f"Governance status JSON path (default: {DEFAULT_GOVERNANCE_STATUS}).",
    )
    parser.add_argument(
        "--single-writer-status",
        type=Path,
        default=DEFAULT_SINGLE_WRITER_STATUS,
        help=f"Single-writer status JSON path (default: {DEFAULT_SINGLE_WRITER_STATUS}).",
    )
    parser.add_argument(
        "--capability",
        default="game.command",
        help="Capability to evaluate from single-writer artifact (default: game.command).",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=DEFAULT_JSON_OUT,
        help=f"Readiness artifact output path (default: {DEFAULT_JSON_OUT}).",
    )
    return parser.parse_args()


def _resolve(root: Path, path: Path) -> Path:
    if path.is_absolute():
        return path
    return root / path


def _load_json(path: Path) -> tuple[Any | None, str | None]:
    if not path.exists():
        return None, "missing"
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except Exception:
        return None, "invalid_json"


def _extract_transport_diagnostics(raw: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(raw, dict):
        return {}
    candidate = raw.get("diagnostics")
    if isinstance(candidate, dict):
        return {
            str(name): dict(entry)
            for name, entry in candidate.items()
            if isinstance(entry, dict)
        }
    return {str(name): dict(entry) for name, entry in raw.items() if isinstance(entry, dict)}


def _find_single_writer_capability(raw: Any, capability: str) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    for entry in raw.get("capabilities") or []:
        if not isinstance(entry, dict):
            continue
        if str(entry.get("capability") or "") == capability:
            return entry
    return None


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main() -> int:
    args = parse_args()
    root = args.repo_root.resolve()

    transport_path = _resolve(root, args.transport_diagnostics)
    governance_path = _resolve(root, args.governance_status)
    single_writer_path = _resolve(root, args.single_writer_status)
    out_path = _resolve(root, args.json_out)

    warnings: list[str] = []
    errors: list[str] = []
    reasons: list[str] = []

    manager = ChimeraManager()
    required_confidence = float(manager.min_transport_confidence_for_synthesis)
    required_readiness = float(manager.min_transport_readiness_score_for_synthesis)

    transport_raw, transport_err = _load_json(transport_path)
    if transport_err:
        warnings.append(f"transport_diagnostics:{transport_err}")
    transport_diagnostics = _extract_transport_diagnostics(transport_raw)
    transport_readiness = manager.build_transport_readiness(transport_diagnostics)
    transport_gate = bool(
        transport_readiness.get("confidence", 0.0) >= required_confidence
        and transport_readiness.get("score", 0.0) >= required_readiness
    )
    if not transport_gate:
        reasons.append(
            "transport_readiness_gate_failed"
        )

    governance_raw, governance_err = _load_json(governance_path)
    governance_checks = {}
    if governance_err:
        warnings.append(f"governance_status:{governance_err}")
    elif not isinstance(governance_raw, dict):
        errors.append("governance_status:invalid_payload")
    else:
        governance_checks = governance_raw.get("checks") or {}

    failing_checks = [
        check
        for check in DEFAULT_REQUIRED_GOVERNANCE_CHECKS
        if not bool(governance_checks.get(check))
    ]
    governance_gate = len(failing_checks) == 0
    if not governance_gate:
        reasons.append("governance_checks_failed")

    single_writer_raw, single_writer_err = _load_json(single_writer_path)
    capability_entry = None
    if single_writer_err:
        warnings.append(f"single_writer_status:{single_writer_err}")
    else:
        capability_entry = _find_single_writer_capability(single_writer_raw, args.capability)
        if capability_entry is None:
            warnings.append(f"single_writer_status:capability_missing:{args.capability}")

    single_writer_gate = bool(capability_entry and capability_entry.get("ok"))
    if not single_writer_gate:
        reasons.append("single_writer_gate_failed")

    ready = bool(governance_gate and single_writer_gate and transport_gate)
    status = "GO" if ready else "NO-GO"

    payload: dict[str, Any] = {
        "schemaName": "OrchestratorReadinessStatus",
        "schemaVersion": "1.0.0",
        "generatedUtc": _now_utc(),
        "repoRoot": str(root),
        "inputs": {
            "transportDiagnostics": str(transport_path),
            "governanceStatus": str(governance_path),
            "singleWriterStatus": str(single_writer_path),
        },
        "transportReadiness": {
            **transport_readiness,
            "requiredConfidenceMin": required_confidence,
            "requiredReadinessScoreMin": required_readiness,
            "pass": transport_gate,
        },
        "governance": {
            "requiredChecks": list(DEFAULT_REQUIRED_GOVERNANCE_CHECKS),
            "failingChecks": failing_checks,
            "pass": governance_gate,
        },
        "singleWriter": {
            "capability": args.capability,
            "entry": capability_entry,
            "pass": single_writer_gate,
        },
        "recommendation": {
            "status": status,
            "ready": ready,
            "reasons": reasons,
        },
        "warnings": warnings,
        "errors": errors,
        "ok": len(errors) == 0,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    print("orchestrator-readiness-status")
    print(f"transport_gate: {str(transport_gate).lower()}")
    print(f"governance_gate: {str(governance_gate).lower()}")
    print(f"single_writer_gate: {str(single_writer_gate).lower()}")
    print(f"recommendation: {status}")
    print(f"warnings: {len(warnings)}")
    print(f"errors: {len(errors)}")
    print(f"wrote: {out_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
