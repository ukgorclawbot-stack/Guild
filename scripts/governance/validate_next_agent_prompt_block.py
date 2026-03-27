#!/usr/bin/env python3
"""Validate NEXT_AGENT_PROMPT_BEGIN/END blocks in handoff/session artifacts."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

DEFAULT_GLOBS = [
    ".aas/alignment/SESSION_MEMORY_*.md",
    ".aas/alignment/HANDOFF_NEXT_AGENT_*.md",
]

BEGIN_MARKER = "NEXT_AGENT_PROMPT_BEGIN"
END_MARKER = "NEXT_AGENT_PROMPT_END"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate next-agent prompt blocks in markdown artifacts"
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root",
    )
    parser.add_argument(
        "--glob",
        dest="globs",
        action="append",
        help=(
            "Glob pattern relative to repo root. "
            "Can be repeated. Defaults to session memory + handoff patterns."
        ),
    )
    parser.add_argument(
        "--require-files",
        action="store_true",
        help="Fail when no files match the provided/default patterns",
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="Always return success; useful for optional CI visibility",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        help="Optional JSON report output path",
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


def validate_file(path: Path, repo_root: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="replace")
    begin_count = text.count(BEGIN_MARKER)
    end_count = text.count(END_MARKER)
    begin_index = text.find(BEGIN_MARKER)
    end_index = text.find(END_MARKER)

    errors: list[str] = []
    warnings: list[str] = []

    if begin_count == 0:
        errors.append("missing NEXT_AGENT_PROMPT_BEGIN marker")
    if end_count == 0:
        errors.append("missing NEXT_AGENT_PROMPT_END marker")
    if begin_count > 1:
        warnings.append(f"multiple begin markers found ({begin_count})")
    if end_count > 1:
        warnings.append(f"multiple end markers found ({end_count})")

    if begin_index >= 0 and end_index >= 0 and end_index < begin_index:
        errors.append("marker order invalid: end appears before begin")

    rel = str(path.relative_to(repo_root))
    return {
        "path": rel,
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "begin_count": begin_count,
        "end_count": end_count,
    }


def main() -> int:
    args = parse_args()
    repo_root = args.repo_root.resolve()
    globs = args.globs or list(DEFAULT_GLOBS)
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
        report["errors"].append("no files matched provided/default glob patterns")

    for f in files:
        result = validate_file(f, repo_root)
        report["results"].append(result)
        report["warnings"].extend([f"{result['path']}: {w}" for w in result["warnings"]])
        report["errors"].extend([f"{result['path']}: {e}" for e in result["errors"]])

    report["ok"] = len(report["errors"]) == 0
    write_report(args.json_out, report)

    print("next-agent-prompt-validate")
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

