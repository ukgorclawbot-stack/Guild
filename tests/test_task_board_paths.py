from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from core.task_board_paths import resolve_task_artifact_dir, resolve_task_board_path


def _write_board(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "| ID | Priority | Title | Depends On | Status | Assignee | Created | Updated |\n"
        "|---|---|---|---|---|---|---|---|\n"
        "| AAS-001 | high | Example | - | Queued | - | 2026-03-30 | 2026-03-30 |\n",
        encoding="utf-8",
    )


class TaskBoardPathTests(unittest.TestCase):
    def test_resolve_task_board_prefers_canonical_guild_board(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo_root = Path(tmp)
            canonical = repo_root / "guild" / "ACTIVE_TASKS.md"
            legacy = repo_root / "artifacts" / "handoff" / "ACTIVE_TASKS.md"
            _write_board(canonical)
            _write_board(legacy)

            resolved = resolve_task_board_path(
                config=SimpleNamespace(artifact_dir="artifacts/handoff"),
                explicit_path="artifacts/handoff/ACTIVE_TASKS.md",
                repo_root=repo_root,
            )

            self.assertEqual(resolved, canonical)

    def test_resolve_task_board_falls_back_to_legacy_when_needed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo_root = Path(tmp)
            legacy = repo_root / "artifacts" / "handoff" / "ACTIVE_TASKS.md"
            _write_board(legacy)

            resolved = resolve_task_board_path(
                config=SimpleNamespace(artifact_dir="artifacts/handoff"),
                explicit_path="artifacts/handoff/ACTIVE_TASKS.md",
                repo_root=repo_root,
            )

            self.assertEqual(resolved, legacy)

    def test_resolve_task_artifact_dir_rewrites_legacy_handoff_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo_root = Path(tmp)

            resolved = resolve_task_artifact_dir(
                config=SimpleNamespace(artifact_dir="artifacts/handoff"),
                repo_root=repo_root,
            )

            self.assertEqual(resolved, repo_root / "artifacts" / "guild")

    def test_config_driven_lookup_still_prefers_canonical_board(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo_root = Path(tmp)
            canonical = repo_root / "guild" / "ACTIVE_TASKS.md"
            legacy = repo_root / "artifacts" / "handoff" / "ACTIVE_TASKS.md"
            _write_board(canonical)
            _write_board(legacy)

            resolved = resolve_task_board_path(
                config=SimpleNamespace(artifact_dir="artifacts/handoff"),
                repo_root=repo_root,
            )

            self.assertEqual(resolved, canonical)


if __name__ == "__main__":
    unittest.main()
