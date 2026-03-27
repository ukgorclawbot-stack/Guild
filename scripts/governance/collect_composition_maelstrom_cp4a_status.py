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
            "docs/planning/COMPOSITION_MAELSTROM_CP3_CANARY_STATUS_2026-02-15.md",
            "artifacts/diagnostics/promotion_rollback_evidence.json",
            "artifacts/diagnostics/single_writer_capability_status.json",
        ),
        description="Control-plane strict gate, rollback evidence, and collector continuity",
    ),
    LaneSpec(
        lane="B",
        repo="Maelstrom",
        required_paths=(
            "Maelstrom/docs/research/CHIMERA_V2_CP4A_CANARY_RUNTIME_STATUS_2026-02-15.md",
        ),
        description="Disable-default runtime canary and parity outcomes",
    ),
    LaneSpec(
        lane="C",
        repo="Library",
        required_paths=(
            "Library/docs/source-of-truth/chimera/CHIMERA_V2_CP4A_CONTRACT_STABILITY_STATUS_2026-02-15.md",
        ),
        description="Contract stability confirmation for CP4-A canary",
    ),
    LaneSpec(
        lane="D",
        repo="guild",
        required_paths=(
            "guild/artifacts/guild/roadmap/CHIMERA_V2_CP4A_DELEGATION_QUALITY_STATUS_2026-02-15.json",
        ),
        description="Delegation quality canary checks under CP4-A routing pressure",
    ),
    LaneSpec(
        lane="E",
        repo="MyFortress",
        required_paths=(
            "MyFortress/docs/policy/CHIMERA_V2_CP4A_POLICY_CANARY_STATUS_2026-02-15.md",
        ),
        description="Policy gate canary status for strict promotion path",
    ),
    LaneSpec(
        lane="F",
        repo="Workbench",
        required_paths=(
            "Workbench/docs/research/CHIMERA_V2_CP4A_OPERATOR_READINESS_STATUS_2026-02-15.md",
        ),
        description="Operator runbook/readiness confirmation for CP4-A",
    ),
    LaneSpec(
        lane="G",
        repo="Merlin",
        required_paths=(
            "Merlin/docs/research/CHIMERA_V2_CP4A_PLANNER_READINESS_STATUS_2026-02-15.md",
        ),
        description="Planner reliability confirmation under CP4-A",
    ),
    LaneSpec(
        lane="H",
        repo="AndroidApp",
        required_paths=(
            "AndroidApp/docs/research/CHIMERA_V2_CP4A_MOBILE_READINESS_STATUS_2026-02-15.md",
        ),
        description="Mobile guardrail readiness confirmation for CP4-A",
    ),
)

CP4A_ROLLBACK_EVIDENCE_PATHS: tuple[str, ...] = (
    "artifacts/diagnostics/promotion_rollback_evidence_cp4a.json",
    "artifacts/diagnostics/promotion_rollback_evidence.json",
)


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve(root: Path, maybe_rel: str) -> Path:
    candidate = Path(maybe_rel)
    if candidate.is_absolute():
        return candidate
    return root / candidate


