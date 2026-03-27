#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path

MANAGED_BEGIN = "# >>> AAS search scope (managed) >>>"
MANAGED_END = "# <<< AAS search scope (managed) <<<"

IGNORE_PATTERNS = [
    "# Keep local search/indexing scoped to active source.",
    ".git/**",
    "",
    "# Python environments and caches",
    ".venv/**",
    ".venv*/**",
    "venv/**",
    "venv*/**",
    "env/**",
    "__pycache__/**",
    ".mypy_cache/**",
    ".pytest_cache/**",
    ".ruff_cache/**",
    ".hypothesis/**",
    ".cache/**",
    "",
    "# Node and package caches",
    "node_modules/**",
    "",
    "# Build outputs",
    "dist/**",
    "build/**",
    "out/**",
    "target/**",
    "bin/**",
    "obj/**",
    "publish/**",
    "",
    "# IDE caches",
    ".vs/**",
    ".idea/**",
    ".gradle/**",
    ".gradle-local/**",
    ".kotlin/**",
    ".m2/**",
    "",
    "# Logs and generated runtime data",
    "logs/**",
    "*.log",
    "*.log.*",
    "artifacts/**",
    "backups/**",
    "temp/**",
    "data/**",
    "screenshots/**",
    "worktrees/**",
    "merlin_chat_history/**",
    "",
    "# Local search-index caches",
    "tools/search-index/index/**",
    "tools/search-index/state/**",
    "tools/search-index/logs/**",
    "tools/search-index/index.tmp.*",
    "",
    "# Large vendored subtree",
    "Maelstrom/src/ProjectMaelstrom/Scripts/Library/**",
]

SEARCH_EXCLUDE = {
    "**/.git/**": True,
    "**/.venv/**": True,
    "**/.venv*/**": True,
    "**/venv/**": True,
    "**/venv*/**": True,
    "**/env/**": True,
    "**/__pycache__/**": True,
    "**/.mypy_cache/**": True,
    "**/.pytest_cache/**": True,
    "**/.ruff_cache/**": True,
    "**/.hypothesis/**": True,
    "**/.cache/**": True,
    "**/node_modules/**": True,
    "**/dist/**": True,
    "**/build/**": True,
    "**/out/**": True,
    "**/target/**": True,
    "**/bin/**": True,
    "**/obj/**": True,
    "**/publish/**": True,
    "**/logs/**": True,
    "**/artifacts/**": True,
    "**/backups/**": True,
    "**/temp/**": True,
    "**/data/**": True,
    "**/screenshots/**": True,
    "**/worktrees/**": True,
    "**/aider_repo/**": True,
    "**/merlin_chat_history/**": True,
    "**/Maelstrom/src/ProjectMaelstrom/Scripts/Library/**": True,
    "**/.vs/**": True,
    "**/.idea/**": True,
    "**/.gradle/**": True,
    "**/.gradle-local/**": True,
    "**/.kotlin/**": True,
    "**/.m2/**": True,
    "**/tools/search-index/index/**": True,
    "**/tools/search-index/state/**": True,
    "**/tools/search-index/logs/**": True,
    "**/tools/search-index/index.tmp.*": True,
}

WATCHER_EXCLUDE = {
    "**/.git/**": True,
    "**/.venv/**": True,
    "**/.venv*/**": True,
    "**/venv/**": True,
    "**/venv*/**": True,
    "**/env/**": True,
    "**/__pycache__/**": True,
    "**/.mypy_cache/**": True,
    "**/.pytest_cache/**": True,
    "**/.ruff_cache/**": True,
    "**/.hypothesis/**": True,
    "**/.cache/**": True,
    "**/node_modules/**": True,
    "**/dist/**": True,
    "**/build/**": True,
    "**/out/**": True,
    "**/target/**": True,
    "**/bin/**": True,
    "**/obj/**": True,
    "**/publish/**": True,
    "**/logs/**": True,
    "**/artifacts/**": True,
    "**/backups/**": True,
    "**/temp/**": True,
    "**/data/**": True,
    "**/screenshots/**": True,
    "**/worktrees/**": True,
    "**/aider_repo/**": True,
    "**/merlin_chat_history/**": True,
    "**/Maelstrom/src/ProjectMaelstrom/Scripts/Library/**": True,
    "**/.vs/**": True,
    "**/.idea/**": True,
    "**/.gradle/**": True,
    "**/.gradle-local/**": True,
    "**/.kotlin/**": True,
    "**/.m2/**": True,
    "**/tools/search-index/index/**": True,
    "**/tools/search-index/state/**": True,
    "**/tools/search-index/logs/**": True,
    "**/tools/search-index/index.tmp.*": True,
}

