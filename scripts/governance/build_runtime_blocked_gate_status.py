#!/usr/bin/env python3
"""Build runtime-blocked gate status artifact from subcomponent cycle audit."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _to_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _load_audit(audit_path: Path) -> dict[str, Any] | None:
    if not audit_path.exists():
        return None
    try:
        payload = json.loads(audit_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if isinstance(payload, dict):
        return payload
    return None


def _build_disabled_payload(audit_path: Path) -> dict[str, Any]:
    return {
        "schema_version": "aas.runtime_blocked_gate_status.v1",
        "generated_at_utc": _now_utc(),
        "enforced": False,
        "source_artifact": str(audit_path),
        "runtime_blocked_component_count": 0,
        "runtime_blocked_components": [],
        "ok": True,
        "status": "ok",
        "warnings": ["runtime blocked gate check disabled"],
        "reasons": [],
    }


def _build_enabled_payload(
    *,
    audit_path: Path,
    enforced: bool,
    gate_exit: int,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "schema_version": "aas.runtime_blocked_gate_status.v1",
        "generated_at_utc": _now_utc(),
        "enforced": enforced,
        "source_artifact": str(audit_path),
        "runtime_blocked_component_count": 0,
        "runtime_blocked_components": [],
        "ok": True,
        "status": "ok",
        "warnings": [],
        "reasons": [],
    }

    audit = _load_audit(audit_path)
    if audit is None:
        if not audit_path.exists():
            payload["warnings"].append("subcomponent cycle audit artifact missing")
            if enforced:
                payload["ok"] = False
                payload["status"] = "failed"
                payload["reasons"].append("artifact_missing")
        else:
            payload["warnings"].append("subcomponent cycle audit artifact invalid")
            if enforced:
                payload["ok"] = False
                payload["status"] = "failed"
                payload["reasons"].append("artifact_invalid")
        return payload

    components = audit.get("runtime_blocked_components") or []
    if not isinstance(components, list):
        components = []
    normalized_components = [str(item) for item in components]
    count = _to_int(
        audit.get("runtime_blocked_component_count"), len(normalized_components)
    )

    payload["runtime_blocked_components"] = normalized_components
    payload["runtime_blocked_component_count"] = count

    if not enforced and count > 0:
        payload["warnings"].append(
            f"runtime blockers present ({count}) while enforcement is disabled"
        )
    if not enforced and gate_exit != 0:
        payload["warnings"].append(f"subcomponent_cycle_audit_exit_{gate_exit}")

    if enforced:
        if gate_exit == 0 and count == 0:
            return payload
        payload["ok"] = False
        payload["status"] = "failed"
        if count > 0:
            payload["reasons"].append("runtime_blocked_components_present")
        if gate_exit not in (0, 2):
            payload["reasons"].append(f"command_exit_{gate_exit}")
        if gate_exit == 0 and count > 0:
            payload["reasons"].append("unexpected_zero_exit_with_blockers")

    return payload


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build runtime-blocked gate status JSON artifact."
    )
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--audit", type=Path, required=True)
    parser.add_argument("--enforced", action="store_true")
    parser.add_argument("--gate-exit", type=int, default=0)
    parser.add_argument("--disabled", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    if args.disabled:
        payload = _build_disabled_payload(args.audit)
    else:
        payload = _build_enabled_payload(
            audit_path=args.audit,
            enforced=bool(args.enforced),
            gate_exit=int(args.gate_exit),
        )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"wrote runtime blocked gate status: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
