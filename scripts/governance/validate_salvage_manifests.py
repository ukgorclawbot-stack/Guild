#!/usr/bin/env python3
"""Validate salvage manifests for provenance/license/risk governance."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

DEFAULT_MANIFESTS = Path("scripts/governance/salvage_manifests.json")
DEFAULT_SCHEMA = Path("scripts/governance/schemas/salvage_manifests.schema.json")
DEFAULT_JSON_OUT = Path("artifacts/diagnostics/salvage_manifest_validation.json")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate salvage manifests against schema and governance semantics."
    )
    parser.add_argument(
        "--manifests",
        type=Path,
        default=DEFAULT_MANIFESTS,
        help=f"Salvage manifest bundle JSON path (default: {DEFAULT_MANIFESTS}).",
    )
    parser.add_argument(
        "--schema",
        type=Path,
        default=DEFAULT_SCHEMA,
        help=f"Schema path (default: {DEFAULT_SCHEMA}).",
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


def _resolve(path: Path) -> Path:
    if path.is_absolute():
        return path
    return Path.cwd() / path


def _read_json(path: Path) -> tuple[Any | None, str | None]:
    if not path.exists():
        return None, "missing"
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except Exception:
        return None, "invalid_json"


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


def _semantic_validate(manifests: list[dict[str, Any]]) -> tuple[list[str], list[str]]:
    warnings: list[str] = []
    errors: list[str] = []

    seen_manifest_ids: set[str] = set()
    seen_module_names: set[str] = set()

    for idx, manifest in enumerate(manifests):
        label = f"manifests[{idx}]"
        manifest_id = str(manifest.get("manifest_id") or "").strip()
        module_name = str(manifest.get("module_name") or "").strip().lower()
        risk_class = str(manifest.get("risk_class") or "").strip().upper()
        promotion_state = str(manifest.get("promotion_state") or "").strip().lower()

        license_info = manifest.get("license")
        provenance = manifest.get("provenance")

        license_id = ""
        license_approved = False
        if isinstance(license_info, dict):
            license_id = str(license_info.get("id") or "").strip()
            license_approved = bool(license_info.get("approved", False))

        provenance_level = ""
        provenance_evidence = ""
        if isinstance(provenance, dict):
            provenance_level = str(provenance.get("level") or "").strip().lower()
            provenance_evidence = str(provenance.get("evidence") or "").strip()

        if manifest_id in seen_manifest_ids:
            errors.append(f"{label}: duplicate manifest_id '{manifest_id}'")
        if module_name in seen_module_names:
            warnings.append(f"{label}: duplicate module_name '{module_name}'")
        if manifest_id:
            seen_manifest_ids.add(manifest_id)
        if module_name:
            seen_module_names.add(module_name)

        if promotion_state == "active" and not license_approved:
            errors.append(
                f"{label}: active manifest requires license.approved=true"
            )
        if risk_class in {"R2", "R3"} and provenance_level in {"none", "basic", ""}:
            errors.append(
                f"{label}: {risk_class} manifest requires provenance level verified/attested"
            )
        if provenance_level == "attested" and not provenance_evidence:
            warnings.append(f"{label}: attested provenance missing evidence path")
        if not license_id or license_id.upper() in {"NOASSERTION", "NONE"}:
            warnings.append(f"{label}: license id is non-specific ({license_id or 'missing'})")

    return warnings, errors


def main() -> int:
    args = parse_args()
    manifests_path = _resolve(args.manifests)
    schema_path = _resolve(args.schema)
    out_path = _resolve(args.json_out)

    warnings: list[str] = []
    errors: list[str] = []
    manifest_count = 0

    schema_payload, schema_err = _read_json(schema_path)
    if schema_err:
        errors.append(f"schema:{schema_err}")
    else:
        payload, payload_err = _read_json(manifests_path)
        if payload_err:
            errors.append(f"manifests:{payload_err}")
        elif payload is None:
            errors.append("manifests:invalid_payload")
        else:
            schema_violations = _schema_errors(payload, schema_payload)
            errors.extend(schema_violations)

            manifests = payload.get("manifests", []) if isinstance(payload, dict) else []
            normalized = [item for item in manifests if isinstance(item, dict)]
            manifest_count = len(normalized)

            if not schema_violations:
                semantic_warnings, semantic_errors = _semantic_validate(normalized)
                warnings.extend(semantic_warnings)
                errors.extend(semantic_errors)

    ok = len(errors) == 0
    report = {
        "schemaName": "SalvageManifestValidationResult",
        "schemaVersion": "1.0.0",
        "generatedUtc": datetime.now(timezone.utc).isoformat(),
        "source": str(args.manifests),
        "schema": str(args.schema),
        "manifestCount": manifest_count,
        "warnings": warnings,
        "errors": errors,
        "ok": ok,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print("salvage-manifest-validate")
    print(f"source: {manifests_path}")
    print(f"schema: {schema_path}")
    print(f"manifests: {manifest_count}")
    print(f"warnings: {len(warnings)}")
    print(f"errors: {len(errors)}")
    print(f"status: {'ok' if ok else 'failed'}")
    print(f"wrote: {out_path}")

    if ok or args.report_only:
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
