#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import re
from typing import Any


@dataclass(frozen=True)
class LaneSpec:
    lane: str
    repo: str
    required_paths: tuple[str, ...]
    description: str


LANES: tuple[LaneSpec, ...] = (
    LaneSpec(
        lane="A",
        repo="AAS",
        required_paths=(
            "artifacts/diagnostics/governance_guardrails_status.json",
            "artifacts/diagnostics/composition_maelstrom_cp5_collector_status.json",
            "artifacts/diagnostics/promotion_rollback_evidence.json",
        ),
        description="Strict governance and CP5 baseline continuity",
    ),
    LaneSpec(
        lane="B",
        repo="Maelstrom",
        required_paths=(
            "Maelstrom/docs/research/CHIMERA_V2_CP6_RUNTIME_ALIAS_DRAIN_STATUS_2026-02-17.md",
        ),
        description="Runtime alias-drain readiness and parity stability",
    ),
    LaneSpec(
        lane="C",
        repo="Library",
        required_paths=(
            "Library/docs/source-of-truth/chimera/CHIMERA_V2_CP6_CONTRACT_RETIREMENT_READINESS_STATUS_2026-02-17.md",
        ),
        description="Contract retirement readiness with no breaking deltas",
    ),
    LaneSpec(
        lane="D",
        repo="guild",
        required_paths=(
            "guild/artifacts/guild/roadmap/CHIMERA_V2_CP6_DELEGATION_ORCHESTRATION_STATUS_2026-02-17.json",
        ),
        description="Delegation orchestration quality for retirement wave",
    ),
    LaneSpec(
        lane="E",
        repo="MyFortress",
        required_paths=(
            "MyFortress/docs/policy/CHIMERA_V2_CP6_POLICY_DIRECT_VERIFICATION_STATUS_2026-02-17.md",
        ),
        description="Direct policy verification (non-fallback) readiness",
    ),
    LaneSpec(
        lane="F",
        repo="Workbench",
        required_paths=(
            "Workbench/docs/research/CHIMERA_V2_CP6_OPERATOR_CUTOVER_DRILL_STATUS_2026-02-17.md",
        ),
        description="Operator drill and incident handoff readiness",
    ),
    LaneSpec(
        lane="G",
        repo="Merlin",
        required_paths=(
            "Merlin/docs/research/CHIMERA_V2_CP6_PLANNER_ORCHESTRATION_STATUS_2026-02-17.md",
        ),
        description="Planner orchestration and fallback routing readiness",
    ),
    LaneSpec(
        lane="H",
        repo="AndroidApp",
        required_paths=(
            "AndroidApp/docs/research/CHIMERA_V2_CP6_MOBILE_CUTOVER_READINESS_STATUS_2026-02-17.md",
        ),
        description="Mobile cutover and reconnect-readiness confirmation",
    ),
)


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve(root: Path, maybe_rel: str) -> Path:
    candidate = Path(maybe_rel)
    if candidate.is_absolute():
        return candidate
    return root / candidate


def _load_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return payload if isinstance(payload, dict) else None


def _read_markdown_verdict(path: Path) -> str:
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return "unknown"

    patterns = (
        r"overall\s+cp6[^\n]*verdict\s*:\s*`?([^`\n]+)`?",
        r"outcome\s*:\s*`?([^`\n]+)`?",
        r"verdict\s*:\s*`?([^`\n]+)`?",
    )
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            return match.group(1).strip()
    return "unknown"


def _read_json_verdict(path: Path) -> str:
    payload = _load_json(path)
    if payload is None:
        return "unknown"
    for key in ("overall_status", "overallStatus", "overall_verdict", "overallVerdict"):
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return "unknown"


