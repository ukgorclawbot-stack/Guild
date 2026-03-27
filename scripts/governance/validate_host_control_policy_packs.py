#!/usr/bin/env python3
"""Validate governance host-control policy packs."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

DEFAULT_POLICY_PACKS = Path("scripts/governance/host_control_policy_packs.json")
DEFAULT_SCHEMA = Path("scripts/governance/schemas/host_control_policy_packs.schema.json")
DEFAULT_JSON_OUT = Path("artifacts/diagnostics/host_control_policy_pack_validation.json")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate host-control policy packs against governance schema."
    )
    parser.add_argument(
        "--policy-packs",
        type=Path,
        default=DEFAULT_POLICY_PACKS,
        help=f"Host policy pack JSON path (default: {DEFAULT_POLICY_PACKS}).",
    )
    parser.add_argument(
        "--schema",
        type=Path,
        default=DEFAULT_SCHEMA,
        help=f"JSON schema path (default: {DEFAULT_SCHEMA}).",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=DEFAULT_JSON_OUT,
        help=f"Validation report output path (default: {DEFAULT_JSON_OUT}).",
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="Always return success (writes warnings/errors in report).",
    )
    return parser.parse_args()


def _read_json(path: Path) -> tuple[Any | None, str | None]:
    if not path.exists():
        return None, "missing"
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except Exception:
        return None, "invalid_json"


def _to_path(path: Path) -> Path:
    if path.is_absolute():
        return path
    return Path.cwd() / path


def _schema_errors(payload: Any, schema: Any) -> list[str]:
    validator = Draft202012Validator(schema)
    messages: list[str] = []
    for err in sorted(validator.iter_errors(payload), key=lambda x: list(x.path)):
        location = ".".join(str(p) for p in err.path)
        if location:
            messages.append(f"{location}: {err.message}")
        else:
            messages.append(err.message)
    return messages


def _semantic_errors(policy_packs: list[dict[str, Any]]) -> list[str]:
    errors: list[str] = []
    seen_policy_ids: set[str] = set()
    seen_host_classes: set[str] = set()

    for index, pack in enumerate(policy_packs):
        policy_id = str(pack.get("policy_id") or "").strip()
        host_class = str(pack.get("host_class") or "").strip().lower()
        index_label = f"policy_packs[{index}]"

        if policy_id in seen_policy_ids:
            errors.append(f"{index_label}: duplicate policy_id '{policy_id}'")
        if host_class in seen_host_classes:
            errors.append(f"{index_label}: duplicate host_class '{host_class}'")

        if policy_id:
            seen_policy_ids.add(policy_id)
        if host_class:
            seen_host_classes.add(host_class)

    return errors


def _semantic_warnings(policy_packs: list[dict[str, Any]]) -> list[str]:
    warnings: list[str] = []

    for index, pack in enumerate(policy_packs):
        allowed = [str(item).strip().lower() for item in pack.get("allowed_transports") or []]
        require_signed = bool(pack.get("require_signed_bridge", False))
        index_label = f"policy_packs[{index}]"
        if require_signed and "extension_bridge" not in allowed:
            warnings.append(
                f"{index_label}: require_signed_bridge=true but extension_bridge transport is not allowlisted"
            )

    return warnings


def main() -> int:
    args = parse_args()
    policy_path = _to_path(args.policy_packs)
    schema_path = _to_path(args.schema)
    out_path = _to_path(args.json_out)

    warnings: list[str] = []
    errors: list[str] = []
    policy_count = 0

    schema_payload, schema_error = _read_json(schema_path)
    if schema_error:
        errors.append(f"schema:{schema_error}")
        source_payload = None
    else:
        source_payload, source_error = _read_json(policy_path)
        if source_error:
            errors.append(f"policy_packs:{source_error}")
        elif source_payload is None:
            errors.append("policy_packs:invalid_payload")
        else:
            schema_violations = _schema_errors(source_payload, schema_payload)
            errors.extend(schema_violations)
            packs = source_payload.get("policy_packs", []) if isinstance(source_payload, dict) else []
            policy_packs = [item for item in packs if isinstance(item, dict)]
            policy_count = len(policy_packs)
            if not schema_violations:
                errors.extend(_semantic_errors(policy_packs))
                warnings.extend(_semantic_warnings(policy_packs))

    ok = not errors
    report = {
        "schemaName": "HostControlPolicyPackValidationResult",
        "schemaVersion": "1.0.0",
        "generatedUtc": datetime.now(timezone.utc).isoformat(),
        "source": str(args.policy_packs),
        "schema": str(args.schema),
        "policyPackCount": policy_count,
        "warnings": warnings,
        "errors": errors,
        "ok": ok,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print("host-control-policy-pack-validate")
    print(f"source: {policy_path}")
    print(f"schema: {schema_path}")
    print(f"policy_packs: {policy_count}")
    print(f"warnings: {len(warnings)}")
    print(f"errors: {len(errors)}")
    print(f"status: {'ok' if ok else 'failed'}")
    print(f"wrote: {out_path}")

    if ok or args.report_only:
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
