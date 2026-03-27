#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import sqlite3
from pathlib import Path

EXCLUDED_DIR_NAMES = {
    ".git",
    ".hg",
    ".svn",
    ".venv",
    ".venv_wsl",
    ".venv_win",
    "venv",
    "env",
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".hypothesis",
    ".cache",
    "node_modules",
    "dist",
    "build",
    "out",
    "target",
    "bin",
    "obj",
    "publish",
    "logs",
    "artifacts",
    "backups",
    "temp",
    "data",
    "screenshots",
    "worktrees",
    "aider_repo",
    "merlin_chat_history",
}

EXCLUDED_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".ico",
    ".bmp",
    ".webp",
    ".zip",
    ".tar",
    ".gz",
    ".7z",
    ".rar",
    ".pdf",
    ".epub",
    ".dll",
    ".exe",
    ".pdb",
    ".so",
    ".dylib",
    ".bin",
    ".iso",
    ".mp3",
    ".mp4",
    ".mov",
    ".avi",
    ".wav",
}

ALLOWED_EXTENSIONS = {
    ".py",
    ".pyi",
    ".ps1",
    ".sh",
    ".bash",
    ".zsh",
    ".cs",
    ".csproj",
    ".sln",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".java",
    ".kt",
    ".kts",
    ".go",
    ".rs",
    ".c",
    ".h",
    ".cpp",
    ".hpp",
    ".json",
    ".jsonc",
    ".code-workspace",
    ".yaml",
    ".yml",
    ".toml",
    ".ini",
    ".cfg",
    ".conf",
    ".md",
    ".txt",
    ".sql",
    ".proto",
    ".xml",
    ".xaml",
    ".gradle",
    ".props",
    ".targets",
    ".bat",
    ".cmd",
    ".vbs",
}

ALLOWED_BASENAMES = {
    "Dockerfile",
    "Makefile",
    "CMakeLists.txt",
    "Jenkinsfile",
    "requirements.txt",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build a scoped sqlite FTS index for workspace search"
    )
    parser.add_argument("--repos-file", required=True)
    parser.add_argument("--index-file", required=True)
    parser.add_argument("--max-file-size", type=int, default=500_000)
    parser.add_argument(
        "--append",
        action="store_true",
        help="Incrementally refresh only selected repos in an existing index",
    )
    parser.add_argument(
        "--repo",
        action="append",
        default=[],
        help="Registered repo path to refresh (can be repeated, only with --append)",
    )
    return parser.parse_args()


def load_repos(path: Path) -> list[Path]:
    repos: list[Path] = []
    base_dir = path.parent
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        p = Path(line)
        if not p.is_absolute():
            p = base_dir / p
        p = p.resolve()
        if p.exists() and p.is_dir():
            repos.append(p)
    return repos


def should_skip_path(path: Path) -> bool:
    suffix = path.suffix.lower()
    if suffix in EXCLUDED_EXTENSIONS:
        return True

    if suffix:
        if suffix not in ALLOWED_EXTENSIONS:
            return True
    elif path.name not in ALLOWED_BASENAMES:
        return True

    as_posix = path.as_posix()
    if "Maelstrom/src/ProjectMaelstrom/Scripts/Library/" in as_posix:
        return True
    return False


def is_probably_binary(path: Path) -> bool:
    try:
        with path.open("rb") as fh:
            sample = fh.read(4096)
        return b"\x00" in sample
    except OSError:
        return True


def iter_text_files(repo: Path, max_file_size: int):
    for root, dirs, files in os.walk(repo):
        root_path = Path(root)
        dirs[:] = [d for d in dirs if d not in EXCLUDED_DIR_NAMES]

        if "Maelstrom/src/ProjectMaelstrom/Scripts/Library" in root_path.as_posix():
            dirs[:] = []
            continue

        for filename in files:
            candidate = root_path / filename
            if should_skip_path(candidate):
                continue
            try:
                stat = candidate.stat()
            except OSError:
                continue
            if stat.st_size == 0 or stat.st_size > max_file_size:
                continue
            if is_probably_binary(candidate):
                continue
            yield candidate


