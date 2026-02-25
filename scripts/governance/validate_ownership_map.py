#!/usr/bin/env python3
"""Validate hybrid federation ownership surface map structure."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ALLOWED_CLASSIFICATIONS = {"canonical", "consumer_pointer", "mirror"}
ALLOWED_PHASE_VALUES = {"warn_only", "fail_new_violations", "fail_all_violations"}

REQUIRED_TOP_LEVEL_KEYS = {
    "schema_version",
    "generated_utc",
    "description",
    "principles",
    "owners",
    "surfaces",
    "write_policies",
    "exceptions",
    "enforcement_plan",
    "planned_validators",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate ownership_map.json structure and references."
    )
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument(
        "--map",
        type=Path,
        default=Path("config/governance/ownership_map.json"),
        help="Ownership map path.",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=Path("artifacts/diagnostics/ownership_map_status.json"),
        help="Validation report output path.",
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="Always return success while still writing warnings/errors.",
    )
    return parser.parse_args()


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve(repo_root: Path, path: Path) -> Path:
    return path if path.is_absolute() else (repo_root / path)


def _is_non_empty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def evaluate(repo_root: Path, map_path: Path) -> dict[str, Any]:
    warnings: list[str] = []
    errors: list[str] = []
    checks: dict[str, Any] = {
        "top_level_keys": False,
        "owners": False,
        "surfaces": False,
        "write_policies": False,
        "enforcement_plan": False,
        "planned_validators": False,
        "source_of_truth": False,
    }

    payload: dict[str, Any] | None = None
    if not map_path.exists():
        errors.append(f"ownership_map_missing:{map_path}")
    else:
        try:
            payload = json.loads(map_path.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"ownership_map_invalid_json:{type(exc).__name__}:{exc}")

    if payload is not None and not errors:
        if not isinstance(payload, dict):
            errors.append("ownership_map_invalid_root_type")
        else:
            missing_keys = sorted(REQUIRED_TOP_LEVEL_KEYS - set(payload.keys()))
            if missing_keys:
                errors.extend(f"missing_top_level_key:{key}" for key in missing_keys)
            else:
                checks["top_level_keys"] = True

            if not _is_non_empty_string(payload.get("schema_version")):
                errors.append("schema_version:expected_non_empty_string")

        principles = payload.get("principles")
        if not isinstance(principles, list) or not principles:
            errors.append("principles:expected_non_empty_array")
        elif any(not _is_non_empty_string(item) for item in principles):
            errors.append("principles:all_entries_must_be_non_empty_strings")

        owners = payload.get("owners")
        owner_ids: set[str] = set()
        if not isinstance(owners, dict) or not owners:
            errors.append("owners:expected_non_empty_object")
        else:
            checks["owners"] = True
            for owner_id, owner_obj in owners.items():
                owner_ids.add(str(owner_id))
                if not isinstance(owner_obj, dict):
                    errors.append(f"owners.{owner_id}:expected_object")
                    continue
                if not _is_non_empty_string(owner_obj.get("label")):
                    errors.append(f"owners.{owner_id}.label:expected_non_empty_string")
                if not _is_non_empty_string(owner_obj.get("responsibility")):
                    errors.append(
                        f"owners.{owner_id}.responsibility:expected_non_empty_string"
                    )

        write_policies = payload.get("write_policies")
        write_policy_ids: set[str] = set()
        if not isinstance(write_policies, dict) or not write_policies:
            errors.append("write_policies:expected_non_empty_object")
        else:
            checks["write_policies"] = True
            for policy_id, policy_obj in write_policies.items():
                write_policy_ids.add(str(policy_id))
                if not isinstance(policy_obj, dict):
                    errors.append(f"write_policies.{policy_id}:expected_object")
                    continue
                allowed_roles = policy_obj.get("allowed_roles")
                if not isinstance(allowed_roles, list) or not allowed_roles:
                    errors.append(
                        f"write_policies.{policy_id}.allowed_roles:expected_non_empty_array"
                    )
                elif any(not _is_non_empty_string(role) for role in allowed_roles):
                    errors.append(
                        f"write_policies.{policy_id}.allowed_roles:all_entries_must_be_non_empty_strings"
                    )
                required_metadata = policy_obj.get("required_metadata")
                if required_metadata is not None:
                    if not isinstance(required_metadata, list) or any(
                        not _is_non_empty_string(item) for item in required_metadata
                    ):
                        errors.append(
                            f"write_policies.{policy_id}.required_metadata:expected_array_of_non_empty_strings"
                        )

        surfaces = payload.get("surfaces")
        surface_ids: set[str] = set()
        if not isinstance(surfaces, list) or not surfaces:
            errors.append("surfaces:expected_non_empty_array")
        else:
            checks["surfaces"] = True
            for idx, surface in enumerate(surfaces, start=1):
                label = f"surfaces[{idx}]"
                if not isinstance(surface, dict):
                    errors.append(f"{label}:expected_object")
                    continue

                sid = str(surface.get("id", "")).strip()
                if not sid:
                    errors.append(f"{label}.id:expected_non_empty_string")
                elif sid in surface_ids:
                    errors.append(f"duplicate_surface_id:{sid}")
                else:
                    surface_ids.add(sid)

                owner = str(surface.get("owner", "")).strip()
                if not owner:
                    errors.append(f"{sid or label}.owner:expected_non_empty_string")
                elif owner_ids and owner not in owner_ids:
                    errors.append(f"{sid or label}.owner:unknown_owner:{owner}")

                classification = str(surface.get("classification", "")).strip()
                if classification not in ALLOWED_CLASSIFICATIONS:
                    errors.append(
                        f"{sid or label}.classification:invalid:{classification or '<empty>'}"
                    )

                path_globs = surface.get("path_globs")
                if not isinstance(path_globs, list) or not path_globs:
                    errors.append(f"{sid or label}.path_globs:expected_non_empty_array")
                elif any(not _is_non_empty_string(item) for item in path_globs):
                    errors.append(
                        f"{sid or label}.path_globs:all_entries_must_be_non_empty_strings"
                    )

                write_policy = str(surface.get("write_policy", "")).strip()
                if not write_policy:
                    errors.append(
                        f"{sid or label}.write_policy:expected_non_empty_string"
                    )
                elif write_policy_ids and write_policy not in write_policy_ids:
                    errors.append(
                        f"{sid or label}.write_policy:unknown_policy:{write_policy}"
                    )

                constraints = surface.get("constraints")
                if constraints is not None:
                    if not isinstance(constraints, list) or any(
                        not _is_non_empty_string(item) for item in constraints
                    ):
                        errors.append(
                            f"{sid or label}.constraints:expected_array_of_non_empty_strings"
                        )

        exceptions = payload.get("exceptions")
        if not isinstance(exceptions, dict):
            errors.append("exceptions:expected_object")
        else:
            requirements = exceptions.get("requirements")
            if not isinstance(requirements, list) or any(
                not _is_non_empty_string(item) for item in requirements
            ):
                errors.append(
                    "exceptions.requirements:expected_array_of_non_empty_strings"
                )

        plan = payload.get("enforcement_plan")
        if not isinstance(plan, dict):
            errors.append("enforcement_plan:expected_object")
        else:
            checks["enforcement_plan"] = True
            for key in ("phase_1", "phase_2", "phase_3"):
                value = plan.get(key)
                if value not in ALLOWED_PHASE_VALUES:
                    errors.append(
                        f"enforcement_plan.{key}:invalid:{value!r};allowed={sorted(ALLOWED_PHASE_VALUES)}"
                    )

        planned_validators = payload.get("planned_validators")
        if not isinstance(planned_validators, list) or not planned_validators:
            errors.append("planned_validators:expected_non_empty_array")
        else:
            checks["planned_validators"] = True
            for rel in planned_validators:
                if not _is_non_empty_string(rel):
                    errors.append(
                        "planned_validators:all_entries_must_be_non_empty_strings"
                    )
                    continue
                path = repo_root / str(rel)
                if not path.exists():
                    warnings.append(f"planned_validator_missing:{rel}")

        source_of_truth = payload.get("source_of_truth")
        if _is_non_empty_string(source_of_truth):
            checks["source_of_truth"] = True
            path = repo_root / str(source_of_truth)
            if not path.exists():
                warnings.append(f"source_of_truth_unavailable:{source_of_truth}")
        else:
            warnings.append("source_of_truth:missing_or_empty")

    return {
        "schemaName": "OwnershipSurfaceMapStatus",
        "schemaVersion": "1.0.0",
        "generatedUtc": _now_utc(),
        "mapPath": str(map_path),
        "checks": checks,
        "warnings": warnings,
        "errors": errors,
        "ok": len(errors) == 0,
    }


def main() -> int:
    args = parse_args()
    repo_root = args.repo_root.resolve()
    map_path = _resolve(repo_root, args.map)
    out_path = _resolve(repo_root, args.json_out)

    payload = evaluate(repo_root=repo_root, map_path=map_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    print("ownership-map-validate")
    print(f"map: {map_path}")
    print(f"warnings: {len(payload['warnings'])}")
    print(f"errors: {len(payload['errors'])}")
    print(f"status: {'ok' if payload['ok'] else 'failed'}")
    print(f"wrote: {out_path}")

    if payload["ok"] or args.report_only:
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
