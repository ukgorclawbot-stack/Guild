from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path


_ROOT_MARKERS = (
    "aas-module.json",
    "pyproject.toml",
    "requirements.txt",
    "AaroneousAutomationSuite.sln",
    ".git",
)


@lru_cache(maxsize=1)
def repo_root() -> Path:
    """Return the repository root directory.

    This is used to avoid fragile `Path(__file__).parents[...]` assumptions.
    """

    override = os.getenv("AAS_REPO_ROOT")
    if override:
        return Path(override).expanduser().resolve()

    start = Path(__file__).resolve()
    for candidate in (start.parent, *start.parents):
        for marker in _ROOT_MARKERS:
            if (candidate / marker).exists():
                return candidate

    # Fallback: `core/paths.py` lives at `<root>/core/paths.py`.
    return start.parents[1]


def artifacts_dir() -> Path:
    return repo_root() / "artifacts"


def contracts_dir() -> Path:
    return repo_root() / "contracts"


def contracts_schema_dir() -> Path:
    return contracts_dir() / "schema"


def docs_dir() -> Path:
    return repo_root() / "docs"


def public_dir() -> Path:
    return repo_root() / "public"


def logs_dir() -> Path:
    return repo_root() / "logs"
