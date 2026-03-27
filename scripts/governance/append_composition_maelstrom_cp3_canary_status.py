#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
import re
from typing import Any


SNAPSHOT_HEADER_RE = re.compile(
    r"^## CP4-A Continuity Snapshot \([^)]+\)\s*$", flags=re.MULTILINE
)

CP4A_ROLLBACK_EVIDENCE_PATHS: tuple[str, ...] = (
    "artifacts/diagnostics/promotion_rollback_evidence_cp4a.json",
    "artifacts/diagnostics/promotion_rollback_evidence.json",
)


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve(root: Path, maybe_rel: Path) -> Path:
    if maybe_rel.is_absolute():
        return maybe_rel
    return root / maybe_rel


def _display_path(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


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


def _single_writer_summary(payload: dict[str, Any]) -> dict[str, Any]:
    rows = payload.get("capabilities", [])
    if not isinstance(rows, list):
        rows = []
    game_rows = [
        row
        for row in rows
        if isinstance(row, dict) and row.get("capability") == "game.command"
    ]
    if not game_rows:
        return {"ready": False, "owners": [], "status": "missing_game_command_row"}
    row = game_rows[0]
    owners = row.get("owners", [])
    if not isinstance(owners, list):
        owners = []
    return {
        "ready": bool(payload.get("ok")) and owners == ["maelstrom"],
        "owners": [str(x) for x in owners],
        "status": str(row.get("status") or "unknown"),
    }


def _strict_summary(payload: dict[str, Any]) -> dict[str, Any]:
    settings = payload.get("settings")
    checks = payload.get("checks")
    if not isinstance(settings, dict):
        settings = {}
    if not isinstance(checks, dict):
        checks = {}
    enforce = bool(settings.get("enforce_single_writer"))
    single_ok = bool(checks.get("single_writer_capability"))
    return {
        "enforceSingleWriter": enforce,
        "singleWriterCapabilityOk": single_ok,
        "verified": enforce and single_ok,
    }


def _rollback_summary(payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "present": bool(payload),
        "ok": bool(payload.get("ok")),
        "rollbackProven": bool(payload.get("rollbackProven")),
        "pilotId": str(payload.get("pilotId") or ""),
        "mode": str(payload.get("mode") or ""),
        "generatedUtc": str(payload.get("generatedUtc") or ""),
        "artifactPath": str(payload.get("_artifactPath") or ""),
        "source": str(payload.get("_source") or ""),
    }


def _collector_summary(payload: dict[str, Any]) -> dict[str, Any]:
    rec = payload.get("recommendations")
    lanes = payload.get("lanes")
    if not isinstance(rec, dict):
        rec = {}
    if not isinstance(lanes, list):
        lanes = []
    blockers: list[dict[str, Any]] = []
    for row in lanes:
        if not isinstance(row, dict):
            continue
        missing = row.get("missingRequired", [])
        if not isinstance(missing, list):
            missing = []
        if not missing:
            continue
        blockers.append(
            {
                "lane": str(row.get("lane") or "?"),
                "repo": str(row.get("repo") or "unknown"),
                "missingRequired": [str(x) for x in missing],
            }
        )
    return {
        "cp4aExecute": str(rec.get("cp4a_execute") or "UNKNOWN"),
        "cp4aClose": str(rec.get("cp4a_close") or "UNKNOWN"),
        "cp5Planning": str(rec.get("cp5_planning") or "UNKNOWN"),
        "blockers": blockers,
    }


def _build_snapshot_block(
    *,
    generated_utc: str,
    strict: dict[str, Any],
    single_writer: dict[str, Any],
    rollback: dict[str, Any],
    collector: dict[str, Any],
) -> str:
    owners = ", ".join(single_writer.get("owners", [])) or "-"
    lines: list[str] = []
    lines.append(f"## CP4-A Continuity Snapshot ({generated_utc})")
    lines.append("")
    lines.append(f"- strict_guardrail_verified: `{str(strict['verified']).lower()}`")
    lines.append(
        f"- strict_guardrail_state: `enforce_single_writer={str(strict['enforceSingleWriter']).lower()}`, "
        f"`single_writer_capability={str(strict['singleWriterCapabilityOk']).lower()}`"
    )
    lines.append(
        f"- single_writer_game_command: `ready={str(single_writer['ready']).lower()}`, "
        f"`status={single_writer['status']}`, `owners={owners}`"
    )
    lines.append(
        f"- rollback_evidence: `ok={str(rollback['ok']).lower()}`, "
        f"`rollbackProven={str(rollback['rollbackProven']).lower()}`, "
        f"`pilotId={rollback['pilotId'] or '-'}`"
    )
    lines.append(
        f"- rollback_evidence_artifact: `{rollback.get('artifactPath') or '-'}` "
        f"(source=`{rollback.get('source') or 'unknown'}`)"
    )
    lines.append(
        f"- cp4a_recommendations: `execute={collector['cp4aExecute']}`, "
        f"`close={collector['cp4aClose']}`, `cp5_planning={collector['cp5Planning']}`"
    )
    blockers = collector.get("blockers", [])
    if blockers:
        lines.append("- blockers:")
        for row in blockers:
            missing = ", ".join(row["missingRequired"])
            lines.append(f"  - lane {row['lane']} ({row['repo']}): {missing}")
    else:
        lines.append("- blockers: none")
    lines.append("")
    return "\n".join(lines)


def _build_header() -> str:
    return "\n".join(
        [
            "# Composition + Maelstrom CP3 Canary Status (2026-02-15)",
            "",
            "Status: Ongoing continuity log",
            "Cycle: `CHIMERA-V2-RESEARCH-AND-EXECUTION-2026-02-15`",
            "",
            "This file includes auto-appended CP4-A continuity snapshots.",
            "",
        ]
    )


def _split_snapshot_blocks(content: str) -> tuple[str, list[str]]:
    matches = list(SNAPSHOT_HEADER_RE.finditer(content))
    if not matches:
        normalized = content
        if normalized and not normalized.endswith("\n"):
            normalized += "\n"
        return normalized, []

    prefix = content[: matches[0].start()]
    if prefix and not prefix.endswith("\n"):
        prefix += "\n"

    blocks: list[str] = []
    for idx, match in enumerate(matches):
        start = match.start()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(content)
        block = content[start:end].strip()
        if block:
            blocks.append(block)
    return prefix, blocks


def _append_with_retention(existing: str, block: str, *, max_snapshots: int) -> str:
    prefix, blocks = _split_snapshot_blocks(existing)
    blocks.append(block.strip())
    if max_snapshots > 0 and len(blocks) > max_snapshots:
        blocks = blocks[-max_snapshots:]

    body = "\n\n".join(blocks).strip()
    head = prefix or ""
    if head and not head.endswith("\n\n"):
        head = head.rstrip("\n") + "\n\n"
    if not head and body:
        return body + "\n"
    return head + (body + "\n" if body else "")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Append a CP4-A continuity snapshot to the CP3 canary status doc."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root path.",
    )
    parser.add_argument(
        "--doc-path",
        type=Path,
        default=Path(
            "docs/planning/COMPOSITION_MAELSTROM_CP3_CANARY_STATUS_2026-02-15.md"
        ),
        help="Canary status markdown path.",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=Path(
            "artifacts/diagnostics/composition_maelstrom_cp3_canary_snapshot_latest.json"
        ),
        help="Snapshot JSON output path.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Return non-zero when required diagnostics are missing/invalid.",
    )
    parser.add_argument(
        "--max-snapshots",
        type=int,
        default=0,
        help=(
            "Keep only the most recent N continuity snapshots in the doc. "
            "0 keeps all snapshots (default)."
        ),
    )
    return parser.parse_args()


