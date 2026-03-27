#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


MANIFEST_PATTERNS = [
    "plugins/*/aas-plugin.json",
    "plugins/*/manifest.json",
    "Merlin/plugins/*/manifest.json",
    "Maelstrom/plugins/*/manifest.json",
    "Library/plugins/*/manifest.json",
    "Workbench/plugins/*/manifest.json",
    "MyFortress/plugins/*/manifest.json",
    "AndroidApp/plugins/*/manifest.json",
]


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _write_markdown(path: Path, payload: dict[str, Any]) -> None:
    lines: list[str] = []
    lines.append("# Single-Writer Capability Status (Latest)")
    lines.append("")
    lines.append(f"Generated UTC: {payload['generatedUtc']}")
    lines.append(f"Strict mode: `{str(payload['strictMode']).lower()}`")
    lines.append(f"Allow missing owners: `{str(payload['allowMissing']).lower()}`")
    lines.append(f"Overall status: **{'OK' if payload['ok'] else 'NOT OK'}**")
    lines.append("")
    lines.append("## Capability Results")
    lines.append("")
    lines.append("| Capability | Owner Count | Owners | Status |")
    lines.append("|---|---:|---|---|")

    for row in payload["capabilities"]:
        owners = ", ".join(row["owners"]) if row["owners"] else "-"
        lines.append(
            f"| `{row['capability']}` | {row['ownerCount']} | {owners} | `{row['status']}` |"
        )

    if payload["failReasons"]:
        lines.append("")
        lines.append("## Blocking Findings")
        lines.append("")
        for reason in payload["failReasons"]:
            lines.append(f"- `{reason}`")

    lines.append("")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def _iter_manifest_files(repo_root: Path) -> list[Path]:
    files: list[Path] = []
    for pattern in MANIFEST_PATTERNS:
        files.extend(sorted(repo_root.glob(pattern)))
    return files


def _extract_capabilities(manifest: dict[str, Any]) -> list[str]:
    out: list[str] = []
    capabilities = manifest.get("capabilities")
    if not isinstance(capabilities, list):
        return out
    for capability in capabilities:
        if isinstance(capability, dict):
            name = capability.get("name")
            if isinstance(name, str) and name.strip():
                out.append(name.strip())
        elif isinstance(capability, str) and capability.strip():
            out.append(capability.strip())
    return out


def _component_name(path: Path, manifest: dict[str, Any]) -> str:
    name = manifest.get("name")
    if isinstance(name, str) and name.strip():
        return name.strip()
    return path.parent.name


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Check single-writer ownership for specific capabilities."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root used for manifest discovery.",
    )
    parser.add_argument(
        "--capability",
        action="append",
        help="Capability to check (repeatable). Defaults to game.command.",
    )
    parser.add_argument(
        "--allow-missing",
        action="store_true",
        help="Treat missing owners as non-blocking.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Return non-zero when any capability is not single-writer.",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=Path("artifacts/diagnostics/single_writer_capability_status.json"),
        help="JSON report output path relative to repo root unless absolute.",
    )
    parser.add_argument(
        "--markdown-out",
        type=Path,
        default=Path("docs/planning/CHIMERA_V2_SINGLE_WRITER_STATUS_LATEST.md"),
        help="Markdown summary output path relative to repo root unless absolute.",
    )
    return parser.parse_args()


def _resolve_path(repo_root: Path, value: Path) -> Path:
    return value if value.is_absolute() else (repo_root / value)


def main() -> int:
    args = parse_args()
    repo_root = args.repo_root.resolve()
    targets = args.capability or ["game.command"]

    manifests = _iter_manifest_files(repo_root)
    owners_by_capability: dict[str, set[str]] = defaultdict(set)

    for manifest_path in manifests:
        try:
            payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception:
            continue

        component = _component_name(manifest_path, payload)
        for capability in _extract_capabilities(payload):
            owners_by_capability[capability].add(component)

    rows: list[dict[str, Any]] = []
    fail_reasons: list[str] = []

    for capability in targets:
        owners = sorted(owners_by_capability.get(capability, set()))
        owner_count = len(owners)

        status = "single_writer"
        ok = True
        if owner_count == 0:
            if args.allow_missing:
                status = "missing_owner_allowed"
            else:
                status = "missing_owner"
                ok = False
                fail_reasons.append(f"{capability}:missing_owner")
        elif owner_count > 1:
            status = "duplicate_owners"
            ok = False
            fail_reasons.append(f"{capability}:duplicate_owners")

        rows.append(
            {
                "capability": capability,
                "ownerCount": owner_count,
                "owners": owners,
                "status": status,
                "ok": ok,
            }
        )

    ok = len(fail_reasons) == 0
    payload: dict[str, Any] = {
        "schemaName": "SingleWriterCapabilityStatus",
        "schemaVersion": "1.0.0",
        "generatedUtc": _now_utc(),
        "repoRoot": str(repo_root),
        "strictMode": bool(args.strict),
        "allowMissing": bool(args.allow_missing),
        "manifestsScanned": len(manifests),
        "capabilityCount": len(rows),
        "ok": ok,
        "failReasons": fail_reasons,
        "capabilities": rows,
    }

    json_out = _resolve_path(repo_root, args.json_out)
    markdown_out = _resolve_path(repo_root, args.markdown_out)
    _write_json(json_out, payload)
    _write_markdown(markdown_out, payload)

    print("single-writer-capability-check")
    print(f"manifests_scanned: {len(manifests)}")
    print(f"capabilities_checked: {len(rows)}")
    print(f"ok: {str(ok).lower()}")
    for row in rows:
        owners = ",".join(row["owners"]) if row["owners"] else "-"
        print(
            f"- {row['capability']}: status={row['status']} owner_count={row['ownerCount']} owners={owners}"
        )
    print(f"json_report: {json_out}")
    print(f"markdown_report: {markdown_out}")

    if args.strict and not ok:
        print("status: failed")
        return 2

    print("status: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
