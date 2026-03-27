#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _read_policy(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise ValueError(f"missing policy file: {path}")
    payload = _load_json(path)

    if not isinstance(payload, dict):
        raise ValueError("policy must be a JSON object")
    required_keys = {"schemaVersion", "postureStates", "gateMap", "thresholds", "inputs"}
    missing = sorted(required_keys.difference(payload.keys()))
    if missing:
        raise ValueError(f"policy missing keys: {', '.join(missing)}")

    posture_states = payload.get("postureStates")
    if posture_states != ["green", "yellow", "red"]:
        raise ValueError("postureStates must be exactly ['green', 'yellow', 'red']")

    gate_map = payload.get("gateMap")
    for state in ("green", "yellow", "red"):
        node = gate_map.get(state) if isinstance(gate_map, dict) else None
        if not isinstance(node, dict):
            raise ValueError(f"gateMap.{state} must be an object")
        if "allowedRiskClasses" not in node or "laneThrottleHint" not in node:
            raise ValueError(f"gateMap.{state} missing required keys")
    thresholds = payload.get("thresholds")
    threshold_keys = {
        "yellowFreshnessHours",
        "redFreshnessHours",
        "yellowFalseHardBlockSignals",
        "redFalseHardBlockSignals",
        "yellowMinSuggestionPackets",
        "yellowMinRoadmapDocs",
    }
    missing_thresholds = sorted(threshold_keys.difference(thresholds.keys())) if isinstance(thresholds, dict) else sorted(threshold_keys)
    if missing_thresholds:
        raise ValueError(f"thresholds missing keys: {', '.join(missing_thresholds)}")

    inputs = payload.get("inputs")
    if not isinstance(inputs, dict) or not inputs:
        raise ValueError("inputs must be a non-empty object")
    for input_name, node in sorted(inputs.items()):
        if not isinstance(node, dict):
            raise ValueError(f"inputs.{input_name} must be an object")
        if "path" not in node or "required" not in node:
            raise ValueError(f"inputs.{input_name} missing path/required")
    return payload


def _source_snapshot(repo_root: Path, inputs: dict[str, Any], now: datetime) -> dict[str, dict[str, Any]]:
    snapshots: dict[str, dict[str, Any]] = {}
    for name in sorted(inputs.keys()):
        node = inputs[name]
        raw_path = str(node["path"])
        required = bool(node["required"])
        path = (repo_root / raw_path).resolve()
        entry: dict[str, Any] = {
            "required": required,
            "path": str(path),
            "relativePath": raw_path.replace("\\", "/"),
            "exists": path.exists(),
            "jsonValid": False,
            "okSignal": None,
            "ageHours": None,
            "error": None,
        }
        if path.exists():
            modified = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
            age_hours = max(0.0, (now - modified).total_seconds() / 3600.0)
            entry["modifiedUtc"] = _iso(modified)
            entry["ageHours"] = round(age_hours, 3)
            try:
                payload = _load_json(path)
                entry["jsonValid"] = True
                entry["okSignal"] = bool(payload.get("ok", True)) if isinstance(payload, dict) else None
                if name == "governanceGuardrails" and isinstance(payload, dict):
                    checks = payload.get("checks", {})
                    if isinstance(checks, dict):
                        failed = sorted(key for key, value in checks.items() if not bool(value))
                        entry["failedChecks"] = failed
                if name == "stepBackTelemetry" and isinstance(payload, dict):
                    telemetry = payload.get("telemetry", {})
                    if isinstance(telemetry, dict):
                        entry["falseHardBlockSignals"] = int(
                            telemetry.get("falseHardBlockSignals", 0) or 0
                        )
                if name == "suggestionsSyncReport" and isinstance(payload, dict):
                    entry["feedPacketCount"] = int(
                        payload.get("feed_packet_count", 0) or 0
                    )
                    entry["suggestionEntryCount"] = int(
                        payload.get("suggestion_entry_count", 0) or 0
                    )
                if name == "roadmapSyncReport" and isinstance(payload, dict):
                    if "roadmap_doc_count" in payload:
                        entry["roadmapDocCount"] = int(
                            payload.get("roadmap_doc_count", 0) or 0
                        )
                    else:
                        entry["roadmapDocCount"] = int(
                            payload.get("roadmapDocCount", 0) or 0
                        )
            except Exception as exc:  # noqa: BLE001
                entry["error"] = f"json_parse_error: {exc}"
        snapshots[name] = entry
    return snapshots


