#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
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
            "docs/planning/CHIMERA_V2_COMPILER_DECOMPILER_DRAFT.md",
            "docs/work_packets/0009-composition-maelstrom-cp2-advisory-enforcement.md",
            "artifacts/diagnostics/single_writer_capability_status.json",
        ),
        description="Control-plane compile/decompile and admission governance",
    ),
    LaneSpec(
        lane="B",
        repo="Maelstrom",
        required_paths=(
            "Maelstrom/docs/research/CHIMERA_V2_RUNTIME_OWNERSHIP_COMMAND_SURFACE.md",
            "Maelstrom/docs/research/CHIMERA_V2_CP2_PARITY_STATUS_2026-02-15.md",
        ),
        description="Runtime command boundary, parity, and rollback readiness",
    ),
    LaneSpec(
        lane="C",
        repo="Library",
        required_paths=(
            "Library/docs/source-of-truth/CHIMERA_V2_SHARED_CONTRACTS.md",
            "Library/docs/source-of-truth/chimera/CHIMERA_V2_CP2_CONTRACT_ADVISORY_STATUS.md",
        ),
        description="Shared contracts and advisory schema enforcement",
    ),
    LaneSpec(
        lane="D",
        repo="guild",
        required_paths=(
            "guild/artifacts/guild/roadmap/CHIMERA_V2_DELEGATION_PACKET_LATEST.json",
            "guild/artifacts/guild/roadmap/CHIMERA_V2_DELEGATION_PACKET_LATEST.md",
        ),
        description="Delegation packet quality and Maelstrom touchpoint tagging",
    ),
    LaneSpec(
        lane="E",
        repo="MyFortress",
        required_paths=(
            "MyFortress/docs/policy/JANUS_GATE_POLICY_V1.json",
            "MyFortress/docs/policy/CHIMERA_V2_CP2_POLICY_STATUS_2026-02-15.md",
        ),
        description="Policy gate readiness for composition and promotion",
    ),
    LaneSpec(
        lane="F",
        repo="Workbench",
        required_paths=(
            "Workbench/docs/research/CHIMERA_V2_CP2_OPERATOR_OBSERVABILITY_PACKET_2026-02-15.md",
        ),
        description="Operator observability and handoff standard",
    ),
    LaneSpec(
        lane="G",
        repo="Merlin",
        required_paths=(
            "Merlin/docs/research/CHIMERA_V2_CP2_PLANNER_RELIABILITY_PACKET_2026-02-15.md",
        ),
        description="Planner reliability and fallback taxonomy",
    ),
    LaneSpec(
        lane="H",
        repo="AndroidApp",
        required_paths=(
            "AndroidApp/docs/research/CHIMERA_V2_CP2_MOBILE_GUARDRAILS_PACKET_2026-02-15.md",
        ),
        description="Mobile guardrails and compatibility boundary",
    ),
)


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve(root: Path, maybe_rel: str) -> Path:
    candidate = Path(maybe_rel)
    if candidate.is_absolute():
        return candidate
    return root / candidate


def _load_single_writer(root: Path) -> dict[str, Any]:
    path = root / "artifacts/diagnostics/single_writer_capability_status.json"
    if not path.exists():
        return {
            "present": False,
            "ready": False,
            "owners": [],
            "status": "missing",
            "failReasons": ["single_writer_report:missing"],
        }

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {
            "present": True,
            "ready": False,
            "owners": [],
            "status": "invalid_json",
            "failReasons": ["single_writer_report:invalid_json"],
        }

    game_rows = [
        row
        for row in payload.get("capabilities", [])
        if isinstance(row, dict) and row.get("capability") == "game.command"
    ]
    if not game_rows:
        return {
            "present": True,
            "ready": False,
            "owners": [],
            "status": "missing_game_command_row",
            "failReasons": ["single_writer_report:missing_game_command_row"],
        }

    row = game_rows[0]
    owners = row.get("owners", [])
    ready = owners == ["maelstrom"] and bool(payload.get("ok"))
    return {
        "present": True,
        "ready": ready,
        "owners": owners,
        "status": row.get("status", "unknown"),
        "failReasons": payload.get("failReasons", []),
    }


def _load_strict_guardrail_state(root: Path) -> dict[str, Any]:
    path = root / "artifacts/diagnostics/governance_guardrails_status.json"
    if not path.exists():
        return {
            "present": False,
            "strictSingleWriterEnabled": False,
            "singleWriterCheck": False,
            "verified": False,
        }

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {
            "present": True,
            "strictSingleWriterEnabled": False,
            "singleWriterCheck": False,
            "verified": False,
        }

    strict_enabled = bool(
        (payload.get("settings") or {}).get("enforce_single_writer", False)
    )
    single_writer_check = bool(
        (payload.get("checks") or {}).get("single_writer_capability", False)
    )
    return {
        "present": True,
        "strictSingleWriterEnabled": strict_enabled,
        "singleWriterCheck": single_writer_check,
        "verified": strict_enabled and single_writer_check,
    }