def _collect_lanes(root: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for spec in LANES:
        missing: list[str] = []
        existing: list[str] = []
        for rel in spec.required_paths:
            if _resolve(root, rel).exists():
                existing.append(rel)
            else:
                missing.append(rel)

        status = "complete" if not missing else "pending"
        quality_verdict = "not_checked"
        quality_reason = "not_required"

        if not missing and spec.lane in {"B", "C", "E", "F", "G", "H"}:
            verdict = _read_markdown_verdict(_resolve(root, spec.required_paths[0]))
            quality_verdict = verdict
            normalized = verdict.lower()
            if "pass" in normalized or "ready" in normalized or normalized == "green":
                quality_reason = "artifact_reports_pass"
            else:
                status = "blocked"
                quality_reason = "artifact_not_pass"

        if not missing and spec.lane == "D":
            verdict = _read_json_verdict(_resolve(root, spec.required_paths[0]))
            quality_verdict = verdict
            normalized = verdict.lower()
            if normalized in {"green", "pass", "ready"}:
                quality_reason = "artifact_reports_pass"
            else:
                status = "blocked"
                quality_reason = "artifact_not_pass"

        rows.append(
            {
                "lane": spec.lane,
                "repo": spec.repo,
                "description": spec.description,
                "status": status,
                "missingRequired": missing,
                "existingRequired": existing,
                "qualityVerdict": quality_verdict,
                "qualityReason": quality_reason,
            }
        )
    return rows


def _load_strict_governance(root: Path) -> dict[str, Any]:
    path = root / "artifacts/diagnostics/governance_guardrails_status.json"
    payload = _load_json(path)
    if payload is None:
        return {
            "present": False,
            "ready": False,
            "strictSingleWriterEnabled": False,
            "singleWriterCheck": False,
            "lifecycleChangeGuard": False,
            "architectureBoundary": False,
        }

    settings_raw = payload.get("settings")
    settings: dict[str, Any] = settings_raw if isinstance(settings_raw, dict) else {}
    checks_raw = payload.get("checks")
    checks: dict[str, Any] = checks_raw if isinstance(checks_raw, dict) else {}
    strict = bool(settings.get("enforce_single_writer"))
    single_writer = bool(checks.get("single_writer_capability"))
    lifecycle = bool(checks.get("lifecycle_change_guard"))
    architecture = bool(checks.get("architecture_boundary"))
    ready = strict and single_writer and lifecycle and architecture
    return {
        "present": True,
        "ready": ready,
        "strictSingleWriterEnabled": strict,
        "singleWriterCheck": single_writer,
        "lifecycleChangeGuard": lifecycle,
        "architectureBoundary": architecture,
    }


def _load_cp5_baseline(root: Path) -> dict[str, Any]:
    path = (
        root / "artifacts/diagnostics/composition_maelstrom_cp5_collector_status.json"
    )
    payload = _load_json(path)
    if payload is None:
        return {
            "present": False,
            "ready": False,
            "cp5Execute": "NO-GO",
            "cp5Close": "NO-GO",
            "cp5RemovalWindow": "NO-GO",
        }
    rec_raw = payload.get("recommendations")
    rec: dict[str, Any] = rec_raw if isinstance(rec_raw, dict) else {}
    execute = str(rec.get("cp5_execute") or "NO-GO")
    close = str(rec.get("cp5_close") or "NO-GO")
    removal = str(rec.get("cp5_removal_window") or "NO-GO")
    ready = execute == "GO" and close == "GO"
    return {
        "present": True,
        "ready": ready,
        "cp5Execute": execute,
        "cp5Close": close,
        "cp5RemovalWindow": removal,
    }


def _load_alias_retirement(root: Path) -> dict[str, Any]:
    path = root / "artifacts/diagnostics/capability_alias_retirement_status.json"
    payload = _load_json(path)
    if payload is None:
        return {
            "present": False,
            "ok": False,
            "pastDuePresentCount": 0,
            "gameCommandLegacyStatus": "unknown",
            "gameCommandLegacyInManifest": False,
        }

    distribution_raw = payload.get("statusDistribution")
    rows: list[Any] = distribution_raw if isinstance(distribution_raw, list) else []
    status_counts: dict[str, int] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        status = str(row.get("status") or "")
        if not status:
            continue
        status_counts[status] = int(row.get("count") or 0)

    aliases_raw = payload.get("aliases")
    aliases: list[Any] = aliases_raw if isinstance(aliases_raw, list) else []
    legacy_row = next(
        (
            row
            for row in aliases
            if isinstance(row, dict) and str(row.get("alias")) == "game.command.legacy"
        ),
        None,
    )
    legacy_status = str((legacy_row or {}).get("status") or "unknown")
    legacy_in_manifest = bool((legacy_row or {}).get("inManifest"))
    past_due_present_count = int(status_counts.get("past_due_present", 0))
    ok = past_due_present_count == 0
    return {
        "present": True,
        "ok": ok,
        "pastDuePresentCount": past_due_present_count,
        "gameCommandLegacyStatus": legacy_status,
        "gameCommandLegacyInManifest": legacy_in_manifest,
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _write_markdown(path: Path, payload: dict[str, Any]) -> None:
    lines: list[str] = []
    lines.append("# Composition + Maelstrom CP6 Collector Status (Latest)")
    lines.append("")
    lines.append(f"Generated UTC: {payload['generatedUtc']}")
    lines.append(f"Cycle ID: `{payload['cycleId']}`")
    lines.append(
        f"CP6 execute go/no-go: **{payload['recommendations']['cp6_execute']}**"
    )
    lines.append(f"CP6 close go/no-go: **{payload['recommendations']['cp6_close']}**")
    lines.append(
        "CP6 removal-window go/no-go: "
        f"**{payload['recommendations']['cp6_removal_window']}**"
    )
    lines.append("")
    lines.append("## Lane Status")
    lines.append("")
    lines.append(
        "| Lane | Repo | Status | Quality verdict | Missing required artifacts |"
    )
    lines.append("|---|---|---|---|---|")
    for row in payload["lanes"]:
        missing = ", ".join(f"`{item}`" for item in row["missingRequired"]) or "-"
        lines.append(
            f"| {row['lane']} | {row['repo']} | `{row['status']}` | `{row['qualityVerdict']}` | {missing} |"
        )

    strict = payload["strictGovernance"]
    cp5 = payload["cp5Baseline"]
    alias = payload["aliasRetirement"]

    lines.append("")
    lines.append("## Rehearsal Signals")
    lines.append("")
    lines.append(
        "- strict_governance_ready: "
        f"`{str(strict['ready']).lower()}` "
        f"(strict_single_writer=`{str(strict['strictSingleWriterEnabled']).lower()}`, "
        f"single_writer_check=`{str(strict['singleWriterCheck']).lower()}`)"
    )
    lines.append(
        f"- cp5_baseline: execute=`{cp5['cp5Execute']}` close=`{cp5['cp5Close']}`"
    )
    lines.append(
        "- alias_retirement_ok="
        f"`{str(alias['ok']).lower()}` "
        f"(game.command.legacy status=`{alias['gameCommandLegacyStatus']}`, "
        f"in_manifest=`{str(alias['gameCommandLegacyInManifest']).lower()}`)"
    )

    lines.append("")
    lines.append("## Next Verify Commands")
    lines.append("")
    lines.append("- `bash scripts/governance/cp5_aas_lane.sh`")
    lines.append(
        "- `bash scripts/governance/cp5_idle_maintain.sh --require-green-status`"
    )
    lines.append(
        "- `python3 scripts/governance/collect_composition_maelstrom_cp6_status.py`"
    )

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Collect CP6 lane readiness and orchestration status."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root path.",
    )
    parser.add_argument(
        "--cycle-id",
        default="CHIMERA-V2-RESEARCH-AND-EXECUTION-2026-02-15",
        help="Cycle id written to reports.",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=Path(
            "artifacts/diagnostics/composition_maelstrom_cp6_collector_status.json"
        ),
        help="JSON report path (relative to repo root unless absolute).",
    )
    parser.add_argument(
        "--markdown-out",
        type=Path,
        default=Path(
            "docs/planning/COMPOSITION_MAELSTROM_CP6_COLLECTOR_STATUS_LATEST.md"
        ),
        help="Markdown report path (relative to repo root unless absolute).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = args.repo_root.resolve()

    lanes = _collect_lanes(root)
    strict_governance = _load_strict_governance(root)
    cp5_baseline = _load_cp5_baseline(root)
    alias_retirement = _load_alias_retirement(root)

    lane_a_complete = any(
        row["lane"] == "A" and row["status"] == "complete" for row in lanes
    )
    all_lanes_complete = all(row["status"] == "complete" for row in lanes)
    execute_ready = (
        strict_governance.get("ready") and cp5_baseline.get("ready") and lane_a_complete
    )
    close_ready = bool(execute_ready and all_lanes_complete)
    removal_ready = (
        close_ready
        and not alias_retirement.get("gameCommandLegacyInManifest")
        and bool(alias_retirement.get("ok"))
    )

    cp6_execute = "GO" if execute_ready else "NO-GO"
    cp6_close = "GO" if close_ready else "NO-GO"
    cp6_removal_window = "GO" if removal_ready else "NO-GO"

    payload: dict[str, Any] = {
        "schemaName": "CompositionMaelstromCP6CollectorStatus",
        "schemaVersion": "1.0.0",
        "generatedUtc": _now_utc(),
        "cycleId": args.cycle_id,
        "repoRoot": str(root),
        "lanes": lanes,
        "strictGovernance": strict_governance,
        "cp5Baseline": cp5_baseline,
        "aliasRetirement": alias_retirement,
        "recommendations": {
            "cp6_execute": cp6_execute,
            "cp6_close": cp6_close,
            "cp6_removal_window": cp6_removal_window,
        },
    }

    json_out = _resolve(root, str(args.json_out))
    markdown_out = _resolve(root, str(args.markdown_out))
    _write_json(json_out, payload)
    _write_markdown(markdown_out, payload)

    print("composition-maelstrom-cp6-collector")
    print(f"json_report: {json_out}")
    print(f"markdown_report: {markdown_out}")
    print(f"cp6_execute_recommendation: {cp6_execute}")
    print(f"cp6_close_recommendation: {cp6_close}")
    print(f"cp6_removal_window_recommendation: {cp6_removal_window}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
