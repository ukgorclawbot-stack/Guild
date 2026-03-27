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
        if isinstance(payload, dict):
            return payload
    except Exception:
        return {}
    return {}


def _lane_counts(collector: dict[str, Any]) -> tuple[int, int]:
    lanes = collector.get("lanes", [])
    if not isinstance(lanes, list):
        return 0, 0
    total = 0
    complete = 0
    for row in lanes:
        if not isinstance(row, dict):
            continue
        total += 1
        if str(row.get("status") or "") == "complete":
            complete += 1
    return complete, total


def _summary(root: Path, args: argparse.Namespace) -> dict[str, Any]:
    collector = _read_json(_resolve(root, args.collector_json))
    doc_consistency = _read_json(_resolve(root, args.doc_consistency_json))
    blockers = _read_json(_resolve(root, args.blocker_json))
    refresh = _read_json(_resolve(root, args.refresh_loop_json))
    since_last = _read_json(_resolve(root, args.since_last_json))
    rollback_probe = _read_json(_resolve(root, args.rollback_probe_json))

    rec = collector.get("recommendations", {})
    if not isinstance(rec, dict):
        rec = {}
    sw = collector.get("singleWriterGameCommand", {})
    if not isinstance(sw, dict):
        sw = {}
    strict = collector.get("strictGuardrail", {})
    if not isinstance(strict, dict):
        strict = {}
    rollback = collector.get("rollbackEvidence", {})
    if not isinstance(rollback, dict):
        rollback = {}
    probe_rec = rollback_probe.get("recommendations", {})
    if not isinstance(probe_rec, dict):
        probe_rec = {}

    pilot_id = str(rollback.get("pilotId") or "")
    expected_prefixes = [
        str(item)
        for item in (args.expected_rollback_pilot_prefix or [])
        if str(item)
    ]
    pilot_prefix_match = (
        any(pilot_id.startswith(prefix) for prefix in expected_prefixes)
        if expected_prefixes
        else True
    )

    complete, total = _lane_counts(collector)
    warnings = doc_consistency.get("warnings", [])
    errors = doc_consistency.get("errors", [])
    if not isinstance(warnings, list):
        warnings = []
    if not isinstance(errors, list):
        errors = []

    last_record: dict[str, Any] = {}
    records = refresh.get("records", [])
    if isinstance(records, list) and records and isinstance(records[-1], dict):
        last_record = records[-1]
    last_delta = last_record.get("delta", {}) if isinstance(last_record, dict) else {}
    if not isinstance(last_delta, dict):
        last_delta = {}

    overall_green = all(
        [
            str(rec.get("cp4a_execute") or "") == "GO",
            str(rec.get("cp4a_close") or "") == "GO",
            str(rec.get("cp5_planning") or "") == "GO",
            bool(sw.get("ready")),
            bool(strict.get("verified")),
            bool(pilot_prefix_match),
            int(blockers.get("blockerCount") or 0) == 0,
            bool(doc_consistency.get("ok")),
        ]
    )

    return {
        "collector": {
            "generatedUtc": collector.get("generatedUtc"),
            "cp4aExecute": str(rec.get("cp4a_execute") or "UNKNOWN"),
            "cp4aClose": str(rec.get("cp4a_close") or "UNKNOWN"),
            "cp5Planning": str(rec.get("cp5_planning") or "UNKNOWN"),
            "lanesComplete": complete,
            "lanesTotal": total,
        },
        "singleWriter": {
            "ready": bool(sw.get("ready")),
            "owners": sw.get("owners", []),
            "strictVerified": bool(strict.get("verified")),
        },
        "rollback": {
            "ok": bool(rollback.get("ok")),
            "rollbackProven": bool(rollback.get("rollbackProven")),
            "pilotId": pilot_id or "-",
            "artifactPath": str(rollback.get("artifactPath") or "-"),
            "source": str(rollback.get("source") or "unknown"),
            "expectedPilotPrefixes": expected_prefixes,
            "pilotPrefixMatch": bool(pilot_prefix_match),
        },
        "rollbackProbe": {
            "present": bool(rollback_probe),
            "cp4aExecute": str(probe_rec.get("cp4a_execute") or "UNKNOWN"),
            "cp4aClose": str(probe_rec.get("cp4a_close") or "UNKNOWN"),
            "cp5Planning": str(probe_rec.get("cp5_planning") or "UNKNOWN"),
        },
        "docConsistency": {
            "ok": bool(doc_consistency.get("ok")),
            "warnings": len(warnings),
            "errors": len(errors),
        },
        "blockers": {
            "count": int(blockers.get("blockerCount") or 0),
        },
        "refreshLoop": {
            "ok": bool(refresh.get("ok")),
            "iterations": int(refresh.get("iterations") or 0),
            "failures": int(refresh.get("failures") or 0),
            "runDeltaChanged": bool(last_delta.get("changed")),
            "runDeltaFields": list(last_delta.get("fields") or []),
            # Compatibility aliases kept for existing consumers.
            "lastDeltaChanged": bool(last_delta.get("changed")),
            "lastDeltaFields": list(last_delta.get("fields") or []),
        },
        "sinceLastRun": {
            "baseline": bool(since_last.get("baseline")),
            "changed": bool((since_last.get("delta") or {}).get("changed")),
            "fields": list(((since_last.get("delta") or {}).get("fields") or [])),
        },
        "overall": "GREEN" if overall_green else "YELLOW",
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Print one-screen CP4-A status summary.")
    parser.add_argument("--repo-root", type=Path, default=Path("."), help="Repository root path.")
    parser.add_argument(
        "--collector-json",
        type=Path,
        default=Path("artifacts/diagnostics/composition_maelstrom_cp4a_collector_status.json"),
        help="Collector status JSON path.",
    )
    parser.add_argument(
        "--doc-consistency-json",
        type=Path,
        default=Path("artifacts/diagnostics/composition_maelstrom_doc_consistency_status.json"),
        help="Doc consistency JSON path.",
    )
    parser.add_argument(
        "--blocker-json",
        type=Path,
        default=Path("artifacts/diagnostics/composition_maelstrom_cp4a_blocker_snapshot.json"),
        help="Blocker snapshot JSON path.",
    )
    parser.add_argument(
        "--refresh-loop-json",
        type=Path,
        default=Path("artifacts/diagnostics/cp4a_evidence_refresh_loop_latest.json"),
        help="Refresh loop JSON path.",
    )
    parser.add_argument(
        "--since-last-json",
        type=Path,
        default=Path("artifacts/diagnostics/cp4a_evidence_refresh_since_last_run.json"),
        help="Since-last-run delta JSON path.",
    )
    parser.add_argument(
        "--rollback-probe-json",
        type=Path,
        default=Path(
            "artifacts/diagnostics/composition_maelstrom_cp4a_collector_status_rollback_probe.tmp.json"
        ),
        help="Rollback-window collector probe JSON path.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print summary as JSON instead of text.",
    )
    parser.add_argument(
        "--require-green",
        action="store_true",
        help="Return non-zero when computed overall status is not GREEN.",
    )
    parser.add_argument(
        "--expected-rollback-pilot-prefix",
        action="append",
        default=[],
        help=(
            "Optional rollback pilotId prefix expectation. Repeat for multiple prefixes. "
            "When set, mismatches downgrade overall to YELLOW."
        ),
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = args.repo_root.resolve()
    summary = _summary(root, args)

    if args.json:
        print(json.dumps(summary, indent=2))
        if args.require_green and summary["overall"] != "GREEN":
            return 2
        return 0

    collector = summary["collector"]
    single = summary["singleWriter"]
    rollback = summary["rollback"]
    rollback_probe = summary["rollbackProbe"]
    docs = summary["docConsistency"]
    blockers = summary["blockers"]
    refresh = summary["refreshLoop"]
    since_last = summary["sinceLastRun"]

    owners = ",".join(str(x) for x in single["owners"]) if single["owners"] else "-"
    delta_fields = ",".join(str(x) for x in since_last["fields"]) if since_last["fields"] else "-"

    print("cp4a-status")
    print(
        "collector: "
        f"execute={collector['cp4aExecute']} close={collector['cp4aClose']} "
        f"cp5={collector['cp5Planning']} lanes={collector['lanesComplete']}/{collector['lanesTotal']}"
    )
    print(
        "single_writer: "
        f"ready={str(single['ready']).lower()} owners={owners} "
        f"strict_verified={str(single['strictVerified']).lower()}"
    )
    print(
        "rollback: "
        f"ok={str(rollback['ok']).lower()} rollbackProven={str(rollback['rollbackProven']).lower()} "
        f"pilotId={rollback['pilotId']}"
    )
    print(
        "rollback_artifact: "
        f"path={rollback['artifactPath']} source={rollback['source']}"
    )
    if rollback["expectedPilotPrefixes"]:
        prefixes = ",".join(str(x) for x in rollback["expectedPilotPrefixes"])
        print(
            "rollback_pilot_prefix: "
            f"expected={prefixes} match={str(rollback['pilotPrefixMatch']).lower()}"
        )
    if rollback_probe["present"]:
        print(
            "rollback_probe: "
            f"present=true execute={rollback_probe['cp4aExecute']} "
            f"close={rollback_probe['cp4aClose']} cp5={rollback_probe['cp5Planning']}"
        )
    else:
        print("rollback_probe: present=false")
    print(
        "doc_consistency: "
        f"ok={str(docs['ok']).lower()} warnings={docs['warnings']} errors={docs['errors']}"
    )
    print(f"blockers: count={blockers['count']}")
    print(
        "refresh_loop: "
        f"ok={str(refresh['ok']).lower()} iterations={refresh['iterations']} "
        f"failures={refresh['failures']} "
        f"run_delta_changed={str(refresh['runDeltaChanged']).lower()}"
    )
    print(
        "since_last_run: "
        f"baseline={str(since_last['baseline']).lower()} "
        f"changed={str(since_last['changed']).lower()} fields={delta_fields}"
    )
    print(f"overall: {summary['overall']}")
    if args.require_green and summary["overall"] != "GREEN":
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
