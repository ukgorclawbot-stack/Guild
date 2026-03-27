#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _resolve(base: Path, value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else (base / path)


def _load_sources(repo_root: Path, sources: dict[str, dict[str, Any]]) -> tuple[dict[str, Any], list[str]]:
    payloads: dict[str, Any] = {}
    notes: list[str] = []
    for source_name in sorted(sources.keys()):
        spec = sources[source_name]
        path = _resolve(repo_root, spec["path"]).resolve()
        required = bool(spec.get("required", False))
        if not path.exists():
            msg = f"{source_name}:missing"
            if required:
                raise ValueError(msg)
            notes.append(msg)
            continue
        try:
            payloads[source_name] = _read_json(path)
        except Exception as exc:  # noqa: BLE001
            msg = f"{source_name}:malformed:{exc}"
            if required:
                raise ValueError(msg)
            notes.append(msg)
    return payloads, notes


def _week_window(now: datetime) -> tuple[date, date]:
    end_day = now.date()
    start_day = end_day - timedelta(days=6)
    return start_day, end_day


def _guardrail_summary(guardrails: Any) -> dict[str, Any]:
    checks = guardrails.get("checks", {}) if isinstance(guardrails, dict) else {}
    failing = sorted(k for k, v in checks.items() if not bool(v))
    passing = sorted(k for k, v in checks.items() if bool(v))
    return {
        "total": len(checks),
        "passing": len(passing),
        "failing": failing,
        "ok": len(failing) == 0,
    }


def _build_digest(
    now: datetime,
    payloads: dict[str, Any],
    notes: list[str],
) -> dict[str, Any]:
    start_day, end_day = _week_window(now)

    posture = payloads.get("releasePosture", {})
    posture_name = str(posture.get("posture", "red")).lower()
    gate_map = posture.get("gateMap", {})
    posture_gate = gate_map.get(posture_name, {})

    guardrail = _guardrail_summary(payloads.get("governanceGuardrails", {}))
    roadmap = payloads.get("roadmapSyncReport", {}) if isinstance(payloads.get("roadmapSyncReport"), dict) else {}
    suggestions = payloads.get("suggestionsSyncReport", {}) if isinstance(payloads.get("suggestionsSyncReport"), dict) else {}
    session_memory = payloads.get("sessionMemoryLint", {}) if isinstance(payloads.get("sessionMemoryLint"), dict) else {}
    step_back = payloads.get("stepBackTelemetry", {}) if isinstance(payloads.get("stepBackTelemetry"), dict) else {}
    step_back_metrics = step_back.get("telemetry", {}) if isinstance(step_back.get("telemetry"), dict) else {}

    def _pick_int(node: dict[str, Any], *keys: str) -> int:
        for key in keys:
            if key in node:
                return int(node.get(key, 0) or 0)
        return 0

    actions: list[str] = []
    if not guardrail["ok"]:
        actions.append(f"resolve_guardrail_failures:{','.join(guardrail['failing'])}")
    if int(suggestions.get("feed_packet_count", 0) or 0) == 0:
        actions.append("refresh_suggestions_feed")
    if int(step_back_metrics.get("falseHardBlockSignals", 0) or 0) > 0:
        actions.append("review_false_hard_block_signals")
    if not bool(session_memory.get("ok", True)):
        actions.append("repair_session_memory_lint")
    if not actions:
        actions.append("no_critical_actions")

    score = 100
    if posture_name == "yellow":
        score -= 20
    if posture_name == "red":
        score -= 50
    score -= len(guardrail["failing"]) * 10
    score -= min(int(step_back_metrics.get("falseHardBlockSignals", 0) or 0), 5) * 5
    if int(suggestions.get("feed_packet_count", 0) or 0) == 0:
        score -= 10
    score = max(0, score)

    digest = {
        "schemaName": "OrchestratorWeeklyDigest",
        "schemaVersion": "1.0.0",
        "generatedUtc": _iso(now),
        "window": {
            "startDate": start_day.isoformat(),
            "endDate": end_day.isoformat(),
            "days": 7,
        },
        "posture": {
            "state": posture_name,
            "allowedRiskClasses": posture_gate.get("allowedRiskClasses", []),
            "laneThrottleHint": posture_gate.get("laneThrottleHint"),
        },
        "guardrails": guardrail,
        "signals": {
            "roadmapDocCount": _pick_int(roadmap, "roadmap_doc_count", "roadmapDocCount"),
            "roadmapRepoCount": _pick_int(roadmap, "repo_count", "repoCount"),
            "suggestionEntryCount": int(suggestions.get("suggestion_entry_count", 0) or 0),
            "suggestionPacketCount": int(suggestions.get("feed_packet_count", 0) or 0),
            "sessionMemoryOk": bool(session_memory.get("ok", True)),
            "sessionMemoryFilesScanned": int(session_memory.get("files_scanned", 0) or 0),
            "stepBackFalseHardBlockSignals": int(step_back_metrics.get("falseHardBlockSignals", 0) or 0),
            "stepBackHardBlockTotal": int(step_back_metrics.get("hardBlockTotal", 0) or 0),
            "stepBackRecoverySuccessRate": float(step_back_metrics.get("recoverySuccessRate", 0.0) or 0.0),
        },
        "score": {
            "reliabilityScore": score,
            "maxScore": 100,
        },
        "actions": sorted(actions),
        "notes": sorted(notes),
    }
    return digest


