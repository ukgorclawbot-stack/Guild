#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve(root: Path, maybe_rel: Path) -> Path:
    if maybe_rel.is_absolute():
        return maybe_rel
    return root / maybe_rel


def _read_text(path: Path) -> tuple[str, str | None]:
    if not path.exists():
        return "", "missing"
    try:
        return path.read_text(encoding="utf-8"), None
    except Exception:
        return "", "read_error"


def _read_json(path: Path) -> tuple[dict[str, Any], str | None]:
    if not path.exists():
        return {}, "missing"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            return payload, None
        return {}, "not_object"
    except Exception:
        return {}, "invalid_json"


def _contains_recommendation(md: str, label: str, value: str) -> bool:
    needle = f"{label}: **{value}**"
    return needle in md


def _contains_unified_recommendation(md: str, label: str, value: str) -> bool:
    return f"- {label}: **{value}**" in md


def _extract_blocker_state_section(md: str) -> str:
    marker = "Current blocker state:"
    if marker not in md:
        return ""
    tail = md.split(marker, 1)[1]
    for stop in ("Latest lane highlights", "CP5 planning readiness"):
        if stop in tail:
            tail = tail.split(stop, 1)[0]
    return tail.strip()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Check CP4-A collector/doc/work-packet consistency for status drift."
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
        help="CP4-A collector JSON path.",
    )
    parser.add_argument(
        "--cp4a-markdown",
        type=Path,
        default=Path("docs/planning/COMPOSITION_MAELSTROM_CP4A_COLLECTOR_STATUS_LATEST.md"),
        help="CP4-A collector markdown path.",
    )
    parser.add_argument(
        "--cp3-doc",
        type=Path,
        default=Path("docs/planning/COMPOSITION_MAELSTROM_CP3_CANARY_STATUS_2026-02-15.md"),
        help="CP3 canary status markdown path.",
    )
    parser.add_argument(
        "--work-packet",
        type=Path,
        default=Path("docs/work_packets/0011-composition-maelstrom-cp4a-canary-execution.md"),
        help="CP4-A work packet path.",
    )
    parser.add_argument(
        "--unified-packet",
        type=Path,
        default=Path(
            "docs/planning/COMPOSITION_MAELSTROM_UNIFIED_DECISION_PACKET_2026-02-15.md"
        ),
        help="Unified composition/maelstrom decision packet path.",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=Path(
            "artifacts/diagnostics/composition_maelstrom_doc_consistency_status.json"
        ),
        help="Consistency report JSON output path.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail when warnings are present.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = args.repo_root.resolve()

    collector_path = _resolve(root, args.collector_json)
    cp4a_md_path = _resolve(root, args.cp4a_markdown)
    cp3_doc_path = _resolve(root, args.cp3_doc)
    work_packet_path = _resolve(root, args.work_packet)
    unified_packet_path = _resolve(root, args.unified_packet)

    collector, collector_err = _read_json(collector_path)
    cp4a_md, cp4a_err = _read_text(cp4a_md_path)
    cp3_md, cp3_err = _read_text(cp3_doc_path)
    wp_md, wp_err = _read_text(work_packet_path)
    unified_md, unified_err = _read_text(unified_packet_path)

    warnings: list[str] = []
    errors: list[str] = []

    if collector_err:
        errors.append(f"collector_json:{collector_err}")
    if cp4a_err:
        errors.append(f"cp4a_markdown:{cp4a_err}")
    if cp3_err:
        warnings.append(f"cp3_doc:{cp3_err}")
    if wp_err:
        warnings.append(f"work_packet:{wp_err}")
    if unified_err:
        warnings.append(f"unified_packet:{unified_err}")

    rec = collector.get("recommendations", {}) if isinstance(collector, dict) else {}
    if not isinstance(rec, dict):
        rec = {}
    execute = str(rec.get("cp4a_execute") or "UNKNOWN")
    close = str(rec.get("cp4a_close") or "UNKNOWN")
    cp5 = str(rec.get("cp5_planning") or "UNKNOWN")
    lanes = collector.get("lanes", []) if isinstance(collector, dict) else []
    if not isinstance(lanes, list):
        lanes = []
    collector_blocked = any(
        isinstance(row, dict) and bool(row.get("missingRequired")) for row in lanes
    )

    if cp4a_md and not _contains_recommendation(cp4a_md, "CP4-A execute go/no-go", execute):
        warnings.append("cp4a_markdown:execute_recommendation_mismatch")
    if cp4a_md and not _contains_recommendation(cp4a_md, "CP4-A close go/no-go", close):
        warnings.append("cp4a_markdown:close_recommendation_mismatch")
    if cp4a_md and not _contains_recommendation(cp4a_md, "CP5 planning go/no-go", cp5):
        warnings.append("cp4a_markdown:cp5_recommendation_mismatch")

    if cp3_md:
        if f"`execute={execute}`" not in cp3_md and f"**{execute}**" not in cp3_md:
            warnings.append("cp3_doc:execute_recommendation_not_observed")
        if f"`close={close}`" not in cp3_md and f"**{close}**" not in cp3_md:
            warnings.append("cp3_doc:close_recommendation_not_observed")

    if wp_md:
        claims_closed = "CP4-A is closed." in wp_md
        claims_cp5_go = "Proceed with CP5 planning" in wp_md
        if close != "GO" and claims_closed:
            warnings.append("work_packet_claims_closed_but_collector_not_go")
        if cp5 != "GO" and claims_cp5_go:
            warnings.append("work_packet_claims_cp5_go_but_collector_not_go")
        if close == "GO" and "CP4-A is closed." not in wp_md:
            warnings.append("work_packet_missing_closed_statement_for_go")

    if unified_md:
        if "## CP4-A Snapshot (Latest)" not in unified_md:
            warnings.append("unified_packet:missing_cp4a_snapshot_section")
        if (
            "COMPOSITION_MAELSTROM_CP4A_COLLECTOR_STATUS_LATEST.md"
            not in unified_md
        ):
            warnings.append("unified_packet:missing_cp4a_collector_reference")
        if not _contains_unified_recommendation(unified_md, "CP4-A execute", execute):
            warnings.append("unified_packet:execute_recommendation_mismatch")
        if not _contains_unified_recommendation(unified_md, "CP4-A close", close):
            warnings.append("unified_packet:close_recommendation_mismatch")
        if not _contains_unified_recommendation(unified_md, "CP5 planning", cp5):
            warnings.append("unified_packet:cp5_recommendation_mismatch")

        blocker_state = _extract_blocker_state_section(unified_md).lower()
        if collector_blocked and blocker_state and "none" in blocker_state:
            warnings.append("unified_packet:claims_no_blockers_but_collector_has_blockers")
        if not collector_blocked and blocker_state and "none" not in blocker_state:
            warnings.append("unified_packet:missing_no_blockers_statement")

    ok = len(errors) == 0 and len(warnings) == 0
    payload: dict[str, Any] = {
        "schemaName": "CompositionMaelstromDocConsistencyStatus",
        "schemaVersion": "1.0.0",
        "generatedUtc": _now_utc(),
        "collectorJson": str(collector_path),
        "cp4aMarkdown": str(cp4a_md_path),
        "cp3Doc": str(cp3_doc_path),
        "workPacket": str(work_packet_path),
        "unifiedPacket": str(unified_packet_path),
        "recommendations": {
            "cp4a_execute": execute,
            "cp4a_close": close,
            "cp5_planning": cp5,
        },
        "warnings": warnings,
        "errors": errors,
        "ok": ok,
    }

    json_out = _resolve(root, args.json_out)
    json_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    print("composition-maelstrom-doc-consistency")
    print(f"json_report: {json_out}")
    print(f"warnings: {len(warnings)}")
    print(f"errors: {len(errors)}")
    print(f"status: {'ok' if ok else 'degraded'}")

    if errors:
        return 2
    if args.strict and warnings:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
