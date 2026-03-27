#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator


@dataclass(frozen=True)
class CheckSpec:
    artifact: str
    schema: str


DEFAULT_CHECKS: tuple[CheckSpec, ...] = (
    CheckSpec(
        artifact="artifacts/diagnostics/composition_maelstrom_cp4a_collector_status.json",
        schema="scripts/governance/schemas/composition_maelstrom_cp4a_collector_status.schema.json",
    ),
    CheckSpec(
        artifact="artifacts/diagnostics/composition_maelstrom_cp4a_blocker_snapshot.json",
        schema="scripts/governance/schemas/composition_maelstrom_cp4a_blocker_snapshot.schema.json",
    ),
    CheckSpec(
        artifact="artifacts/diagnostics/composition_maelstrom_doc_consistency_status.json",
        schema="scripts/governance/schemas/composition_maelstrom_doc_consistency_status.schema.json",
    ),
    CheckSpec(
        artifact="artifacts/diagnostics/composition_maelstrom_cp3_canary_snapshot_latest.json",
        schema="scripts/governance/schemas/composition_maelstrom_cp3_canary_snapshot.schema.json",
    ),
    CheckSpec(
        artifact="artifacts/diagnostics/cp4a_evidence_refresh_loop_latest.json",
        schema="scripts/governance/schemas/cp4a_evidence_refresh_loop_status.schema.json",
    ),
    CheckSpec(
        artifact="artifacts/diagnostics/cp4a_evidence_refresh_since_last_run.json",
        schema="scripts/governance/schemas/cp4a_evidence_refresh_since_last_run.schema.json",
    ),
)

PROBE_CHECK = CheckSpec(
    artifact="artifacts/diagnostics/composition_maelstrom_cp4a_collector_status_rollback_probe.tmp.json",
    schema="scripts/governance/schemas/composition_maelstrom_cp4a_collector_status.schema.json",
)


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve(root: Path, path: str) -> Path:
    candidate = Path(path)
    if candidate.is_absolute():
        return candidate
    return root / candidate


def _load_json(path: Path) -> tuple[Any, str | None]:
    if not path.exists():
        return None, "missing"
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except Exception:
        return None, "invalid_json"


def _validation_errors(payload: Any, schema: Any) -> list[str]:
    validator = Draft202012Validator(schema)
    messages: list[str] = []
    for err in sorted(validator.iter_errors(payload), key=lambda x: list(x.path)):
        path = ".".join(str(p) for p in err.path)
        if path:
            messages.append(f"{path}: {err.message}")
        else:
            messages.append(err.message)
    return messages


def _parse_checks(raw_checks: list[str] | None) -> list[CheckSpec]:
    if not raw_checks:
        return list(DEFAULT_CHECKS)

    checks: list[CheckSpec] = []
    for item in raw_checks:
        if "=" not in item:
            raise ValueError(f"invalid --check value (expected artifact=schema): {item}")
        artifact, schema = item.split("=", 1)
        artifact = artifact.strip()
        schema = schema.strip()
        if not artifact or not schema:
            raise ValueError(f"invalid --check value (empty side): {item}")
        checks.append(CheckSpec(artifact=artifact, schema=schema))
    return checks


def _append_optional_probe_check(root: Path, checks: list[CheckSpec]) -> list[CheckSpec]:
    probe_artifact = _resolve(root, PROBE_CHECK.artifact)
    if not probe_artifact.exists():
        return checks
    for check in checks:
        if check.artifact == PROBE_CHECK.artifact:
            return checks
    return [*checks, PROBE_CHECK]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate composition/maelstrom CP4-A JSON artifacts against schemas."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root path.",
    )
    parser.add_argument(
        "--check",
        action="append",
        help="Optional override check in form artifact_path=schema_path. Repeatable.",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=Path(
            "artifacts/diagnostics/composition_maelstrom_artifact_schema_validation_status.json"
        ),
        help="JSON report output path.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail when warnings are present (e.g. missing artifacts).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = args.repo_root.resolve()

    try:
        checks = _parse_checks(args.check)
    except ValueError as exc:
        raise SystemExit(str(exc))
    if args.check is None:
        checks = _append_optional_probe_check(root, checks)

    warnings: list[str] = []
    errors: list[str] = []
    results: list[dict[str, Any]] = []

    for check in checks:
        artifact_path = _resolve(root, check.artifact)
        schema_path = _resolve(root, check.schema)

        schema_payload, schema_err = _load_json(schema_path)
        if schema_err:
            errors.append(f"{check.schema}:{schema_err}")
            results.append(
                {
                    "artifact": str(artifact_path),
                    "schema": str(schema_path),
                    "status": "schema_error",
                    "errors": [schema_err],
                }
            )
            continue

        artifact_payload, artifact_err = _load_json(artifact_path)
        if artifact_err:
            warnings.append(f"{check.artifact}:{artifact_err}")
            results.append(
                {
                    "artifact": str(artifact_path),
                    "schema": str(schema_path),
                    "status": "artifact_missing",
                    "warnings": [artifact_err],
                }
            )
            continue

        failures = _validation_errors(artifact_payload, schema_payload)
        if failures:
            errors.extend(f"{check.artifact}:{msg}" for msg in failures)
            results.append(
                {
                    "artifact": str(artifact_path),
                    "schema": str(schema_path),
                    "status": "invalid",
                    "errors": failures,
                }
            )
            continue

        results.append(
            {
                "artifact": str(artifact_path),
                "schema": str(schema_path),
                "status": "valid",
                "errors": [],
            }
        )

    ok = len(errors) == 0 and len(warnings) == 0
    payload: dict[str, Any] = {
        "schemaName": "CompositionMaelstromArtifactSchemaValidationStatus",
        "schemaVersion": "1.0.0",
        "generatedUtc": _now_utc(),
        "repoRoot": str(root),
        "checkCount": len(checks),
        "results": results,
        "warnings": warnings,
        "errors": errors,
        "ok": ok,
    }

    out_path = args.json_out if args.json_out.is_absolute() else (root / args.json_out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    print("composition-maelstrom-artifact-schema-validation")
    print(f"json_report: {out_path}")
    print(f"checks: {len(checks)}")
    print(f"warnings: {len(warnings)}")
    print(f"errors: {len(errors)}")
    print(f"status: {'ok' if ok else 'degraded'}")

    if errors:
        return 2
    if args.strict and warnings:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