def _collect_lanes(root: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for spec in LANES:
        missing: list[str] = []
        existing: list[str] = []
        for rel in spec.required_paths:
            abs_path = _resolve(root, rel)
            if abs_path.exists():
                existing.append(rel)
            else:
                missing.append(rel)

        status = "complete" if not missing else "pending"
        rows.append(
            {
                "lane": spec.lane,
                "repo": spec.repo,
                "description": spec.description,
                "status": status,
                "missingRequired": missing,
                "existingRequired": existing,
            }
        )
    return rows


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _write_markdown(path: Path, payload: dict[str, Any]) -> None:
    lines: list[str] = []
    lines.append("# Composition + Maelstrom CP2 Collector Status (Latest)")
    lines.append("")
    lines.append(f"Generated UTC: {payload['generatedUtc']}")
    lines.append(f"Cycle ID: `{payload['cycleId']}`")
    lines.append(
        f"CP2 execute go/no-go: **{payload['recommendations']['cp2_execute']}**"
    )
    lines.append(f"CP2 close go/no-go: **{payload['recommendations']['cp2_close']}**")
    lines.append(f"CP3 go/no-go: **{payload['recommendations']['cp3']}**")
    lines.append("")
    lines.append("## Lane Status")
    lines.append("")
    lines.append("| Lane | Repo | Status | Missing required artifacts |")
    lines.append("|---|---|---|---|")
    for row in payload["lanes"]:
        missing = ", ".join(f"`{p}`" for p in row["missingRequired"]) or "-"
        lines.append(
            f"| {row['lane']} | {row['repo']} | `{row['status']}` | {missing} |"
        )

    sw = payload["singleWriterGameCommand"]
    strict = payload["strictGuardrail"]
    owners = ", ".join(sw["owners"]) if sw["owners"] else "-"
    lines.append("")
    lines.append("## game.command Single-Writer Readiness")
    lines.append("")
    lines.append(f"- status: `{sw['status']}`")
    lines.append(f"- owners: {owners}")
    lines.append(f"- ready_for_cp3: `{str(sw['ready']).lower()}`")
    lines.append(
        "- strict_guardrail_verified: "
        f"`{str(strict['verified']).lower()}` "
        f"(enforced=`{str(strict['strictSingleWriterEnabled']).lower()}`, "
        f"single_writer_check=`{str(strict['singleWriterCheck']).lower()}`)"
    )
    if sw.get("failReasons"):
        lines.append(f"- fail_reasons: `{', '.join(sw['failReasons'])}`")

    lines.append("")
    lines.append("## Next Verify Commands")
    lines.append("")
    lines.append(
        "- `python3 scripts/governance/check_single_writer_capability.py --capability game.command`"
    )
    lines.append(
        "- `bash scripts/check_governance_guardrails.sh --emit-json artifacts/diagnostics/governance_guardrails_status.json`"
    )
    lines.append(
        "- `python3 -m pytest tests/test_check_single_writer_capability.py tests/test_adapter_plugins.py tests/test_capability_router_lifecycle_policy.py`"
    )

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Collect CP2 lane status and single-writer readiness."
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
            "artifacts/diagnostics/composition_maelstrom_cp2_collector_status.json"
        ),
        help="JSON report path (relative to repo root unless absolute).",
    )
    parser.add_argument(
        "--markdown-out",
        type=Path,
        default=Path(
            "docs/planning/COMPOSITION_MAELSTROM_CP2_COLLECTOR_STATUS_LATEST.md"
        ),
        help="Markdown report path (relative to repo root unless absolute).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = args.repo_root.resolve()

    lane_rows = _collect_lanes(root)
    single_writer = _load_single_writer(root)
    strict_guardrail = _load_strict_guardrail_state(root)

    all_complete = all(row["status"] == "complete" for row in lane_rows)
    cp2_execute_go = (
        "GO"
        if all(
            row["status"] == "complete"
            for row in lane_rows
            if row["lane"] in {"A", "C", "D", "E"}
        )
        else "NO-GO"
    )
    cp2_close_go = "GO" if all_complete else "NO-GO"
    cp3_go = (
        "GO"
        if all_complete
        and single_writer.get("ready")
        and strict_guardrail.get("verified")
        else "NO-GO"
    )

    payload: dict[str, Any] = {
        "schemaName": "CompositionMaelstromCP2CollectorStatus",
        "schemaVersion": "1.0.0",
        "generatedUtc": _now_utc(),
        "cycleId": args.cycle_id,
        "repoRoot": str(root),
        "lanes": lane_rows,
        "singleWriterGameCommand": single_writer,
        "strictGuardrail": strict_guardrail,
        "recommendations": {
            "cp2_execute": cp2_execute_go,
            "cp2_close": cp2_close_go,
            "cp3": cp3_go,
        },
    }

    json_out = _resolve(root, str(args.json_out))
    markdown_out = _resolve(root, str(args.markdown_out))
    _write_json(json_out, payload)
    _write_markdown(markdown_out, payload)

    print("composition-maelstrom-cp2-collector")
    print(f"json_report: {json_out}")
    print(f"markdown_report: {markdown_out}")
    print(f"cp2_execute_recommendation: {cp2_execute_go}")
    print(f"cp2_close_recommendation: {cp2_close_go}")
    print(f"cp3_recommendation: {cp3_go}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
