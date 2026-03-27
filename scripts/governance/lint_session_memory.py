#!/usr/bin/env python3
"""Lint SESSION_MEMORY artifacts for required continuity sections."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


DEFAULT_GLOB = ".aas/alignment/SESSION_MEMORY_*.md"

REQUIRED_HEADINGS = [
    "Objective And Constraints",
    "Operational Memory",
    "Contextual Memory",
    "Environmental Memory",
    "Resource Memory",
    "Diagnostics Memory",
    "Checkpoints",
    "Handoff Snapshot",
    "Next Agent Prompt Output",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lint session memory artifacts for governance-required sections."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root path.",
    )
    parser.add_argument(
        "--glob",
        action="append",
        dest="globs",
        help=f"Glob pattern relative to repo root (default: {DEFAULT_GLOB}).",
    )
    parser.add_argument(
        "--require-files",
        action="store_true",
        help="Fail if no files match the provided/default glob.",
    )
    parser.add_argument(
        "--require-checkpoint-entry",
        action="store_true",
        help="Require at least one '- Timestamp:' style checkpoint entry.",
    )
    parser.add_argument(
        "--require-fallback-ledger",
        action="store_true",
        help="Require explicit guild fallback ledger markers.",
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="Always return success; useful during staged rollout.",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        help="Optional JSON report path.",
    )
    return parser.parse_args()


def write_report(path: Path | None, payload: dict[str, Any]) -> None:
    if path is None:
        return
    out = path if path.is_absolute() else (Path.cwd() / path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def resolve_files(repo_root: Path, globs: list[str]) -> list[Path]:
    seen: set[Path] = set()
    out: list[Path] = []
    for pattern in globs:
        for p in sorted(repo_root.glob(pattern)):
            if not p.is_file():
                continue
            rp = p.resolve()
            if rp in seen:
                continue
            seen.add(rp)
            out.append(rp)
    return out


def _heading_exists(text: str, heading: str) -> bool:
    pattern = re.compile(rf"(?mi)^\s*##\s+{re.escape(heading)}\s*$")
    return bool(pattern.search(text))


def _checkpoint_entry_exists(text: str) -> bool:
    return bool(re.search(r"(?mi)^\s*-\s*Timestamp\s*:", text))


def _fallback_ledger_exists(text: str) -> bool:
    patterns = [
        r"(?mi)^\s*##\s+Guild Fallback Ledger\s*$",
        r"(?mi)fallback mode",
        r"(?mi)local task ledger",
    ]
    return all(bool(re.search(p, text)) for p in patterns)


def lint_file(path: Path, repo_root: Path, args: argparse.Namespace) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="replace")
    errors: list[str] = []
    warnings: list[str] = []

    missing = [h for h in REQUIRED_HEADINGS if not _heading_exists(text, h)]
    for heading in missing:
        errors.append(f"missing required heading: {heading}")

    if args.require_checkpoint_entry and not _checkpoint_entry_exists(text):
        errors.append("missing checkpoint entry ('- Timestamp: ...')")
    elif not _checkpoint_entry_exists(text):
        warnings.append("no checkpoint entries found yet")

    if args.require_fallback_ledger and not _fallback_ledger_exists(text):
        errors.append("missing guild fallback ledger markers")

    return {
        "path": str(path.relative_to(repo_root)),
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "missing_headings": missing,
    }


def main() -> int:
    args = parse_args()
    repo_root = args.repo_root.resolve()
    globs = args.globs or [DEFAULT_GLOB]
    files = resolve_files(repo_root, globs)

    report: dict[str, Any] = {
        "repo_root": str(repo_root),
        "globs": globs,
        "files_scanned": len(files),
        "require_files": bool(args.require_files),
        "results": [],
        "warnings": [],
        "errors": [],
        "ok": True,
    }

    if len(files) == 0 and args.require_files:
        report["errors"].append("no session memory files matched provided/default glob")

    for f in files:
        result = lint_file(f, repo_root, args)
        report["results"].append(result)
        report["warnings"].extend([f"{result['path']}: {w}" for w in result["warnings"]])
        report["errors"].extend([f"{result['path']}: {e}" for e in result["errors"]])

    report["ok"] = len(report["errors"]) == 0
    write_report(args.json_out, report)

    print("session-memory-lint")
    print(f"files_scanned: {report['files_scanned']}")
    print(f"warnings: {len(report['warnings'])}")
    print(f"errors: {len(report['errors'])}")
    if report["warnings"]:
        for warning in report["warnings"]:
            print(f"- warn: {warning}")
    if report["errors"]:
        for error in report["errors"]:
            print(f"- error: {error}")

    if report["ok"] or args.report_only:
        print("status: ok" if report["ok"] else "status: report-only")
        return 0

    print("status: failed")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
