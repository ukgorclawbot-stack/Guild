#!/usr/bin/env python3
"""Run a continuity drill across session memory + handoff artifacts."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SESSION_GLOB = ".aas/alignment/SESSION_MEMORY_*.md"
HANDOFF_GLOB = ".aas/alignment/HANDOFF_NEXT_AGENT_*.md"

REQUIRED_HEADINGS = [
    "Objective And Constraints",
    "Operational Memory",
    "Contextual Memory",
    "Environmental Memory",
    "Resource Memory",
    "Diagnostics Memory",
    "Checkpoints",
    "Handoff Snapshot",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run restart/handoff continuity drill and emit evidence."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root path.",
    )
    parser.add_argument(
        "--session-glob",
        default=SESSION_GLOB,
        help=f"Session memory glob (default: {SESSION_GLOB})",
    )
    parser.add_argument(
        "--handoff-glob",
        default=HANDOFF_GLOB,
        help=f"Handoff glob (default: {HANDOFF_GLOB})",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=Path("artifacts/diagnostics/handoff_continuity_drill.json"),
        help="Output evidence path.",
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="Always exit success for staged rollout.",
    )
    parser.add_argument(
        "--simulate-guild-unavailable",
        action="store_true",
        help="Simulate guild outage and validate fallback-ledger behavior.",
    )
    parser.add_argument(
        "--guild-fallback-command",
        default="python3 scripts/aas_cli.py task list",
        help="Optional local fallback command used during guild-outage simulation.",
    )
    parser.add_argument(
        "--run-guild-fallback-command",
        action="store_true",
        help="Execute guild fallback command during simulation.",
    )
    return parser.parse_args()


def _heading_exists(text: str, heading: str) -> bool:
    marker = f"## {heading}"
    return marker.lower() in text.lower()


def _checkpoint_exists(text: str) -> bool:
    return "- Timestamp:" in text or "- timestamp:" in text


def _next_agent_block_exists(text: str) -> bool:
    return ("NEXT_AGENT_PROMPT_BEGIN" in text) and ("NEXT_AGENT_PROMPT_END" in text)


def _fallback_ledger_exists(text: str) -> bool:
    patterns = [
        r"(?mi)^\s*##\s+Guild Fallback Ledger\s*$",
        r"(?mi)fallback mode",
        r"(?mi)local task ledger",
    ]
    return all(bool(re.search(p, text)) for p in patterns)


def _run_command(command: str) -> dict[str, Any]:
    try:
        proc = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        return {
            "command": command,
            "applied": True,
            "exitCode": int(proc.returncode),
            "ok": proc.returncode == 0,
            "stdoutTail": str(proc.stdout or "")[-4000:],
            "stderrTail": str(proc.stderr or "")[-4000:],
        }
    except subprocess.TimeoutExpired as exc:
        return {
            "command": command,
            "applied": True,
            "exitCode": 124,
            "ok": False,
            "stdoutTail": str(exc.stdout or "")[-4000:] if isinstance(exc.stdout, str) else "",
            "stderrTail": str(exc.stderr or "")[-4000:] if isinstance(exc.stderr, str) else "timeout",
        }


def _latest_file(root: Path, glob: str) -> Path | None:
    files = [p for p in root.glob(glob) if p.is_file()]
    if not files:
        return None
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return files[0]


def main() -> int:
    args = parse_args()
    repo_root = args.repo_root.resolve()
    session_file = _latest_file(repo_root, args.session_glob)
    handoff_file = _latest_file(repo_root, args.handoff_glob)

    errors: list[str] = []
    warnings: list[str] = []

    session_checks = {
        "filePresent": bool(session_file is not None),
        "requiredHeadingsOk": False,
        "checkpointPresent": False,
    }
    handoff_checks = {
        "filePresent": bool(handoff_file is not None),
        "nextAgentBlockPresent": False,
    }
    guild_fallback_sim = {
        "simulated": bool(args.simulate_guild_unavailable),
        "fallbackLedgerPresent": False,
        "command": str(args.guild_fallback_command),
        "commandResult": {
            "applied": False,
            "ok": None,
            "exitCode": None,
            "stdoutTail": "",
            "stderrTail": "",
        },
        "ok": True,
    }

    if session_file is None:
        errors.append("no session memory artifact found")
    else:
        text = session_file.read_text(encoding="utf-8", errors="replace")
        missing = [h for h in REQUIRED_HEADINGS if not _heading_exists(text, h)]
        session_checks["requiredHeadingsOk"] = len(missing) == 0
        if missing:
            errors.append(
                f"session memory missing headings: {', '.join(missing)}"
            )
        session_checks["checkpointPresent"] = _checkpoint_exists(text)
        if not session_checks["checkpointPresent"]:
            warnings.append("session memory has no checkpoint entries yet")
        guild_fallback_sim["fallbackLedgerPresent"] = _fallback_ledger_exists(text)
        if args.simulate_guild_unavailable and not guild_fallback_sim["fallbackLedgerPresent"]:
            errors.append("guild-unavailable simulation failed: fallback ledger markers missing")

    if handoff_file is None:
        errors.append("no handoff artifact found")
    else:
        text = handoff_file.read_text(encoding="utf-8", errors="replace")
        handoff_checks["nextAgentBlockPresent"] = _next_agent_block_exists(text)
        if not handoff_checks["nextAgentBlockPresent"]:
            errors.append("handoff missing NEXT_AGENT_PROMPT_BEGIN/END block")

    if args.simulate_guild_unavailable and args.run_guild_fallback_command:
        cmd_result = _run_command(str(args.guild_fallback_command))
        guild_fallback_sim["commandResult"] = cmd_result
        if not bool(cmd_result.get("ok")):
            errors.append("guild fallback command failed during simulation")

    ok = len(errors) == 0
    guild_fallback_sim["ok"] = bool(
        guild_fallback_sim["fallbackLedgerPresent"]
        and (
            (not args.run_guild_fallback_command)
            or bool(guild_fallback_sim["commandResult"].get("ok"))
        )
    )
    payload: dict[str, Any] = {
        "schemaName": "HandoffContinuityDrillResult",
        "schemaVersion": "1.0.0",
        "generatedUtc": datetime.now(timezone.utc).isoformat(),
        "repoRoot": str(repo_root),
        "sessionFile": str(session_file.relative_to(repo_root)) if session_file else None,
        "handoffFile": str(handoff_file.relative_to(repo_root)) if handoff_file else None,
        "sessionChecks": session_checks,
        "handoffChecks": handoff_checks,
        "guildFallbackSimulation": guild_fallback_sim,
        "warnings": warnings,
        "errors": errors,
        "ok": bool(ok),
    }

    out = args.json_out if args.json_out.is_absolute() else (Path.cwd() / args.json_out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    print("handoff-continuity-drill")
    print(f"session_file: {payload['sessionFile']}")
    print(f"handoff_file: {payload['handoffFile']}")
    print(f"warnings: {len(warnings)}")
    print(f"errors: {len(errors)}")
    print(f"status: {'ok' if ok else 'failed'}")
    print(f"wrote: {out}")

    if ok or args.report_only:
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