def _load_rollback_payload(root: Path) -> tuple[dict[str, Any], str | None]:
    for idx, rel in enumerate(CP4A_ROLLBACK_EVIDENCE_PATHS):
        path = root / rel
        payload, err = _read_json(path)
        if err == "missing":
            continue
        if not err:
            payload["_artifactPath"] = _display_path(root, path)
            payload["_source"] = "cp4a_scoped" if idx == 0 else "shared_legacy"
        return payload, err
    return {}, "missing"


def main() -> int:
    args = parse_args()
    root = args.repo_root.resolve()
    generated_utc = _now_utc()

    guardrail_path = root / "artifacts/diagnostics/governance_guardrails_status.json"
    single_writer_path = (
        root / "artifacts/diagnostics/single_writer_capability_status.json"
    )
    collector_path = (
        root / "artifacts/diagnostics/composition_maelstrom_cp4a_collector_status.json"
    )

    guardrail_raw, guardrail_err = _read_json(guardrail_path)
    single_raw, single_err = _read_json(single_writer_path)
    rollback_raw, rollback_err = _load_rollback_payload(root)
    collector_raw, collector_err = _read_json(collector_path)

    strict = _strict_summary(guardrail_raw)
    single = _single_writer_summary(single_raw)
    rollback = _rollback_summary(rollback_raw)
    collector = _collector_summary(collector_raw)

    issues: list[str] = []
    if guardrail_err:
        issues.append(f"governance_guardrails_status:{guardrail_err}")
    if single_err:
        issues.append(f"single_writer_capability_status:{single_err}")
    if rollback_err:
        issues.append(f"promotion_rollback_evidence:{rollback_err}")
    if collector_err:
        issues.append(f"composition_maelstrom_cp4a_collector_status:{collector_err}")

    snapshot = {
        "schemaName": "CompositionMaelstromCP3CanarySnapshot",
        "schemaVersion": "1.0.0",
        "generatedUtc": generated_utc,
        "strictGuardrail": strict,
        "singleWriterGameCommand": single,
        "rollbackEvidence": rollback,
        "cp4aCollector": collector,
        "issues": issues,
        "ok": len(issues) == 0,
        "maxSnapshots": max(0, int(args.max_snapshots)),
    }

    doc_path = _resolve(root, args.doc_path)
    doc_path.parent.mkdir(parents=True, exist_ok=True)
    prefix = (
        doc_path.read_text(encoding="utf-8") if doc_path.exists() else _build_header()
    )
    block = _build_snapshot_block(
        generated_utc=generated_utc,
        strict=strict,
        single_writer=single,
        rollback=rollback,
        collector=collector,
    )
    updated = _append_with_retention(
        prefix,
        block,
        max_snapshots=max(0, int(args.max_snapshots)),
    )
    doc_path.write_text(updated, encoding="utf-8")

    json_out = _resolve(root, args.json_out)
    json_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")

    print("composition-maelstrom-cp3-canary-append")
    print(f"doc_path: {doc_path}")
    print(f"json_report: {json_out}")
    print(f"issues: {len(issues)}")
    print(f"status: {'ok' if len(issues) == 0 else 'degraded'}")

    if args.strict and issues:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
