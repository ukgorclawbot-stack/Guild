#!/usr/bin/env python3
"""Check markdown files for missing relative links."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Iterable

LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def iter_md_files(repo_root: Path, roots: list[str]) -> Iterable[Path]:
    for rel_root in roots:
        base = (repo_root / rel_root).resolve()
        if base.is_file() and base.suffix.lower() == ".md":
            yield base
            continue
        if not base.exists():
            continue
        for path in base.rglob("*.md"):
            if path.is_file():
                yield path


def is_external(target: str) -> bool:
    return target.startswith(("http://", "https://", "mailto:", "#"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate relative markdown links")
    parser.add_argument(
        "--repo-root", default=".", help="Repository root directory (default: .)"
    )
    parser.add_argument(
        "--roots",
        nargs="+",
        default=["docs/ROADMAP.md", "docs/README.md", "docs/planning/README.md"],
        help="Markdown files or directories to scan",
    )
    parser.add_argument(
        "--fail-on-missing",
        action="store_true",
        help="Return non-zero when missing links are found",
    )
    args = parser.parse_args()

    repo_root = Path(args.repo_root).resolve()
    missing: list[tuple[Path, str, str]] = []

    for md_path in iter_md_files(repo_root, args.roots):
        try:
            text = md_path.read_text(encoding="utf-8")
        except Exception:
            continue
        for match in LINK_RE.finditer(text):
            raw_target = match.group(1).strip()
            if not raw_target or is_external(raw_target):
                continue
            target = raw_target.split("#", 1)[0].strip()
            if not target:
                continue
            if target.startswith("<") and target.endswith(">"):
                target = target[1:-1]
            resolved = (md_path.parent / target).resolve()
            if resolved.exists():
                continue

            suggestion = ""
            if target.startswith("docs/"):
                alt = (repo_root / target.removeprefix("docs/")).resolve()
                if alt.exists():
                    suggestion = target.removeprefix("docs/")

            missing.append((md_path.relative_to(repo_root), target, suggestion))

    print("markdown-link-check")
    print(f"repo: {repo_root}")
    print(f"roots: {', '.join(args.roots)}")
    print(f"missing_links: {len(missing)}")

    if missing:
        for path, target, suggestion in missing:
            if suggestion:
                print(f"- {path}: {target} (suggestion: {suggestion})")
            else:
                print(f"- {path}: {target}")

    if args.fail_on_missing and missing:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
