#!/usr/bin/env python3
"""Validate workspace repo registry scope for low-load operation."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Iterable


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Validate config/workspace/repos.txt remains within expected scope "
            "(primary-only by default)."
        )
    )
    parser.add_argument(
        "--repos-file",
        type=Path,
        default=Path("config/workspace/repos.txt"),
        help="Repo registry file to validate.",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root used for primary path resolution.",
    )
    parser.add_argument(
        "--max-repos",
        type=int,
        default=1,
        help="Maximum allowed repo entries (default: 1).",
    )
    parser.add_argument(
        "--allow",
        action="append",
        default=[],
        help=(
            "Additional allowed repo selector. Accepts absolute path, "
            "path relative to repo root, or repo name (leaf). Repeatable."
        ),
    )
    parser.add_argument(
        "--allow-any",
        action="store_true",
        help="Skip allowlist membership checks (still enforces count/primary rules).",
    )
    parser.add_argument(
        "--require-primary",
        action="store_true",
        help="Require the primary repo root to be present.",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        help="Optional output file for JSON summary.",
    )
    parser.add_argument(
        "--strict-exists",
        action="store_true",
        help="Fail if any listed repo path does not exist on disk.",
    )
    return parser.parse_args()


def windows_to_wsl(path_text: str) -> str | None:
    match = re.match(r"^([A-Za-z]):\\(.*)$", path_text.strip())
    if not match:
        return None
    drive = match.group(1).lower()
    rest = match.group(2).replace("\\", "/")
    return f"/mnt/{drive}/{rest}"


def normalize_path_text(path_text: str) -> str:
    raw = path_text.strip()
    if not raw:
        return raw

    wsl = windows_to_wsl(raw)
    if wsl is not None:
        raw = wsl

    # Normalize slash/case for stable comparisons across WSL/Windows.
    raw = raw.replace("\\", "/")
    if raw.startswith("/mnt/"):
        return raw.lower()
    return str(Path(raw)).replace("\\", "/")


def iter_repo_lines(path: Path) -> Iterable[str]:
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        yield line


def resolve_allow_selector(repo_root: Path, selector: str) -> set[str]:
    selector = selector.strip()
    if not selector:
        return set()

    values: set[str] = set()
    values.add(selector.lower())

    # Absolute/relative path selectors.
    selector_path = Path(selector)
    candidates: list[Path] = []
    if selector_path.is_absolute():
        candidates.append(selector_path)
    else:
        candidates.append(repo_root / selector)
        candidates.append(repo_root.parent / selector)

    wsl = windows_to_wsl(selector)
    if wsl is not None:
        candidates.append(Path(wsl))

    for candidate in candidates:
        values.add(normalize_path_text(str(candidate)))
        try:
            resolved = candidate.resolve()
            values.add(normalize_path_text(str(resolved)))
            values.add(resolved.name.lower())
        except OSError:
            continue

    values.add(Path(selector).name.lower())
    return values


def main() -> int:
    args = parse_args()

    if args.max_repos < 1:
        print("[error] --max-repos must be >= 1")
        return 2

    repo_root = args.repo_root.resolve()
    repos_file = args.repos_file
    if not repos_file.is_absolute():
        repos_file = (repo_root / repos_file).resolve()

    summary: dict[str, object] = {
        "repos_file": str(repos_file),
        "repo_root": str(repo_root),
        "max_repos": args.max_repos,
        "require_primary": bool(args.require_primary),
        "allow_any": bool(args.allow_any),
        "strict_exists": bool(args.strict_exists),
        "allowed_selectors": list(args.allow),
        "repos": [],
        "warnings": [],
        "errors": [],
        "ok": False,
    }

    if not repos_file.exists():
        summary["errors"] = [f"repos file not found: {repos_file}"]
        write_json(args.json_out, summary)
        print(f"[error] repos file not found: {repos_file}")
        return 2

    repos: list[str] = list(iter_repo_lines(repos_file))
    summary["repos"] = repos

    normalized_primary = normalize_path_text(str(repo_root))
    allow_set: set[str] = {normalized_primary, repo_root.name.lower()}
    for selector in args.allow:
        allow_set |= resolve_allow_selector(repo_root, selector)

    errors: list[str] = []
    warnings: list[str] = []

    if len(repos) > args.max_repos:
        errors.append(
            f"repo count {len(repos)} exceeds max {args.max_repos}"
        )

    has_primary = False
    for raw in repos:
        normalized = normalize_path_text(raw)
        leaf = Path(raw.replace("\\", "/")).name.lower()
        if normalized == normalized_primary or leaf == repo_root.name.lower():
            has_primary = True

        if args.strict_exists:
            check_candidate = Path(raw)
            if not check_candidate.is_absolute():
                wsl = windows_to_wsl(raw)
                if wsl is not None:
                    check_candidate = Path(wsl)
                else:
                    check_candidate = repo_root / raw
            if not check_candidate.exists():
                errors.append(f"missing path: {raw}")

        if args.allow_any:
            continue
        if normalized in allow_set or leaf in allow_set:
            continue
        warnings.append(f"repo outside allowlist: {raw}")

    if args.require_primary and not has_primary:
        errors.append(f"primary repo missing from registry: {repo_root}")

    if warnings:
        errors.append("registry includes repos outside allowlist")

    summary["warnings"] = warnings
    summary["errors"] = errors
    summary["ok"] = not errors
    write_json(args.json_out, summary)

    print("repo-scope-validate")
    print(f"repos_file: {repos_file}")
    print(f"repo_count: {len(repos)}")
    print(f"max_repos: {args.max_repos}")
    print(f"primary_present: {has_primary}")
    print(f"allowlist_size: {len(allow_set)}")
    if warnings:
        print(f"warnings: {len(warnings)}")
        for line in warnings:
            print(f"- {line}")
    if errors:
        print(f"errors: {len(errors)}")
        for line in errors:
            print(f"- {line}")
        return 2

    print("status: ok")
    return 0


def write_json(path: Path | None, payload: dict[str, object]) -> None:
    if path is None:
        return
    out = path
    if not out.is_absolute():
        out = Path.cwd() / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