PYTHON_ANALYSIS_EXCLUDE = [
    "**/.venv/**",
    "**/.venv*/**",
    "**/venv/**",
    "**/env/**",
    "**/__pycache__/**",
    "**/.mypy_cache/**",
    "**/.pytest_cache/**",
    "**/node_modules/**",
    "**/dist/**",
    "**/build/**",
    "**/out/**",
    "**/target/**",
    "**/logs/**",
    "**/artifacts/**",
    "**/backups/**",
    "**/temp/**",
    "**/data/**",
    "**/Maelstrom/src/ProjectMaelstrom/Scripts/Library/**",
    "**/.vs/**",
    "**/.idea/**",
    "**/.gradle/**",
    "**/.gradle-local/**",
    "**/.kotlin/**",
    "**/.m2/**",
    "**/tools/search-index/index/**",
    "**/tools/search-index/state/**",
    "**/tools/search-index/logs/**",
]

PERFORMANCE_SETTINGS = {
    "java.configuration.updateBuildConfiguration": "interactive",
    "search.useIgnoreFiles": True,
    "search.useGlobalIgnoreFiles": True,
    "search.followSymlinks": False,
    "search.searchOnType": False,
    "search.exclude": SEARCH_EXCLUDE,
    "files.watcherExclude": WATCHER_EXCLUDE,
    "git.autoRepositoryDetection": "openEditors",
    "git.detectSubmodules": False,
    "git.openRepositoryInParentFolders": "never",
    "git.repositoryScanMaxDepth": 2,
    "git.repositoryScanIgnoredFolders": [
        "node_modules",
        "build",
        "dist",
        "out",
        "target",
        ".venv",
        ".gradle",
        ".gradle-local",
        ".kotlin",
        ".idea",
    ],
    "python.analysis.indexing": False,
    "python.analysis.autoSearchPaths": False,
    "python.analysis.userFileIndexingLimit": 5000,
    "python.analysis.exclude": PYTHON_ANALYSIS_EXCLUDE,
}


def is_git_repo(path: Path) -> bool:
    return (path / ".git").exists()


def _windows_to_wsl(path_text: str) -> Path | None:
    match = re.match(r"^([A-Za-z]):\\(.*)$", path_text.strip())
    if not match:
        return None
    drive = match.group(1).lower()
    rest = match.group(2).replace("\\", "/")
    return Path(f"/mnt/{drive}/{rest}")


def parse_submodule_paths(gitmodules_file: Path) -> list[Path]:
    if not gitmodules_file.exists():
        return []
    matches = re.findall(
        r"^\s*path\s*=\s*(.+)\s*$",
        gitmodules_file.read_text(encoding="utf-8"),
        re.MULTILINE,
    )
    return [Path(item.strip()) for item in matches]


def discover_sibling_repos(repo_root: Path) -> list[Path]:
    parent = repo_root.parent
    siblings = []
    for child in sorted(parent.iterdir(), key=lambda p: p.name.lower()):
        if child == repo_root or not child.is_dir():
            continue
        if is_git_repo(child):
            siblings.append(child)
    return siblings


def resolve_repo_token(repo_root: Path, token: str) -> Path | None:
    raw = token.strip()
    if not raw:
        return None

    candidates: list[Path] = []
    direct = Path(raw)
    if direct.is_absolute():
        candidates.append(direct)
    else:
        candidates.append(repo_root / raw)
        candidates.append(repo_root.parent / raw)
        wsl_from_windows = _windows_to_wsl(raw)
        if wsl_from_windows is not None:
            candidates.append(wsl_from_windows)

    for candidate in candidates:
        try:
            resolved = candidate.resolve()
        except OSError:
            continue
        if resolved.exists() and resolved.is_dir() and is_git_repo(resolved):
            return resolved
    return None


def read_repo_file(repo_root: Path, file_path: Path) -> tuple[list[Path], list[str]]:
    if not file_path.exists():
        return [], [f"repo list file not found: {file_path}"]

    repos: list[Path] = []
    warnings: list[str] = []
    for line_no, raw in enumerate(
        file_path.read_text(encoding="utf-8", errors="ignore").splitlines(), start=1
    ):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        resolved = resolve_repo_token(repo_root, line)
        if resolved is None:
            warnings.append(
                f"repo entry ignored ({file_path}:{line_no}): not a git repo -> {line}"
            )
            continue
        repos.append(resolved)
    return repos, warnings


