#!/usr/bin/env python3
"""Detect session memory artifacts that should be compacted."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


DEFAULT_GLOB = ".aas/alignment/SESSION_MEMORY_*.md"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Check session memory artifacts against compaction thresholds."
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
        "--max-bytes",
        type=int,
        default=250_000,
        help="Compaction byte threshold (default: 250000).",
    )
    parser.add_argument(
        "--max-lines",
        type=int,
        default=2_500,
        help="Compaction line threshold (default: 2500).",
    )
    parser.add_argument(
        "--require-files",
        action="store_true",
        help="Fail if no files match the provided/default glob.",
    )
    parser.add_argument(
        "--fail-on-recommend",
        action="store_true",
        help="Exit non-zero if any artifact exceeds thresholds.",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        help="Optional JSON report output path.",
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


def check_file(path: Path, repo_root: Path, max_bytes: int, max_lines: int) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="replace")
    byte_count = len(text.encode("utf-8"))
    line_count = text.count("\n") + (0 if text.endswith("\n") or len(text) == 0 else 1)

    recommend = (byte_count > max_bytes) or (line_count > max_lines)
    reasons: list[str] = []
    if byte_count > max_bytes:
        reasons.append(f"bytes>{max_bytes}")
    if line_count > max_lines:
        reasons.append(f"lines>{max_lines}")

    return {
        "path": str(path.relative_to(repo_root)),
        "bytes": byte_count,
        "lines": line_count,
        "recommend_compaction": recommend,
        "reasons": reasons,
    }


def main() -> int:
    args = parse_args()
    repo_root = args.repo_root.resolve()
    globs = args.globs or [DEFAULT_GLOB]
    files = resolve_files(repo_root, globs)

    report: dict[str, Any] = {
        "repo_root": str(repo_root),
        "globs": globs,
        "max_bytes": int(args.max_bytes),
        "max_lines": int(args.max_lines),
        "files_scanned": len(files),
        "results": [],
        "errors": [],
        "recommendations": [],
        "ok": True,
    }

    if len(files) == 0 and args.require_files:
        report["errors"].append("no session memory files matched provided/default glob")

    for f in files:
        result = check_file(
            f, repo_root=repo_root, max_bytes=args.max_bytes, max_lines=args.max_lines
        )
        report["results"].append(result)
        if result["recommend_compaction"]:
            report["recommendations"].append(
                f"{result['path']}: {','.join(result['reasons'])}"
            )

    report["ok"] = len(report["errors"]) == 0 and (
        (not args.fail_on_recommend) or len(report["recommendations"]) == 0
    )
    write_report(args.json_out, report)

    print("session-memory-compaction-check")
    print(f"files_scanned: {report['files_scanned']}")
    print(f"recommendations: {len(report['recommendations'])}")
    print(f"errors: {len(report['errors'])}")
    if report["recommendations"]:
        for rec in report["recommendations"]:
            print(f"- recommend: {rec}")
    if report["errors"]:
        for err in report["errors"]:
            print(f"- error: {err}")

    if report["ok"]:
        print("status: ok")
        return 0

    print("status: failed")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