def _build_markdown(digest: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append("# Weekly Orchestrator Digest (Latest)")
    lines.append("")
    lines.append(f"Generated UTC: {digest['generatedUtc']}")
    lines.append(
        f"Window: {digest['window']['startDate']} to {digest['window']['endDate']} ({digest['window']['days']} days)"
    )
    lines.append("")
    lines.append("## Release Posture")
    lines.append("")
    lines.append(f"- State: **{str(digest['posture']['state']).upper()}**")
    lines.append(
        f"- Allowed risk classes: `{', '.join(digest['posture']['allowedRiskClasses'])}`"
    )
    lines.append(f"- Lane throttle hint: `{digest['posture']['laneThrottleHint']}`")
    lines.append("")
    lines.append("## Reliability Score")
    lines.append("")
    lines.append(
        f"- Score: **{digest['score']['reliabilityScore']} / {digest['score']['maxScore']}**"
    )
    lines.append("")
    lines.append("## Core Signals")
    lines.append("")
    lines.append("| Signal | Value |")
    lines.append("|---|---:|")
    for key in sorted(digest["signals"].keys()):
        lines.append(f"| {key} | {digest['signals'][key]} |")
    lines.append("")
    lines.append("## Actions")
    lines.append("")
    for action in digest["actions"]:
        lines.append(f"- `{action}`")
    if digest["notes"]:
        lines.append("")
        lines.append("## Notes")
        lines.append("")
        for note in digest["notes"]:
            lines.append(f"- `{note}`")
    lines.append("")
    return "\n".join(lines) + "\n"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate weekly orchestrator reliability digest artifacts."
    )
    parser.add_argument(
        "--repo-root",
        default=str(Path(__file__).resolve().parents[2]),
        help="AAS repository root.",
    )
    parser.add_argument(
        "--posture-json",
        default="artifacts/diagnostics/release_posture_latest.json",
        help="Release posture JSON path relative to repo root unless absolute.",
    )
    parser.add_argument(
        "--guardrails-json",
        default="artifacts/diagnostics/governance_guardrails_status.json",
        help="Governance guardrail summary JSON path.",
    )
    parser.add_argument(
        "--roadmap-sync-json",
        default="artifacts/diagnostics/roadmap_sync_sweep_report.json",
        help="Roadmap sync report JSON path.",
    )
    parser.add_argument(
        "--suggestions-sync-json",
        default="artifacts/diagnostics/suggestions_sync_sweep_report.json",
        help="Suggestions sync report JSON path.",
    )
    parser.add_argument(
        "--session-memory-json",
        default="artifacts/diagnostics/session_memory_lint.json",
        help="Session memory lint report JSON path.",
    )
    parser.add_argument(
        "--step-back-json",
        default="artifacts/diagnostics/step_back_telemetry.json",
        help="Step-back telemetry JSON path.",
    )
    parser.add_argument(
        "--json-out",
        default="artifacts/diagnostics/weekly_orchestrator_digest_latest.json",
        help="Digest JSON output path.",
    )
    parser.add_argument(
        "--markdown-out",
        default="docs/planning/WEEKLY_ORCHESTRATOR_DIGEST_LATEST.md",
        help="Digest markdown output path.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Compute digest without writing files.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    repo_root = Path(args.repo_root).resolve()
    source_map = {
        "releasePosture": {"path": args.posture_json, "required": True},
        "governanceGuardrails": {"path": args.guardrails_json, "required": True},
        "roadmapSyncReport": {"path": args.roadmap_sync_json, "required": False},
        "suggestionsSyncReport": {"path": args.suggestions_sync_json, "required": False},
        "sessionMemoryLint": {"path": args.session_memory_json, "required": False},
        "stepBackTelemetry": {"path": args.step_back_json, "required": False},
    }
    try:
        payloads, notes = _load_sources(repo_root, source_map)
    except Exception as exc:  # noqa: BLE001
        print(f"[error] digest input validation failed: {exc}")
        return 2

    now = _now_utc()
    digest = _build_digest(now, payloads, notes)
    markdown = _build_markdown(digest)

    json_out = _resolve(repo_root, args.json_out).resolve()
    markdown_out = _resolve(repo_root, args.markdown_out).resolve()

    if not args.dry_run:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        markdown_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(json.dumps(digest, indent=2) + "\n", encoding="utf-8")
        markdown_out.write_text(markdown, encoding="utf-8")

    print(f"[ok] digest score: {digest['score']['reliabilityScore']}")
    print(f"[ok] digest json: {json_out}")
    print(f"[ok] digest markdown: {markdown_out}")
    if args.dry_run:
        print("[ok] dry-run mode: no files written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
