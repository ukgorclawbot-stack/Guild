"""Shared helpers for task board and task artifact path resolution."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

CANONICAL_TASK_BOARD = Path("guild") / "ACTIVE_TASKS.md"
CANONICAL_TASK_ARTIFACT_DIR = Path("artifacts") / "guild"
LEGACY_TASK_BOARD_PATHS = (
    Path("artifacts") / "handoff" / "ACTIVE_TASKS.md",
    Path("artifacts") / "hando" / "ACTIVE_TASKS.md",
    Path("artifacts") / "guild" / "ACTIVE_TASKS.md",
    Path("handoff") / "ACTIVE_TASKS.md",
)
LEGACY_TASK_ARTIFACT_DIRS = {
    Path("artifacts") / "handoff",
    Path("artifacts") / "hando",
}


def _repo_root(repo_root: Path | str | None = None) -> Path:
    return Path(repo_root) if repo_root is not None else Path.cwd()


def _resolve_repo_path(path_value: Path | str, repo_root: Path) -> Path:
    path = Path(path_value)
    return path if path.is_absolute() else repo_root / path


def _normalize_key(path_value: Path | str | None) -> str:
    if path_value is None:
        return ""
    return Path(path_value).as_posix().rstrip("/")


def _dedupe(paths: Iterable[Path]) -> list[Path]:
    unique: list[Path] = []
    seen: set[str] = set()
    for path in paths:
        key = _normalize_key(path)
        if key in seen:
            continue
        seen.add(key)
        unique.append(path)
    return unique


def is_legacy_task_board_path(path_value: Path | str | None) -> bool:
    normalized = _normalize_key(path_value)
    return normalized in {_normalize_key(path) for path in LEGACY_TASK_BOARD_PATHS}


def is_legacy_task_artifact_dir(path_value: Path | str | None) -> bool:
    normalized = _normalize_key(path_value)
    return normalized in {_normalize_key(path) for path in LEGACY_TASK_ARTIFACT_DIRS}


def resolve_task_board_path(
    *,
    config: Any | None = None,
    explicit_path: Path | str | None = None,
    repo_root: Path | str | None = None,
) -> Path:
    root = _repo_root(repo_root)
    candidates: list[Path] = []
    artifact_dir = getattr(config, "artifact_dir", None)

    if explicit_path and not is_legacy_task_board_path(explicit_path):
        candidates.append(_resolve_repo_path(explicit_path, root))

    candidates.append(root / CANONICAL_TASK_BOARD)

    if explicit_path:
        candidates.append(_resolve_repo_path(explicit_path, root))

    if artifact_dir:
        candidates.append(_resolve_repo_path(Path(artifact_dir) / "ACTIVE_TASKS.md", root))

    candidates.extend(root / path for path in LEGACY_TASK_BOARD_PATHS)

    ordered = _dedupe(candidates)
    for candidate in ordered:
        if candidate.exists():
            return candidate
    return ordered[0]


def resolve_task_artifact_dir(
    *,
    config: Any | None = None,
    explicit_dir: Path | str | None = None,
    repo_root: Path | str | None = None,
) -> Path:
    root = _repo_root(repo_root)
    raw_dir = explicit_dir if explicit_dir is not None else getattr(config, "artifact_dir", None)
    if raw_dir and not is_legacy_task_artifact_dir(raw_dir):
        return _resolve_repo_path(raw_dir, root)
    return root / CANONICAL_TASK_ARTIFACT_DIR


def resolve_task_artifact_path(
    task_id: str,
    *,
    config: Any | None = None,
    explicit_dir: Path | str | None = None,
    repo_root: Path | str | None = None,
) -> Path:
    return resolve_task_artifact_dir(
        config=config,
        explicit_dir=explicit_dir,
        repo_root=repo_root,
    ) / task_id
