#!/usr/bin/env python3
"""Validate governance component registry."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

ALLOWED_KINDS = {"core", "submodule", "adapter", "plugin", "experimental"}
ALLOWED_TIERS = {"tier0", "tier1", "tier2", "tier3", "tier4", "tier5"}
ALLOWED_RUNTIME = {"in_process", "out_of_process", "service"}
ALLOWED_STABILITY = {"experimental", "incubating", "stable", "deprecated"}
ALLOWED_PROMOTION = {"none", "candidate", "approved", "migrating", "completed"}

REQUIRED_FIELDS = {
    "id",
    "name",
    "kind",
    "tier",
    "repo_path",
    "owner",
    "gate_command",
    "runtime_model",
    "stability",
    "promotion_state",
    "contracts",
}


def _parse_rfc3339(value: str) -> bool:
    raw = str(value or "").strip()
    if not raw:
        return False
    try:
        datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate component governance registry"
    )
    parser.add_argument(
        "--registry",
        type=Path,
        default=Path("config/governance/components.json"),
        help="Path to component registry JSON",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repo root for path checks",
    )
    parser.add_argument(
        "--strict-paths",
        action="store_true",
        help="Fail when repo_path does not exist",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        help="Optional JSON report output path",
    )
    parser.add_argument(
        "--lifecycle-policy",
        type=Path,
        default=Path("config/governance/component_lifecycle_policy.json"),
        help="Lifecycle policy used to validate optional lifecycle_stage values.",
    )
    return parser.parse_args()


def write_report(path: Path | None, payload: dict[str, Any]) -> None:
    if path is None:
        return
    out = path
    if not out.is_absolute():
        out = Path.cwd() / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    args = parse_args()
    repo_root = args.repo_root.resolve()
    registry = (
        args.registry if args.registry.is_absolute() else (repo_root / args.registry)
    )

    report: dict[str, Any] = {
        "registry": str(registry),
        "strict_paths": bool(args.strict_paths),
        "components": 0,
        "warnings": [],
        "errors": [],
        "ok": False,
    }

    if not registry.exists():
        report["errors"].append(f"registry missing: {registry}")
        write_report(args.json_out, report)
        print(f"[error] registry missing: {registry}")
        return 2

    try:
        payload = json.loads(registry.read_text(encoding="utf-8"))
    except Exception as exc:
        report["errors"].append(f"invalid json: {exc}")
        write_report(args.json_out, report)
        print(f"[error] invalid json: {exc}")
        return 2

    lifecycle_policy = (
        args.lifecycle_policy
        if args.lifecycle_policy.is_absolute()
        else (repo_root / args.lifecycle_policy)
    )
    lifecycle_stages: set[str] = set()
    if lifecycle_policy.exists():
        try:
            lifecycle_payload = json.loads(lifecycle_policy.read_text(encoding="utf-8"))
            for item in lifecycle_payload.get("stages", []):
                if isinstance(item, dict):
                    sid = str(item.get("id", "")).strip()
                    if sid:
                        lifecycle_stages.add(sid)
        except Exception as exc:
            report["warnings"].append(
                f"lifecycle policy unreadable ({lifecycle_policy}): {exc}"
            )
    else:
        report["warnings"].append(f"lifecycle policy missing: {lifecycle_policy}")

    for key in ("schema_version", "generated_utc", "components"):
        if key not in payload:
            report["errors"].append(f"missing top-level key: {key}")

    components = payload.get("components")
    if not isinstance(components, list):
        report["errors"].append("components must be an array")
        write_report(args.json_out, report)
        print("[error] components must be an array")
        return 2

    ids: set[str] = set()
    successor_refs: list[tuple[str, str]] = []
    report["components"] = len(components)

    for idx, comp in enumerate(components, start=1):
        label = f"components[{idx}]"
        if not isinstance(comp, dict):
            report["errors"].append(f"{label} must be object")
            continue

        missing = sorted(REQUIRED_FIELDS - set(comp.keys()))
        for field in missing:
            report["errors"].append(f"{label} missing required field: {field}")

        cid = str(comp.get("id", "")).strip()
        if not cid:
            report["errors"].append(f"{label} has empty id")
        elif cid in ids:
            report["errors"].append(f"duplicate component id: {cid}")
        else:
            ids.add(cid)

        kind = comp.get("kind")
        if kind not in ALLOWED_KINDS:
            report["errors"].append(f"{cid or label} invalid kind: {kind}")

        tier = comp.get("tier")
        if tier not in ALLOWED_TIERS:
            report["errors"].append(f"{cid or label} invalid tier: {tier}")

        runtime = comp.get("runtime_model")
        if runtime not in ALLOWED_RUNTIME:
            report["errors"].append(f"{cid or label} invalid runtime_model: {runtime}")

        stability = comp.get("stability")
        if stability not in ALLOWED_STABILITY:
            report["errors"].append(f"{cid or label} invalid stability: {stability}")

        promotion = comp.get("promotion_state")
        if promotion not in ALLOWED_PROMOTION:
            report["errors"].append(
                f"{cid or label} invalid promotion_state: {promotion}"
            )

        lifecycle_stage = str(comp.get("lifecycle_stage", "")).strip()
        if lifecycle_stage:
            if lifecycle_stages and lifecycle_stage not in lifecycle_stages:
                report["errors"].append(
                    f"{cid or label} invalid lifecycle_stage: {lifecycle_stage}"
                )

        lifecycle_entered = str(comp.get("lifecycle_entered_utc", "")).strip()
        if lifecycle_entered and not _parse_rfc3339(lifecycle_entered):
            report["errors"].append(
                f"{cid or label} invalid lifecycle_entered_utc: {lifecycle_entered}"
            )

        successor = str(comp.get("successor_component_id", "")).strip()
        if successor:
            successor_refs.append((cid or label, successor))

        gate_command = str(comp.get("gate_command", "")).strip()
        if not gate_command:
            report["errors"].append(f"{cid or label} missing gate_command")
        elif "<" in gate_command or ">" in gate_command:
            report["warnings"].append(
                f"{cid} gate_command looks templated: {gate_command}"
            )

        contracts = comp.get("contracts")
        if not isinstance(contracts, list):
            report["errors"].append(f"{cid or label} contracts must be array")

        repo_path = str(comp.get("repo_path", "")).strip()
        if repo_path:
            abs_path = Path(repo_path)
            if not abs_path.is_absolute():
                abs_path = repo_root / repo_path
            if not abs_path.exists():
                msg = f"{cid or label} repo_path missing: {repo_path}"
                if args.strict_paths:
                    report["errors"].append(msg)
                else:
                    report["warnings"].append(msg)
        else:
            report["errors"].append(f"{cid or label} repo_path is empty")

        if promotion in {"candidate", "approved", "migrating"} and not comp.get(
            "notes"
        ):
            report["warnings"].append(
                f"{cid} has promotion_state={promotion} without notes"
            )

        if lifecycle_stage in {"deprecating", "sunsetting"} and not successor:
            report["warnings"].append(
                f"{cid or label} lifecycle_stage={lifecycle_stage} missing successor_component_id"
            )

    for source_id, successor_id in successor_refs:
        if successor_id not in ids:
            report["errors"].append(
                f"{source_id} successor_component_id not found in registry: {successor_id}"
            )

    ok = len(report["errors"]) == 0
    report["ok"] = ok
    write_report(args.json_out, report)

    print("component-registry-validate")
    print(f"registry: {registry}")
    print(f"components: {report['components']}")
    print(f"warnings: {len(report['warnings'])}")
    print(f"errors: {len(report['errors'])}")

    if report["warnings"]:
        for warning in report["warnings"]:
            print(f"- warn: {warning}")

    if report["errors"]:
        for error in report["errors"]:
            print(f"- error: {error}")
        return 2

    print("status: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
