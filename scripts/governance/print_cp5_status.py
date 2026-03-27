#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def _resolve(root: Path, maybe_rel: Path) -> Path:
    if maybe_rel.is_absolute():
        return maybe_rel
    return root / maybe_rel


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return payload if isinstance(payload, dict) else {}


def _lane_counts(collector: dict[str, Any]) -> tuple[int, int, int]:
    lanes = collector.get("lanes", [])
    if not isinstance(lanes, list):
        return 0, 0, 0
    total = 0
    complete = 0
    blocked = 0
    for row in lanes:
        if not isinstance(row, dict):
            continue
        total += 1
        status = str(row.get("status") or "")
        if status == "complete":
            complete += 1
        if status == "blocked":
            blocked += 1
    return complete, total, blocked


def _summary(root: Path, args: argparse.Namespace) -> dict[str, Any]:
    collector = _read_json(_resolve(root, args.collector_json))
    guardrails = _read_json(_resolve(root, args.guardrails_json))

    rec = collector.get("recommendations", {})
    if not isinstance(rec, dict):
        rec = {}
    strict = collector.get("strictGovernance", {})
    if not isinstance(strict, dict):
        strict = {}
    lifecycle = collector.get("lifecycleGuard", {})
    if not isinstance(lifecycle, dict):
        lifecycle = {}
    alias = collector.get("aliasRetirement", {})
    if not isinstance(alias, dict):
        alias = {}
    rollback = collector.get("rollbackEvidence", {})
    if not isinstance(rollback, dict):
        rollback = {}

    complete, total, blocked = _lane_counts(collector)

    checks = guardrails.get("checks", {})
    if not isinstance(checks, dict):
        checks = {}

    execute = str(rec.get("cp5_execute") or "UNKNOWN")
    close = str(rec.get("cp5_close") or "UNKNOWN")
    removal = str(rec.get("cp5_removal_window") or "UNKNOWN")

    rehearsal_green = execute == "GO" and close == "GO" and bool(strict.get("ready"))
    overall = "GREEN" if rehearsal_green else "YELLOW"

    return {
        "collector": {
            "generatedUtc": collector.get("generatedUtc"),
            "cp5Execute": execute,
            "cp5Close": close,
            "cp5RemovalWindow": removal,
            "lanesComplete": complete,
            "lanesTotal": total,
            "lanesBlocked": blocked,
        },
        "strictGovernance": {
            "ready": bool(strict.get("ready")),
            "singleWriter": bool(strict.get("singleWriterCheck")),
            "lifecycle": bool(strict.get("lifecycleChangeGuard")),
            "architecture": bool(strict.get("architectureBoundary")),
            "guardrailsCheckSingleWriter": bool(checks.get("single_writer_capability")),
            "guardrailsCheckLifecycle": bool(checks.get("lifecycle_change_guard")),
            "guardrailsCheckArchitecture": bool(checks.get("architecture_boundary")),
        },
        "lifecycle": {
            "ok": bool(lifecycle.get("ok")),
            "warningCount": int(lifecycle.get("warningCount") or 0),
        },
        "aliasRetirement": {
            "ok": bool(alias.get("ok")),
            "legacyStatus": str(alias.get("gameCommandLegacyStatus") or "unknown"),
            "legacyInManifest": bool(alias.get("gameCommandLegacyInManifest")),
        },
        "rollback": {
            "ok": bool(rollback.get("ok")),
            "rollbackProven": bool(rollback.get("rollbackProven")),
            "pilotId": str(rollback.get("pilotId") or "-"),
        },
        "overall": overall,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Print one-screen CP5 status summary.")
    parser.add_argument(
        "--repo-root", type=Path, default=Path("."), help="Repository root path."
    )
    parser.add_argument(
        "--collector-json",
        type=Path,
        default=Path(
            "artifacts/diagnostics/composition_maelstrom_cp5_collector_status.json"
        ),
        help="CP5 collector JSON path.",
    )
    parser.add_argument(
        "--guardrails-json",
        type=Path,
        default=Path("artifacts/diagnostics/governance_guardrails_status.json"),
        help="Governance guardrails JSON path.",
    )
    parser.add_argument("--json", action="store_true", help="Print summary as JSON.")
    parser.add_argument(
        "--require-green",
        action="store_true",
        help="Return non-zero when overall status is not GREEN.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = args.repo_root.resolve()
    summary = _summary(root, args)

    if args.json:
        print(json.dumps(summary, indent=2))
        return 0

    collector = summary["collector"]
    strict = summary["strictGovernance"]
    lifecycle = summary["lifecycle"]
    alias = summary["aliasRetirement"]
    rollback = summary["rollback"]

    print("cp5-status")
    print(
        "collector: "
        f"execute={collector['cp5Execute']} close={collector['cp5Close']} "
        f"removal_window={collector['cp5RemovalWindow']} "
        f"lanes={collector['lanesComplete']}/{collector['lanesTotal']} "
        f"blocked={collector['lanesBlocked']}"
    )
    print(
        "strict_governance: "
        f"ready={str(strict['ready']).lower()} "
        f"single_writer={str(strict['singleWriter']).lower()} "
        f"lifecycle={str(strict['lifecycle']).lower()} "
        f"architecture={str(strict['architecture']).lower()}"
    )
    print(
        "lifecycle: "
        f"ok={str(lifecycle['ok']).lower()} warnings={lifecycle['warningCount']}"
    )
    print(
        "alias_retirement: "
        f"ok={str(alias['ok']).lower()} "
        f"legacy_status={alias['legacyStatus']} "
        f"legacy_in_manifest={str(alias['legacyInManifest']).lower()}"
    )
    print(
        "rollback: "
        f"ok={str(rollback['ok']).lower()} "
        f"rollbackProven={str(rollback['rollbackProven']).lower()} "
        f"pilotId={rollback['pilotId']}"
    )
    print(f"overall: {summary['overall']}")
    if args.require_green and summary["overall"] != "GREEN":
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
