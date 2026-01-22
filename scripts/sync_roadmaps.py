#!/usr/bin/env python3
"""
Sync guild master roadmap with repo-specific roadmaps.

Usage:
  python scripts/sync_roadmaps.py --push
  python scripts/sync_roadmaps.py --pull
  python scripts/sync_roadmaps.py --push --repo AaroneousAutomationSuite
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Optional, List
import argparse
import re


MASTER_PATH = Path("guild/ROADMAP.md")


@dataclass(frozen=True)
class RepoSpec:
    name: str
    roadmap_path: Path


REPOS = [
    RepoSpec("AaroneousAutomationSuite", Path("docs/ROADMAP.md")),
    RepoSpec("Maelstrom", Path("Maelstrom/docs/ROADMAP.md")),
    RepoSpec("Merlin", Path("Merlin/MERLIN_ROADMAP.md")),
]


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def extract_section(master_text: str, repo_name: str) -> Optional[str]:
    begin = f"<!-- BEGIN:REPO:{repo_name} -->"
    end = f"<!-- END:REPO:{repo_name} -->"
    start = master_text.find(begin)
    end_index = master_text.find(end)
    if start == -1 or end_index == -1 or end_index < start:
        return None
    start += len(begin)
    return master_text[start:end_index].strip("\n")


def replace_section(
    master_text: str, repo_name: str, repo_content: str
) -> Optional[str]:
    begin = f"<!-- BEGIN:REPO:{repo_name} -->"
    end = f"<!-- END:REPO:{repo_name} -->"
    pattern = re.compile(re.escape(begin) + r"(.*?)" + re.escape(end), re.DOTALL)
    match = pattern.search(master_text)
    if not match:
        return None
    normalized = repo_content.strip("\n")
    block = begin + "\n" + normalized + "\n" + end
    return master_text[: match.start()] + block + master_text[match.end() :]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Sync guild master roadmap with repo-specific roadmaps."
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--push",
        action="store_true",
        help="Push master roadmap sections into repo roadmaps.",
    )
    mode.add_argument(
        "--pull",
        action="store_true",
        help="Pull repo roadmaps into the master roadmap.",
    )
    parser.add_argument(
        "--repo",
        action="append",
        choices=[repo.name for repo in REPOS],
        help="Limit sync to a specific repo (can be repeated).",
    )
    return parser.parse_args()


def select_repos(names: Optional[List[str]]) -> List[RepoSpec]:
    if not names:
        return REPOS
    selected = [repo for repo in REPOS if repo.name in names]
    missing = sorted(set(names) - {repo.name for repo in selected})
    if missing:
        raise SystemExit(f"Unknown repo(s): {', '.join(missing)}")
    return selected


def push(master_text: str, repos: List[RepoSpec]) -> None:
    for repo in repos:
        section = extract_section(master_text, repo.name)
        if section is None:
            print(f"[warn] Missing section for {repo.name} in {MASTER_PATH}")
            continue
        new_content = section.strip() + "\n"
        if repo.roadmap_path.exists():
            existing = read_text(repo.roadmap_path)
            if existing == new_content:
                print(f"[skip] {repo.roadmap_path} already up to date")
                continue
        write_text(repo.roadmap_path, new_content)
        print(f"[write] {repo.roadmap_path}")


def pull(master_text: str, repos: List[RepoSpec]) -> None:
    updated = master_text
    changed = False
    for repo in repos:
        if not repo.roadmap_path.exists():
            print(f"[warn] Missing roadmap for {repo.name}: {repo.roadmap_path}")
            continue
        repo_content = read_text(repo.roadmap_path).strip("\n")
        replaced = replace_section(updated, repo.name, repo_content)
        if replaced is None:
            print(f"[warn] Missing markers for {repo.name} in {MASTER_PATH}")
            continue
        if replaced != updated:
            changed = True
            updated = replaced
            print(f"[merge] {repo.name} -> {MASTER_PATH}")
        else:
            print(f"[skip] {repo.name} already up to date")

    if changed:
        write_text(MASTER_PATH, updated if updated.endswith("\n") else updated + "\n")
        print(f"[write] {MASTER_PATH}")
    else:
        print(f"[ok] {MASTER_PATH} unchanged")


def main() -> None:
    args = parse_args()
    if not MASTER_PATH.exists():
        raise SystemExit(f"Master roadmap not found: {MASTER_PATH}")

    repos = select_repos(args.repo)
    master_text = read_text(MASTER_PATH)

    if args.push:
        push(master_text, repos)
    else:
        pull(master_text, repos)


if __name__ == "__main__":
    main()