def dedupe_repos(repos: list[Path]) -> list[Path]:
    deduped: list[Path] = []
    seen: set[str] = set()
    for repo in repos:
        resolved = str(repo.resolve())
        if resolved in seen:
            continue
        seen.add(resolved)
        deduped.append(repo.resolve())
    return deduped


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Apply low-load workspace profile. Safe default is primary repo only; "
            "additional repos require explicit opt-in."
        )
    )
    parser.add_argument(
        "--discover-siblings",
        action="store_true",
        help="Opt-in: include sibling git repos under the parent directory.",
    )
    parser.add_argument(
        "--include-submodules",
        action="store_true",
        help="Opt-in: include initialized submodule repos from .gitmodules.",
    )
    parser.add_argument(
        "--repo",
        action="append",
        default=[],
        metavar="PATH_OR_NAME",
        help=(
            "Explicit repo include. Supports absolute paths, repo names under parent, "
            "or paths relative to repo root. Repeatable."
        ),
    )
    parser.add_argument(
        "--repos-file",
        type=Path,
        help="Read explicit repo list from a file (one path/name per line, # comments allowed).",
    )
    parser.add_argument(
        "--propagate-ignore-blocks",
        action="store_true",
        help=(
            "Opt-in: write managed .rgignore/.ignore blocks to all selected repos. "
            "Default only updates the primary repo."
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print planned operations without writing files.",
    )
    return parser.parse_args()


def upsert_managed_block(file_path: Path, lines: list[str]) -> None:
    block = "\n".join([MANAGED_BEGIN, *lines, MANAGED_END]) + "\n"
    current = file_path.read_text(encoding="utf-8") if file_path.exists() else ""
    pattern = re.compile(
        re.escape(MANAGED_BEGIN) + r".*?" + re.escape(MANAGED_END) + r"\n?", re.DOTALL
    )

    if pattern.search(current):
        updated = pattern.sub(block, current)
    else:
        prefix = current
        if prefix and not prefix.endswith("\n"):
            prefix += "\n"
        if prefix:
            prefix += "\n"
        updated = prefix + block

    file_path.write_text(updated, encoding="utf-8")


def load_json(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def workspace_relative(from_path: Path, to_path: Path) -> str:
    return os.path.relpath(to_path, from_path).replace("/", "\\")


def update_workspace_file(repo_root: Path, sibling_repos: list[Path]) -> Path:
    workspace_path = repo_root / "AaroneousAutomationSuite.code-workspace"
    workspace = load_json(workspace_path)

    folders = [{"name": repo_root.name, "path": "."}]
    folders.extend(
        {
            "name": sibling.name,
            "path": workspace_relative(repo_root, sibling),
        }
        for sibling in sibling_repos
    )
    workspace["folders"] = folders

    settings = workspace.get("settings", {})
    settings.update(PERFORMANCE_SETTINGS)
    workspace["settings"] = settings

    workspace.setdefault("extensions", {"recommendations": []})
    write_json(workspace_path, workspace)
    return workspace_path


def update_vscode_settings(repo_root: Path) -> Path:
    settings_path = repo_root / ".vscode" / "settings.json"
    settings = load_json(settings_path)
    settings.update(PERFORMANCE_SETTINGS)
    write_json(settings_path, settings)
    return settings_path


def write_repo_registry(repo_root: Path, repos: list[Path]) -> Path:
    registry = repo_root / "config" / "workspace" / "repos.txt"
    lines = [
        "# Managed by scripts/workspace/apply_hybrid_repo_profile.py",
        "# One absolute repo path per line.",
        "",
    ]
    lines.extend(to_windows_path(repo) for repo in repos)
    registry.parent.mkdir(parents=True, exist_ok=True)
    registry.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return registry


def to_windows_path(path: Path) -> str:
    raw = str(path.resolve())
    m = re.match(r"^/mnt/([a-z])/(.*)$", raw, re.IGNORECASE)
    if m:
        drive = m.group(1).upper()
        rest = m.group(2).replace("/", "\\")
        return f"{drive}:\\{rest}"

    m2 = re.match(r"^([A-Za-z]):[\\/](.*)$", raw)
    if m2:
        drive = m2.group(1).upper()
        rest = m2.group(2).replace("/", "\\")
        return f"{drive}:\\{rest}"

    return raw


def to_wsl_path(path: Path) -> str:
    raw = str(path.resolve())
    m = re.match(r"^([A-Za-z]):\\(.*)$", raw)
    if not m:
        return raw.replace("\\", "/")
    drive = m.group(1).lower()
    rest = m.group(2).replace("\\", "/")
    return f"/mnt/{drive}/{rest}"


def write_legacy_wsl_registry(repo_root: Path, repos: list[Path]) -> Path | None:
    registry = repo_root / "tools" / "search-index" / "repos.txt"
    if not registry.parent.exists():
        return None

    lines = [
        "# Managed by scripts/workspace/apply_hybrid_repo_profile.py",
        "# One absolute repo path per line (WSL format).",
        "",
    ]
    lines.extend(to_wsl_path(repo) for repo in repos)
    registry.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return registry


def main() -> None:
    args = parse_args()
    repo_root = Path(__file__).resolve().parents[2]

    submodule_paths = [
        repo_root / rel for rel in parse_submodule_paths(repo_root / ".gitmodules")
    ]
    submodule_repos = [path for path in submodule_paths if is_git_repo(path)]
    warnings: list[str] = []

    selected: list[Path] = [repo_root]

    if args.discover_siblings:
        selected.extend(discover_sibling_repos(repo_root))

    if args.include_submodules:
        selected.extend(submodule_repos)

    if args.repos_file:
        file_repos, file_warnings = read_repo_file(repo_root, args.repos_file)
        selected.extend(file_repos)
        warnings.extend(file_warnings)

    for token in args.repo:
        resolved = resolve_repo_token(repo_root, token)
        if resolved is None:
            warnings.append(f"repo selector ignored: not a git repo -> {token}")
            continue
        selected.append(resolved)

    deduped = dedupe_repos(selected)
    additional_repos = [repo for repo in deduped if repo.resolve() != repo_root.resolve()]

    ignore_targets = [repo_root]
    if args.propagate_ignore_blocks:
        ignore_targets = deduped

    workspace_file = repo_root / "AaroneousAutomationSuite.code-workspace"
    vscode_settings = repo_root / ".vscode" / "settings.json"
    repo_registry = repo_root / "config" / "workspace" / "repos.txt"
    legacy_registry_candidate = repo_root / "tools" / "search-index" / "repos.txt"

    if args.dry_run:
        print("Dry run: workspace performance profile")
        print(
            "- Selection mode: primary-only"
            + (" +siblings" if args.discover_siblings else "")
            + (" +submodules" if args.include_submodules else "")
            + (" +repos-file" if args.repos_file else "")
            + (" +explicit-repo-selectors" if args.repo else "")
        )
        print(f"- Workspace path: {workspace_file}")
        print(f"- VS Code settings path: {vscode_settings}")
        print(f"- Registry path: {repo_registry}")
        if legacy_registry_candidate.parent.exists():
            print(f"- WSL registry path: {legacy_registry_candidate}")
        print(
            f"- Ignore propagation: {'all selected repos' if args.propagate_ignore_blocks else 'primary repo only'}"
        )
        print(f"- Selected repos ({len(deduped)}):")
        for repo in deduped:
            print(f"  - {repo}")
        if warnings:
            print(f"- Warnings ({len(warnings)}):")
            for warning in warnings:
                print(f"  - {warning}")
        print(f"- Submodules detected: {len(submodule_repos)}")
        return

    workspace_file = update_workspace_file(repo_root, additional_repos)
    vscode_settings = update_vscode_settings(repo_root)
    repo_registry = write_repo_registry(repo_root, deduped)
    legacy_registry = write_legacy_wsl_registry(repo_root, deduped)

    for repo in ignore_targets:
        upsert_managed_block(repo / ".rgignore", IGNORE_PATTERNS)
        upsert_managed_block(repo / ".ignore", IGNORE_PATTERNS)

    print("Applied workspace performance profile")
    print(
        "- Selection mode: primary-only"
        + (" +siblings" if args.discover_siblings else "")
        + (" +submodules" if args.include_submodules else "")
        + (" +repos-file" if args.repos_file else "")
        + (" +explicit-repo-selectors" if args.repo else "")
    )
    print(
        f"- Ignore propagation: {'all selected repos' if args.propagate_ignore_blocks else 'primary repo only'}"
    )
    print(f"- Workspace: {workspace_file}")
    print(f"- VS Code settings: {vscode_settings}")
    print(f"- Repo registry: {repo_registry}")
    if legacy_registry:
        print(f"- WSL registry: {legacy_registry}")
    print(f"- Repos in registry: {len(deduped)}")
    print(f"- Repos with ignore updates: {len(ignore_targets)}")
    print(f"- Submodules detected: {len(submodule_repos)}")
    if warnings:
        print(f"- Warnings: {len(warnings)}")
        for warning in warnings:
            print(f"  - {warning}")


if __name__ == "__main__":
    main()
