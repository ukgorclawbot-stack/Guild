#!/usr/bin/env python3
"""Guard lifecycle metadata when component maturity signals change."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from typing import Any


TRACKED_FIELDS = ("kind", "stability", "promotion_state")
LIFECYCLE_FIELDS = ("lifecycle_stage", "lifecycle_entered_utc")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Validate that lifecycle metadata is updated whenever maturity fields change."
        )
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root path.",
    )
    parser.add_argument(
        "--registry",
        type=Path,
        default=Path("config/governance/components.json"),
        help="Component registry path relative to repo root unless absolute.",
    )
    parser.add_argument(
        "--base-ref",
        default="HEAD",
        help="Git ref used as baseline for change comparison.",
    )
    parser.add_argument(
        "--base-registry",
        type=Path,
        help="Optional baseline registry JSON path (overrides --base-ref lookup).",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        help="Optional JSON report output path.",
    )
    return parser.parse_args()


def _resolve(repo_root: Path, path: Path) -> Path:
    return path if path.is_absolute() else (repo_root / path)


def _write_json(path: Path | None, payload: dict[str, Any]) -> None:
    if path is None:
        return
    out = path if path.is_absolute() else (Path.cwd() / path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _git(repo_root: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo_root), *args],
        text=True,
        capture_output=True,
        check=False,
    )


def _load_base_registry(
    repo_root: Path, base_ref: str, rel_registry_path: str
) -> dict[str, Any] | None:
    proc = _git(repo_root, ["show", f"{base_ref}:{rel_registry_path}"])
    if proc.returncode != 0:
        return None
    try:
        return json.loads(proc.stdout)
    except Exception:
        return None


def _component_index(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    components = payload.get("components", [])
    result: dict[str, dict[str, Any]] = {}
    if not isinstance(components, list):
        return result
    for item in components:
        if not isinstance(item, dict):
            continue
        cid = str(item.get("id", "")).strip()
        if cid:
            result[cid] = item
    return result


def main() -> int:
    args = parse_args()
    repo_root = args.repo_root.resolve()
    registry_path = _resolve(repo_root, args.registry)

    report: dict[str, Any] = {
        "schemaName": "LifecycleChangeGuard",
        "schemaVersion": "1.0.0",
        "repoRoot": str(repo_root),
        "registry": str(registry_path),
        "baseRef": args.base_ref,
        "checked": 0,
        "violations": [],
        "warnings": [],
        "ok": False,
    }

    if not registry_path.exists():
        report["violations"].append(f"registry missing: {registry_path}")
        _write_json(args.json_out, report)
        print("lifecycle-change-guard")
        print(f"violations: {len(report['violations'])}")
        print("status: failed")
        return 2

    rel_registry = str(registry_path.relative_to(repo_root)).replace("\\", "/")
    current_payload = json.loads(registry_path.read_text(encoding="utf-8"))
    if args.base_registry is not None:
        base_registry_path = _resolve(repo_root, args.base_registry)
        if not base_registry_path.exists():
            report["violations"].append(f"base registry missing: {base_registry_path}")
            _write_json(args.json_out, report)
            print("lifecycle-change-guard")
            print(f"violations: {len(report['violations'])}")
            print("status: failed")
            return 2
        base_payload = json.loads(base_registry_path.read_text(encoding="utf-8"))
    else:
        base_payload = _load_base_registry(repo_root, args.base_ref, rel_registry)

    current = _component_index(current_payload)
    base = _component_index(base_payload or {})

    if base_payload is None:
        report["warnings"].append(
            f"baseline not available at {args.base_ref}:{rel_registry}; running metadata completeness checks only"
        )

    for cid, comp in current.items():
        report["checked"] += 1
        missing_lifecycle = [
            field for field in LIFECYCLE_FIELDS if not str(comp.get(field, "")).strip()
        ]
        if missing_lifecycle:
            report["violations"].append(
                f"{cid}: missing lifecycle metadata fields: {', '.join(missing_lifecycle)}"
            )

        if cid not in base:
            continue

        previous = base[cid]
        tracked_changed = any(
            comp.get(field) != previous.get(field) for field in TRACKED_FIELDS
        )
        lifecycle_changed = any(
            comp.get(field) != previous.get(field) for field in LIFECYCLE_FIELDS
        )

        if tracked_changed and not lifecycle_changed:
            report["violations"].append(
                f"{cid}: changed {', '.join(TRACKED_FIELDS)} without updating lifecycle metadata"
            )

        if comp.get("lifecycle_stage") != previous.get("lifecycle_stage") and (
            comp.get("lifecycle_entered_utc") == previous.get("lifecycle_entered_utc")
        ):
            report["violations"].append(
                f"{cid}: lifecycle_stage changed without lifecycle_entered_utc bump"
            )

    report["ok"] = len(report["violations"]) == 0
    _write_json(args.json_out, report)

    print("lifecycle-change-guard")
    print(f"checked: {report['checked']}")
    print(f"warnings: {len(report['warnings'])}")
    print(f"violations: {len(report['violations'])}")
    if report["warnings"]:
        for warning in report["warnings"]:
            print(f"- warn: {warning}")
    if report["violations"]:
        for violation in report["violations"]:
            print(f"- violation: {violation}")
        print("status: failed")
        return 2

    print("status: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
