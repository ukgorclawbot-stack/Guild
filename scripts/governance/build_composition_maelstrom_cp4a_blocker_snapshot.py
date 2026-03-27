#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


OWNER_BY_LANE: dict[str, str] = {
    "A": "AAS",
    "B": "Maelstrom",
    "C": "Library",
    "D": "guild",
    "E": "MyFortress",
    "F": "Workbench",
    "G": "Merlin",
    "H": "AndroidApp",
}


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve(root: Path, maybe_rel: Path) -> Path:
    if maybe_rel.is_absolute():
        return maybe_rel
    return root / maybe_rel


def _read_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("collector payload must be a JSON object")
    return payload


def _collect_blockers(collector: dict[str, Any]) -> list[dict[str, Any]]:
    lanes = collector.get("lanes", [])
    if not isinstance(lanes, list):
        return []

    blockers: list[dict[str, Any]] = []
    for row in lanes:
        if not isinstance(row, dict):
            continue
        lane = str(row.get("lane") or "?")
        repo = str(row.get("repo") or OWNER_BY_LANE.get(lane, "unknown"))
        missing = row.get("missingRequired", [])
        if not isinstance(missing, list):
            missing = []
        for path in missing:
            blockers.append(
                {
                    "lane": lane,
                    "owner": OWNER_BY_LANE.get(lane, repo),
                    "repo": repo,
                    "path": str(path),
                    "description": str(row.get("description") or ""),
                    "severity": "blocking",
                }
            )
    return blockers


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _write_markdown(path: Path, payload: dict[str, Any]) -> None:
    blockers = payload.get("blockers", [])
    if not isinstance(blockers, list):
        blockers = []
    rec = payload.get("recommendations", {})
    if not isinstance(rec, dict):
        rec = {}

    lines: list[str] = []
    lines.append("# Composition + Maelstrom CP4-A Blockers (Latest)")
    lines.append("")
    lines.append(f"Generated UTC: {payload.get('generatedUtc', '-')}")
    lines.append(f"Cycle ID: `{payload.get('cycleId', '-')}`")
    lines.append(f"Collector source: `{payload.get('collectorPath', '-')}`")
    lines.append("")
    lines.append(
        f"- `cp4a_execute`: **{rec.get('cp4a_execute', 'UNKNOWN')}**"
    )
    lines.append(
        f"- `cp4a_close`: **{rec.get('cp4a_close', 'UNKNOWN')}**"
    )
    lines.append(
        f"- `cp5_planning`: **{rec.get('cp5_planning', 'UNKNOWN')}**"
    )
    lines.append("")

    if not blockers:
        lines.append("No blocker paths detected from collector lane records.")
        lines.append("")
    else:
        lines.append("| Lane | Owner | Repo | Missing Artifact Path |")
        lines.append("|---|---|---|---|")
        for row in blockers:
            lines.append(
                f"| {row['lane']} | {row['owner']} | {row['repo']} | `{row['path']}` |"
            )
        lines.append("")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build a compact CP4-A blocker snapshot from collector status."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root path.",
    )
    parser.add_argument(
        "--collector-json",
        type=Path,
        default=Path(
            "artifacts/diagnostics/composition_maelstrom_cp4a_collector_status.json"
        ),
        help="Collector JSON input path.",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=Path(
            "artifacts/diagnostics/composition_maelstrom_cp4a_blocker_snapshot.json"
        ),
        help="Blocker snapshot JSON output path.",
    )
    parser.add_argument(
        "--markdown-out",
        type=Path,
        default=Path("docs/planning/COMPOSITION_MAELSTROM_CP4A_BLOCKERS_LATEST.md"),
        help="Blocker snapshot markdown output path.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = args.repo_root.resolve()
    collector_path = _resolve(root, args.collector_json)
    if not collector_path.exists():
        raise SystemExit(f"collector json missing: {collector_path}")

    collector = _read_json(collector_path)
    blockers = _collect_blockers(collector)
    recommendations = collector.get("recommendations", {})
    if not isinstance(recommendations, dict):
        recommendations = {}

    payload: dict[str, Any] = {
        "schemaName": "CompositionMaelstromCP4ABlockerSnapshot",
        "schemaVersion": "1.0.0",
        "generatedUtc": _now_utc(),
        "cycleId": collector.get("cycleId"),
        "collectorPath": str(collector_path),
        "recommendations": {
            "cp4a_execute": str(recommendations.get("cp4a_execute") or "UNKNOWN"),
            "cp4a_close": str(recommendations.get("cp4a_close") or "UNKNOWN"),
            "cp5_planning": str(recommendations.get("cp5_planning") or "UNKNOWN"),
        },
        "blockerCount": len(blockers),
        "blockers": blockers,
    }

    json_out = _resolve(root, args.json_out)
    markdown_out = _resolve(root, args.markdown_out)
    _write_json(json_out, payload)
    _write_markdown(markdown_out, payload)

    print("composition-maelstrom-cp4a-blocker-snapshot")
    print(f"collector_json: {collector_path}")
    print(f"json_report: {json_out}")
    print(f"markdown_report: {markdown_out}")
    print(f"blocker_count: {len(blockers)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

