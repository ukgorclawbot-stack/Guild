from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Sequence


class LocalRepoRetriever:
    def __init__(
        self,
        root: Path | str,
        *,
        include_suffixes: Sequence[str] | None = None,
        exclude_dirs: Sequence[str] | None = None,
        max_files: int = 1500,
        max_file_size_bytes: int = 256_000,
        excerpt_chars: int = 280,
    ) -> None:
        self.root = Path(root)
        self.include_suffixes = {
            suffix.lower()
            for suffix in (
                include_suffixes
                or (
                    ".py",
                    ".md",
                    ".json",
                    ".toml",
                    ".yml",
                    ".yaml",
                    ".txt",
                )
            )
        }
        self.exclude_dirs = {
            item.strip().lower()
            for item in (
                exclude_dirs
                or (
                    ".git",
                    ".venv",
                    ".venv_blackboard",
                    "node_modules",
                    "artifacts",
                    "__pycache__",
                )
            )
            if item and item.strip()
        }
        self.max_files = max(1, int(max_files))
        self.max_file_size_bytes = max(1024, int(max_file_size_bytes))
        self.excerpt_chars = max(80, int(excerpt_chars))

    def __call__(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        tokens = self._tokenize(query)
        if not tokens or not self.root.exists():
            return []

        candidates: List[Dict[str, Any]] = []
        seen = 0
        for file_path in self.root.rglob("*"):
            if seen >= self.max_files:
                break
            if not file_path.is_file():
                continue
            if any(part.lower() in self.exclude_dirs for part in file_path.parts):
                continue
            if file_path.suffix.lower() not in self.include_suffixes:
                continue
            try:
                if file_path.stat().st_size > self.max_file_size_bytes:
                    continue
            except OSError:
                continue

            seen += 1
            scored = self._score_file(file_path, tokens)
            if scored is not None:
                candidates.append(scored)

        candidates.sort(key=lambda item: (item["score"], item["path"]), reverse=True)
        return candidates[: max(1, int(limit))]

    def _score_file(self, file_path: Path, tokens: set[str]) -> Dict[str, Any] | None:
        try:
            text = file_path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return None
        text_lower = text.lower()

        filename = file_path.name.lower()
        score = 0
        for token in tokens:
            if token in filename:
                score += 3
            score += text_lower.count(token)

        if score <= 0:
            return None

        excerpt = self._extract_excerpt(text, tokens)
        relative = file_path
        try:
            relative = file_path.relative_to(self.root)
        except ValueError:
            pass
        return {
            "path": str(relative).replace("\\", "/"),
            "score": score,
            "excerpt": excerpt,
        }

    def _extract_excerpt(self, text: str, tokens: set[str]) -> str:
        lowered = text.lower()
        first_index = -1
        for token in tokens:
            idx = lowered.find(token)
            if idx >= 0 and (first_index < 0 or idx < first_index):
                first_index = idx
        if first_index < 0:
            excerpt = text[: self.excerpt_chars]
        else:
            start = max(0, first_index - (self.excerpt_chars // 3))
            excerpt = text[start : start + self.excerpt_chars]
        return " ".join(excerpt.split())

    @staticmethod
    def _tokenize(value: str) -> set[str]:
        return {
            part.strip().lower()
            for part in str(value).replace("_", " ").split()
            if part.strip()
        }
