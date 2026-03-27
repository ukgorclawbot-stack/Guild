#!/usr/bin/env python3
"""Build a governance evidence bundle from known diagnostics artifacts."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_OUTPUT = Path("artifacts/diagnostics/governance_evidence_bundle.json")

DEFAULT_ARTIFACTS = {
    "guardrails_status": "artifacts/diagnostics/governance_guardrails_status.json",
    "component_registry": "artifacts/diagnostics/governance_component_registry_validation.json",
    "capability_naming": "artifacts/diagnostics/governance_capability_naming_validation.json",
    "next_agent_prompt": "artifacts/diagnostics/governance_next_agent_prompt_validation.json",
    "capability_ratchet": "artifacts/diagnostics/governance_capability_ratchet_status.json",
    "step_back_telemetry": "artifacts/diagnostics/step_back_telemetry.json",
    "step_back_playbook_validation": "artifacts/diagnostics/step_back_playbook_validation.json",
    "handoff_continuity": "artifacts/diagnostics/handoff_continuity_drill.json",
    "promotion_rollback_evidence": "artifacts/diagnostics/promotion_rollback_evidence.json",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build governance evidence bundle from diagnostics artifacts."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Output path (default: {DEFAULT_OUTPUT})",
    )
    parser.add_argument(
        "--artifact",
        action="append",
        default=[],
        help="Additional artifact mapping in key=path form (repeatable).",
    )
    parser.add_argument(
        "--require-all",
        action="store_true",
        help="Fail when any bundled artifact is missing.",
    )
    return parser.parse_args()


def _parse_extra_artifacts(items: list[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for item in items:
        if "=" not in item:
            raise ValueError(f"invalid --artifact (expected key=path): {item}")
        key, path = item.split("=", 1)
        key = key.strip()
        path = path.strip()
        if not key or not path:
            raise ValueError(f"invalid --artifact (empty key/path): {item}")
        out[key] = path
    return out


def _load_json(path: Path) -> dict[str, Any] | None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return payload if isinstance(payload, dict) else None


def main() -> int:
    args = parse_args()
    try:
        extras = _parse_extra_artifacts(args.artifact)
    except ValueError as exc:
        print(f"error: {exc}")
        return 2

    mapping = dict(DEFAULT_ARTIFACTS)
    mapping.update(extras)

    artifacts: dict[str, Any] = {}
    missing: list[str] = []
    invalid_json: list[str] = []

    for key, raw in mapping.items():
        path = Path(raw)
        resolved = path if path.is_absolute() else (Path.cwd() / path)
        if not resolved.exists():
            artifacts[key] = {"path": str(path), "exists": False}
            missing.append(key)
            continue
        payload = _load_json(resolved)
        if payload is None:
            artifacts[key] = {
                "path": str(path),
                "exists": True,
                "jsonValid": False,
            }
            invalid_json.append(key)
            continue
        artifacts[key] = {
            "path": str(path),
            "exists": True,
            "jsonValid": True,
            "schemaName": payload.get("schemaName"),
            "ok": payload.get("ok"),
        }

    ok = True
    if len(invalid_json) > 0:
        ok = False
    if args.require_all and len(missing) > 0:
        ok = False

    bundle = {
        "schemaName": "GovernanceEvidenceBundle",
        "schemaVersion": "1.0.0",
        "generatedUtc": datetime.now(timezone.utc).isoformat(),
        "requireAll": bool(args.require_all),
        "artifacts": artifacts,
        "missing": missing,
        "invalidJson": invalid_json,
        "ok": bool(ok),
    }

    out = args.output if args.output.is_absolute() else (Path.cwd() / args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(bundle, indent=2) + "\n", encoding="utf-8")

    print("governance-evidence-bundle")
    print(f"artifacts_total: {len(mapping)}")
    print(f"missing: {len(missing)}")
    print(f"invalid_json: {len(invalid_json)}")
    print(f"status: {'ok' if ok else 'failed'}")
    print(f"wrote: {out}")

    if ok:
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