def _evaluate_posture(policy: dict[str, Any], snapshots: dict[str, dict[str, Any]]) -> tuple[str, list[str], list[str]]:
    thresholds = policy["thresholds"]
    yellow_freshness = float(thresholds["yellowFreshnessHours"])
    red_freshness = float(thresholds["redFreshnessHours"])
    yellow_false_hard = int(thresholds["yellowFalseHardBlockSignals"])
    red_false_hard = int(thresholds["redFalseHardBlockSignals"])
    yellow_min_packets = int(thresholds["yellowMinSuggestionPackets"])
    yellow_min_roadmap_docs = int(thresholds["yellowMinRoadmapDocs"])

    blockers: list[str] = []
    warnings: list[str] = []

    for name in sorted(snapshots.keys()):
        source = snapshots[name]
        required = bool(source.get("required"))
        exists = bool(source.get("exists"))
        json_valid = bool(source.get("jsonValid"))
        ok_signal = source.get("okSignal")
        age_hours = source.get("ageHours")

        if required and not exists:
            blockers.append(f"{name}:missing")
            continue
        if required and exists and not json_valid:
            blockers.append(f"{name}:malformed")
            continue
        if required and ok_signal is False:
            blockers.append(f"{name}:not_ok")
        if exists and isinstance(age_hours, (int, float)):
            if age_hours > red_freshness:
                blockers.append(f"{name}:stale_red")
            elif age_hours > yellow_freshness:
                warnings.append(f"{name}:stale_yellow")

    step_back = snapshots.get("stepBackTelemetry", {})
    false_hard = int(step_back.get("falseHardBlockSignals", 0) or 0)
    if false_hard >= red_false_hard:
        blockers.append("stepBackTelemetry:false_hard_block_red")
    elif false_hard > yellow_false_hard:
        warnings.append("stepBackTelemetry:false_hard_block_yellow")

    suggestions = snapshots.get("suggestionsSyncReport", {})
    packet_count = int(suggestions.get("feedPacketCount", 0) or 0)
    if bool(suggestions.get("exists")) and packet_count < yellow_min_packets:
        warnings.append("suggestionsSyncReport:low_feed_packet_count")

    roadmap = snapshots.get("roadmapSyncReport", {})
    roadmap_doc_count = int(roadmap.get("roadmapDocCount", 0) or 0)
    if bool(roadmap.get("exists")) and roadmap_doc_count < yellow_min_roadmap_docs:
        warnings.append("roadmapSyncReport:low_doc_count")

    posture = "green"
    if blockers:
        posture = "red"
    elif warnings:
        posture = "yellow"

    return posture, sorted(set(blockers)), sorted(set(warnings))


def _build_markdown(payload: dict[str, Any]) -> str:
    posture = payload["posture"]
    gate = payload["gateMap"][posture]
    lines: list[str] = []
    lines.append("# Release Posture (Latest)")
    lines.append("")
    lines.append(f"Generated UTC: {payload['generatedUtc']}")
    lines.append(f"Posture: **{posture.upper()}**")
    lines.append("")
    lines.append("## Gate Map")
    lines.append("")
    lines.append(f"- Allowed risk classes: `{', '.join(gate['allowedRiskClasses'])}`")
    lines.append(f"- Lane throttle hint: `{gate['laneThrottleHint']}`")
    lines.append("")
    lines.append("## Signals")
    lines.append("")
    lines.append(f"- Blocking signals: **{len(payload['signals']['blocking'])}**")
    lines.append(f"- Warning signals: **{len(payload['signals']['warning'])}**")
    if payload["signals"]["blocking"]:
        lines.append("")
        lines.append("Blocking:")
        for item in payload["signals"]["blocking"]:
            lines.append(f"- `{item}`")
    if payload["signals"]["warning"]:
        lines.append("")
        lines.append("Warning:")
        for item in payload["signals"]["warning"]:
            lines.append(f"- `{item}`")
    lines.append("")
    lines.append("## Source Status")
    lines.append("")
    lines.append("| Source | Required | Exists | JSON | ok | Age (h) |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    for source_name in sorted(payload["sources"].keys()):
        source = payload["sources"][source_name]
        age = source["ageHours"]
        age_str = "n/a" if age is None else f"{age:.3f}"
        lines.append(
            f"| {source_name} | {int(bool(source['required']))} | {int(bool(source['exists']))} | "
            f"{int(bool(source['jsonValid']))} | {source['okSignal']} | {age_str} |"
        )
    lines.append("")
    return "\n".join(lines) + "\n"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate reliability-governed release posture artifacts."
    )
    parser.add_argument(
        "--repo-root",
        default=str(Path(__file__).resolve().parents[2]),
        help="AAS repository root.",
    )
    parser.add_argument(
        "--policy",
        default="config/governance/orchestrator_reliability_policy.json",
        help="Policy JSON path relative to repo root unless absolute.",
    )
    parser.add_argument(
        "--json-out",
        default="artifacts/diagnostics/release_posture_latest.json",
        help="JSON output path relative to repo root unless absolute.",
    )
    parser.add_argument(
        "--markdown-out",
        default="docs/planning/RELEASE_POSTURE_LATEST.md",
        help="Markdown output path relative to repo root unless absolute.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Compute posture without writing files.",
    )
    return parser.parse_args()


def _resolve(base: Path, value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else (base / path)


def main() -> int:
    args = parse_args()
    repo_root = Path(args.repo_root).resolve()
    policy_path = _resolve(repo_root, args.policy).resolve()
    json_out = _resolve(repo_root, args.json_out).resolve()
    markdown_out = _resolve(repo_root, args.markdown_out).resolve()

    try:
        policy = _read_policy(policy_path)
    except Exception as exc:  # noqa: BLE001
        print(f"[error] invalid policy: {exc}")
        return 2

    now = _now_utc()
    snapshots = _source_snapshot(repo_root, policy["inputs"], now)
    posture, blocking, warning = _evaluate_posture(policy, snapshots)

    payload: dict[str, Any] = {
        "schemaName": "OrchestratorReleasePosture",
        "schemaVersion": "1.0.0",
        "generatedUtc": _iso(now),
        "policyPath": str(policy_path),
        "posture": posture,
        "gateMap": policy["gateMap"],
        "signals": {
            "blocking": blocking,
            "warning": warning,
        },
        "sources": snapshots,
        "summary": {
            "blockingCount": len(blocking),
            "warningCount": len(warning),
        },
        "ok": posture != "red",
    }

    markdown = _build_markdown(payload)

    if not args.dry_run:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        markdown_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        markdown_out.write_text(markdown, encoding="utf-8")

    print(f"[ok] posture: {posture}")
    print(f"[ok] blocking signals: {len(blocking)}")
    print(f"[ok] warning signals: {len(warning)}")
    print(f"[ok] json: {json_out}")
    print(f"[ok] markdown: {markdown_out}")
    if args.dry_run:
        print("[ok] dry-run mode: no files written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