def _display_path(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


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

        rows.append(
            {
                "lane": spec.lane,
                "repo": spec.repo,
                "description": spec.description,
                "status": "complete" if not missing else "pending",
                "missingRequired": missing,
                "existingRequired": existing,
            }
        )
    return rows


def _load_single_writer(root: Path) -> dict[str, Any]:
    path = root / "artifacts/diagnostics/single_writer_capability_status.json"
    if not path.exists():
        return {"present": False, "ready": False, "owners": [], "status": "missing"}

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {
            "present": True,
            "ready": False,
            "owners": [],
            "status": "invalid_json",
        }

    rows = [
        row
        for row in payload.get("capabilities", [])
        if isinstance(row, dict) and row.get("capability") == "game.command"
    ]
    if not rows:
        return {
            "present": True,
            "ready": False,
            "owners": [],
            "status": "missing_game_command_row",
        }

    row = rows[0]
    owners = row.get("owners", [])
    ready = owners == ["maelstrom"] and bool(payload.get("ok"))
    return {
        "present": True,
        "ready": ready,
        "owners": owners,
        "status": row.get("status", "unknown"),
    }


def _load_strict_guardrail(root: Path) -> dict[str, Any]:
    path = root / "artifacts/diagnostics/governance_guardrails_status.json"
    if not path.exists():
        return {"present": False, "verified": False}

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {"present": True, "verified": False}

    strict_enabled = bool((payload.get("settings") or {}).get("enforce_single_writer"))
    single_writer_ok = bool(
        (payload.get("checks") or {}).get("single_writer_capability")
    )
    return {
        "present": True,
        "strictSingleWriterEnabled": strict_enabled,
        "singleWriterCheck": single_writer_ok,
        "verified": strict_enabled and single_writer_ok,
    }


def _load_rollback_evidence(root: Path) -> dict[str, Any]:
    for idx, rel in enumerate(CP4A_ROLLBACK_EVIDENCE_PATHS):
        path = _resolve(root, rel)
        if not path.exists():
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return {
                "present": True,
                "ok": False,
                "rollbackProven": False,
                "artifactPath": _display_path(root, path),
                "source": "cp4a_scoped" if idx == 0 else "shared_legacy",
                "parseError": "invalid_json",
            }

        return {
            "present": True,
            "ok": bool(payload.get("ok")),
            "rollbackProven": bool(payload.get("rollbackProven")),
            "pilotId": payload.get("pilotId"),
            "mode": payload.get("mode"),
            "generatedUtc": payload.get("generatedUtc"),
            "artifactPath": _display_path(root, path),
            "source": "cp4a_scoped" if idx == 0 else "shared_legacy",
        }

    return {
        "present": False,
        "ok": False,
        "rollbackProven": False,
        "artifactPath": CP4A_ROLLBACK_EVIDENCE_PATHS[0],
        "source": "missing",
    }


def _load_android_mobile_readiness(root: Path) -> dict[str, Any]:
    path = (
        root
        / "AndroidApp/docs/research/CHIMERA_V2_CP4A_MOBILE_READINESS_STATUS_2026-02-15.md"
    )
    if not path.exists():
        return {
            "present": False,
            "ready": False,
            "verdict": "missing",
            "reason": "artifact_missing",
        }

    text = path.read_text(encoding="utf-8", errors="ignore")
    verdict_match = re.search(
        r"overall\s+cp4-a\s+mobile\s+readiness\s+verdict\s*:\s*`?([^`\n]+)`?",
        text,
        flags=re.IGNORECASE,
    )
    if not verdict_match:
        return {
            "present": True,
            "ready": False,
            "verdict": "unknown",
            "reason": "verdict_not_found",
        }

    verdict = verdict_match.group(1).strip()
    verdict_lower = verdict.lower()
    if "fail" in verdict_lower or "not ready" in verdict_lower:
        return {
            "present": True,
            "ready": False,
            "verdict": verdict,
            "reason": "artifact_reports_fail",
        }

    if "pass" in verdict_lower or "ready" in verdict_lower:
        return {
            "present": True,
            "ready": True,
            "verdict": verdict,
            "reason": "artifact_reports_pass",
        }

    return {
        "present": True,
        "ready": False,
        "verdict": verdict,
        "reason": "verdict_unrecognized",
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _write_markdown(path: Path, payload: dict[str, Any]) -> None:
    lines: list[str] = []
    lines.append("# Composition + Maelstrom CP4-A Collector Status (Latest)")
    lines.append("")
    lines.append(f"Generated UTC: {payload['generatedUtc']}")
    lines.append(f"Cycle ID: `{payload['cycleId']}`")
    lines.append(
        f"CP4-A execute go/no-go: **{payload['recommendations']['cp4a_execute']}**"
    )
    lines.append(
        f"CP4-A close go/no-go: **{payload['recommendations']['cp4a_close']}**"
    )
    lines.append(
        f"CP5 planning go/no-go: **{payload['recommendations']['cp5_planning']}**"
    )
    lines.append("")
    lines.append("## Lane Status")
    lines.append("")
    lines.append("| Lane | Repo | Status | Missing required artifacts |")
    lines.append("|---|---|---|---|")
    for row in payload["lanes"]:
        missing = ", ".join(f"`{item}`" for item in row["missingRequired"]) or "-"
        lines.append(
            f"| {row['lane']} | {row['repo']} | `{row['status']}` | {missing} |"
        )

    sw = payload["singleWriterGameCommand"]
    strict = payload["strictGuardrail"]
    rb = payload["rollbackEvidence"]
    mobile = payload["androidMobileReadiness"]
    owners = ", ".join(sw["owners"]) if sw["owners"] else "-"

    lines.append("")
    lines.append("## Readiness Signals")
    lines.append("")
    lines.append(f"- game.command owners: {owners}")
    lines.append(f"- single_writer_ready: `{str(sw['ready']).lower()}`")
    lines.append(
        f"- strict_guardrail_verified: `{str(strict.get('verified', False)).lower()}`"
    )
    lines.append(
        f"- rollback_evidence: `present={str(rb.get('present', False)).lower()}`, "
        f"`ok={str(rb.get('ok', False)).lower()}`, "
        f"`rollbackProven={str(rb.get('rollbackProven', False)).lower()}`"
    )
    lines.append(
        f"- rollback_evidence_artifact: `{rb.get('artifactPath', '-')}` "
        f"(source=`{rb.get('source', 'unknown')}`)"
    )
    lines.append(
        f"- android_mobile_readiness: `ready={str(mobile.get('ready', False)).lower()}` "
        f"(verdict=`{mobile.get('verdict', 'unknown')}`, reason=`{mobile.get('reason', 'unknown')}`)"
    )

    lines.append("")
    lines.append("## Next Verify Commands")
    lines.append("")
    lines.append(
        "- `bash scripts/check_governance_guardrails.sh --enforce-single-writer --single-writer-capability game.command --emit-json artifacts/diagnostics/governance_guardrails_status.json`"
    )
    lines.append(
        "- `python3 scripts/governance/collect_composition_maelstrom_cp4a_status.py`"
    )
    lines.append(
        '- `python3 scripts/governance/capture_promotion_rollback_evidence.py --pilot-id chimera_v2_cp4a_cycle --source-repo AaroneousAutomationSuite --target-repo Maelstrom --pre-check-cmd "bash scripts/check_governance_guardrails.sh --enforce-single-writer --single-writer-capability game.command --emit-json artifacts/diagnostics/governance_guardrails_status.json" --rollback-cmd "bash scripts/check_governance_guardrails.sh --single-writer-capability game.command --emit-json artifacts/diagnostics/governance_guardrails_status.json" --post-check-cmd "python3 scripts/governance/collect_composition_maelstrom_cp4a_status.py" --apply --json-out artifacts/diagnostics/promotion_rollback_evidence_cp4a.json`'
    )

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Collect CP4-A lane status and strict/rollback readiness."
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
            "artifacts/diagnostics/composition_maelstrom_cp4a_collector_status.json"
        ),
        help="JSON report path (relative to repo root unless absolute).",
    )
    parser.add_argument(
        "--markdown-out",
        type=Path,
        default=Path(
            "docs/planning/COMPOSITION_MAELSTROM_CP4A_COLLECTOR_STATUS_LATEST.md"
        ),
        help="Markdown report path (relative to repo root unless absolute).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = args.repo_root.resolve()

    lanes = _collect_lanes(root)
    single_writer = _load_single_writer(root)
    strict_guardrail = _load_strict_guardrail(root)
    rollback_evidence = _load_rollback_evidence(root)
    android_mobile_readiness = _load_android_mobile_readiness(root)

    all_complete = all(row["status"] == "complete" for row in lanes)
    cp4a_execute = (
        "GO"
        if all(
            row["status"] == "complete"
            for row in lanes
            if row["lane"] in {"A", "B", "C", "D", "E"}
        )
        and single_writer.get("ready")
        and strict_guardrail.get("verified")
        else "NO-GO"
    )
    cp4a_close = (
        "GO"
        if all_complete
        and single_writer.get("ready")
        and strict_guardrail.get("verified")
        and rollback_evidence.get("present")
        and rollback_evidence.get("ok")
        and rollback_evidence.get("rollbackProven")
        and android_mobile_readiness.get("ready")
        else "NO-GO"
    )
    cp5_planning = "GO" if cp4a_close == "GO" else "NO-GO"

    payload: dict[str, Any] = {
        "schemaName": "CompositionMaelstromCP4ACollectorStatus",
        "schemaVersion": "1.0.0",
        "generatedUtc": _now_utc(),
        "cycleId": args.cycle_id,
        "repoRoot": str(root),
        "lanes": lanes,
        "singleWriterGameCommand": single_writer,
        "strictGuardrail": strict_guardrail,
        "rollbackEvidence": rollback_evidence,
        "androidMobileReadiness": android_mobile_readiness,
        "recommendations": {
            "cp4a_execute": cp4a_execute,
            "cp4a_close": cp4a_close,
            "cp5_planning": cp5_planning,
        },
    }

    json_out = _resolve(root, str(args.json_out))
    markdown_out = _resolve(root, str(args.markdown_out))
    _write_json(json_out, payload)
    _write_markdown(markdown_out, payload)

    print("composition-maelstrom-cp4a-collector")
    print(f"json_report: {json_out}")
    print(f"markdown_report: {markdown_out}")
    print(f"cp4a_execute_recommendation: {cp4a_execute}")
    print(f"cp4a_close_recommendation: {cp4a_close}")
    print(f"cp5_planning_recommendation: {cp5_planning}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
