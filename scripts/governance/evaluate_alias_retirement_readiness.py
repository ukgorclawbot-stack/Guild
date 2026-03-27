#!/usr/bin/env python3
"""Evaluate capability alias retirement readiness windows."""

from __future__ import annotations

import argparse
import json
from datetime import date, datetime, timezone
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


def _resolve(root: Path, path: Path) -> Path:
    return path if path.is_absolute() else (root / path)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Evaluate capability alias retirement readiness based on remove_after windows."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root path.",
    )
    parser.add_argument(
        "--alias-map",
        type=Path,
        default=Path("config/governance/capability_aliases.json"),
        help="Alias map path.",
    )
    parser.add_argument(
        "--warning-days",
        type=int,
        default=45,
        help="Days before remove_after to classify as due_soon.",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=Path("artifacts/diagnostics/capability_alias_retirement_status.json"),
        help="JSON output path.",
    )
    parser.add_argument(
        "--markdown-out",
        type=Path,
        default=Path("docs/planning/CAPABILITY_ALIAS_RETIREMENT_STATUS_LATEST.md"),
        help="Markdown output path.",
    )
    return parser.parse_args()


def _manifest_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for pattern in MANIFEST_PATTERNS:
        files.extend(sorted(root.glob(pattern)))
    return files


def _manifest_alias_presence(root: Path, aliases: set[str]) -> dict[str, list[str]]:
    present: dict[str, list[str]] = {alias: [] for alias in aliases}
    for manifest_path in _manifest_files(root):
        try:
            payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        name = str(payload.get("name") or manifest_path.parent.name)
        capabilities = payload.get("capabilities", [])
        if not isinstance(capabilities, list):
            continue
        for cap in capabilities:
            cap_name = None
            if isinstance(cap, dict):
                cap_name = cap.get("name")
            elif isinstance(cap, str):
                cap_name = cap
            if isinstance(cap_name, str) and cap_name in aliases:
                present.setdefault(cap_name, []).append(name)
    return present


def _classify(today: date, remove_after: date, present: bool, warning_days: int) -> str:
    delta_days = (remove_after - today).days
    if present:
        if delta_days < 0:
            return "past_due_present"
        if delta_days <= warning_days:
            return "due_soon_present"
        return "window_open_present"
    if delta_days < 0:
        return "retired_on_time"
    return "window_open_not_present"


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _write_markdown(path: Path, payload: dict[str, Any]) -> None:
    lines: list[str] = []
    lines.append("# Capability Alias Retirement Status (Latest)")
    lines.append("")
    lines.append(f"Generated UTC: {payload['generatedUtc']}")
    lines.append(f"Aliases evaluated: {payload['aliasCount']}")
    lines.append("")
    lines.append("## Status Distribution")
    lines.append("")
    lines.append("| Status | Count |")
    lines.append("|---|---:|")
    for row in payload["statusDistribution"]:
        lines.append(f"| `{row['status']}` | {row['count']} |")

    lines.append("")
    lines.append("## Alias Rows")
    lines.append("")
    lines.append(
        "| Alias | Canonical | Component | Remove After | In Manifest | Status |"
    )
    lines.append("|---|---|---|---|---|---|")
    for row in payload["aliases"]:
        lines.append(
            f"| `{row['alias']}` | `{row['canonical']}` | `{row['component']}` | `{row['removeAfter']}` | `{str(row['inManifest']).lower()}` | `{row['status']}` |"
        )

    overdue = [row for row in payload["aliases"] if row["status"] == "past_due_present"]
    if overdue:
        lines.append("")
        lines.append("## Overdue Aliases")
        lines.append("")
        for row in overdue:
            owners = ", ".join(row.get("owners", [])) or "unknown"
            lines.append(
                f"- `{row['alias']}` component=`{row['component']}` owners={owners}"
            )

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    args = parse_args()
    root = args.repo_root.resolve()
    alias_map_path = _resolve(root, args.alias_map)
    if not alias_map_path.exists():
        raise FileNotFoundError(f"alias map missing: {alias_map_path}")

    alias_payload = json.loads(alias_map_path.read_text(encoding="utf-8"))
    aliases_raw = alias_payload.get("aliases", [])
    if not isinstance(aliases_raw, list):
        raise ValueError("aliases must be a list")

    alias_names = {
        str(item.get("alias", "")).strip()
        for item in aliases_raw
        if isinstance(item, dict) and str(item.get("alias", "")).strip()
    }
    presence = _manifest_alias_presence(root, alias_names)
    today = datetime.now(timezone.utc).date()

    rows: list[dict[str, Any]] = []
    status_counts: dict[str, int] = {}
    for item in aliases_raw:
        if not isinstance(item, dict):
            continue
        alias = str(item.get("alias", "")).strip()
        if not alias:
            continue
        remove_after_raw = str(item.get("remove_after", "")).strip()
        remove_after = date.fromisoformat(remove_after_raw)
        owners = sorted(set(presence.get(alias, [])))
        in_manifest = len(owners) > 0
        status = _classify(today, remove_after, in_manifest, args.warning_days)
        status_counts[status] = status_counts.get(status, 0) + 1

        rows.append(
            {
                "alias": alias,
                "canonical": str(item.get("canonical", "")),
                "component": str(item.get("component", "")),
                "removeAfter": remove_after_raw,
                "inManifest": in_manifest,
                "owners": owners,
                "status": status,
                "daysUntilRemoveAfter": (remove_after - today).days,
            }
        )

    rows.sort(key=lambda r: (r["removeAfter"], r["alias"]))
    payload: dict[str, Any] = {
        "schemaName": "CapabilityAliasRetirementStatus",
        "schemaVersion": "1.0.0",
        "generatedUtc": _now_utc(),
        "aliasMap": str(alias_map_path),
        "warningDays": args.warning_days,
        "aliasCount": len(rows),
        "statusDistribution": [
            {"status": status, "count": count}
            for status, count in sorted(status_counts.items(), key=lambda x: x[0])
        ],
        "aliases": rows,
    }

    json_out = _resolve(root, args.json_out)
    markdown_out = _resolve(root, args.markdown_out)
    _write_json(json_out, payload)
    _write_markdown(markdown_out, payload)

    print("alias-retirement-evaluate")
    print(f"aliases: {len(rows)}")
    print(f"json_report: {json_out}")
    print(f"markdown_report: {markdown_out}")
    print("status: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