def ensure_schema(conn: sqlite3.Connection, recreate: bool) -> None:
    conn.execute("PRAGMA journal_mode=DELETE;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    if recreate:
        conn.execute("DROP TABLE IF EXISTS docs;")
        conn.execute("CREATE VIRTUAL TABLE docs USING fts5(path, content);")
    else:
        conn.execute("CREATE VIRTUAL TABLE IF NOT EXISTS docs USING fts5(path, content);")


def remove_db_files(db_path: Path) -> None:
    if db_path.exists():
        db_path.unlink()
    wal_path = db_path.with_name(f"{db_path.name}-wal")
    shm_path = db_path.with_name(f"{db_path.name}-shm")
    for sidecar in (wal_path, shm_path):
        if sidecar.exists():
            sidecar.unlink()


def escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def index_path(path: Path) -> str:
    return path.as_posix()


def clear_repo_docs(conn: sqlite3.Connection, repo: Path) -> int:
    repo_prefix = index_path(repo)
    repo_like_prefix = f"{escape_like(repo_prefix)}/%"
    before = conn.total_changes
    conn.execute(
        "DELETE FROM docs WHERE path = ? OR path LIKE ? ESCAPE '\\'",
        (repo_prefix, repo_like_prefix),
    )
    conn.commit()
    return conn.total_changes - before


def build_index(repos: list[Path], db_path: Path, max_file_size: int) -> tuple[int, int]:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    # Recreate the database file each run so stale pages don't keep file size inflated.
    remove_db_files(db_path)
    conn = sqlite3.connect(str(db_path))
    try:
        ensure_schema(conn, recreate=True)
        inserted = 0
        skipped = 0
        batch: list[tuple[str, str]] = []

        for repo in repos:
            print(f"[index] {repo}")
            for file_path in iter_text_files(repo, max_file_size):
                try:
                    text = file_path.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    skipped += 1
                    continue
                if not text.strip():
                    continue
                batch.append((index_path(file_path), text))
                if len(batch) >= 200:
                    conn.executemany(
                        "INSERT INTO docs(path, content) VALUES(?, ?)", batch
                    )
                    conn.commit()
                    inserted += len(batch)
                    batch.clear()

        if batch:
            conn.executemany("INSERT INTO docs(path, content) VALUES(?, ?)", batch)
            conn.commit()
            inserted += len(batch)

        conn.execute("INSERT INTO docs(docs) VALUES('optimize');")
        conn.commit()

        return inserted, skipped
    finally:
        conn.close()


def append_index(
    repos: list[Path], db_path: Path, max_file_size: int
) -> tuple[int, int, int]:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    try:
        ensure_schema(conn, recreate=False)
        inserted = 0
        skipped = 0
        deleted = 0
        batch: list[tuple[str, str]] = []

        for repo in repos:
            print(f"[refresh] {repo}")
            deleted += clear_repo_docs(conn, repo)

            for file_path in iter_text_files(repo, max_file_size):
                try:
                    text = file_path.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    skipped += 1
                    continue
                if not text.strip():
                    continue
                batch.append((index_path(file_path), text))
                if len(batch) >= 200:
                    conn.executemany(
                        "INSERT INTO docs(path, content) VALUES(?, ?)", batch
                    )
                    conn.commit()
                    inserted += len(batch)
                    batch.clear()

        if batch:
            conn.executemany("INSERT INTO docs(path, content) VALUES(?, ?)", batch)
            conn.commit()
            inserted += len(batch)

        conn.execute("INSERT INTO docs(docs) VALUES('optimize');")
        conn.commit()

        return inserted, skipped, deleted
    finally:
        conn.close()


def resolve_requested_repos(
    all_repos: list[Path], requested_repos: list[str]
) -> tuple[list[Path], list[str]]:
    if not requested_repos:
        return all_repos, []

    known = {repo.resolve().as_posix(): repo for repo in all_repos}
    chosen: list[Path] = []
    unknown: list[str] = []

    for raw in requested_repos:
        repo_path = Path(raw)
        if not repo_path.is_absolute():
            repo_path = Path.cwd() / repo_path
        try:
            repo_real = repo_path.resolve(strict=True).as_posix()
        except OSError:
            unknown.append(raw)
            continue

        mapped = known.get(repo_real)
        if mapped is None:
            unknown.append(raw)
            continue
        if mapped not in chosen:
            chosen.append(mapped)

    return chosen, unknown


def main() -> int:
    args = parse_args()
    repos_file = Path(args.repos_file)
    db_file = Path(args.index_file)

    if args.repo and not args.append:
        print("[error] --repo requires --append")
        return 1

    if not repos_file.exists():
        print(f"[error] repos file not found: {repos_file}")
        return 1

    repos = load_repos(repos_file)
    if not repos:
        print("[error] no repos found in registry")
        return 1

    target_repos, unknown = resolve_requested_repos(repos, args.repo)
    if unknown:
        print("[error] requested repos are not registered or missing:")
        for raw in unknown:
            print(f" - {raw}")
        return 1
    if not target_repos:
        print("[error] no target repos selected")
        return 1

    if args.append:
        inserted, skipped, deleted = append_index(
            target_repos, db_file, args.max_file_size
        )
        print("Mode: append")
        print(f"Updated repos: {len(target_repos)}")
        print(f"Deleted rows: {deleted}")
    else:
        inserted, skipped = build_index(target_repos, db_file, args.max_file_size)
        print("Mode: rebuild")
        print(f"Indexed repos: {len(target_repos)}")
    print(f"Indexed files: {inserted}")
    print(f"Skipped files: {skipped}")
    print(f"Index path: {db_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
