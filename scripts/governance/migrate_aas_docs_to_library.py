from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path
from typing import Iterable


AAS_KEEP_ROOT = {
    "README.md",
    "CONTRIBUTING.md",
    "LICENSE",
    "SUMMARY.md",
    "SYSTEM_MAP.md",
    "CLEANING_PLAN.md",
    "COMPLETION_REPORT.md",
    "MOVED_DOCS_INDEX.md",
}

AAS_KEEP_DOCS_ROOT = {
    "AGENTS.md",
    "README.md",
    "INDEX.md",
    "START_HERE.md",
    "ROADMAP.md",
    "ARCHITECTURE_CHARTER.md",
    "SECURITY_GUIDELINES.md",
    "DEPLOYMENT_CHECKLIST.md",
    "SYSTEM_STATUS.md",
}


def _iter_root_docs(aas_root: Path) -> Iterable[Path]:
    for path in aas_root.glob("*.md"):
        if path.name in AAS_KEEP_ROOT:
            continue
        if path.name.startswith("AGENTS"):
            continue
        yield path


def _iter_docs_root_docs(aas_root: Path) -> Iterable[Path]:
    docs_root = aas_root / "docs"
    if not docs_root.exists():
        return
    for path in docs_root.glob("*.md"):
        if path.name in AAS_KEEP_DOCS_ROOT:
            continue
        yield path


def _destination_for(file_path: Path, aas_root: Path, library_root: Path) -> Path:
    rel = file_path.relative_to(aas_root)
    return library_root / "docs" / "imports" / "aas-floating" / rel


def _stub_content(target: Path) -> str:
    return (
        "# Document moved\n\n"
        "This document has been migrated to Library federation docs.\n\n"
        f"- New location: `{target.as_posix()}`\n"
    )


def _is_stub(file_path: Path) -> bool:
    try:
        first_line = file_path.read_text(encoding="utf-8").splitlines()[0]
    except (UnicodeDecodeError, IndexError):
        return False
    return first_line.strip() == "# Document moved"


def _extract_stub_target(file_path: Path) -> str:
    try:
        content = file_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return ""

    marker = "- New location: `"
    start = content.find(marker)
    if start < 0:
        return ""
    start += len(marker)
    end = content.find("`", start)
    if end < 0:
        return ""
    return content[start:end]


def migrate(aas_root: Path, library_root: Path, apply: bool) -> tuple[int, int]:
    candidates = list(_iter_root_docs(aas_root)) + list(_iter_docs_root_docs(aas_root))

    moved = 0
    skipped = 0

    for src in sorted(candidates):
        dst = _destination_for(src, aas_root, library_root)
        if dst.exists():
            skipped += 1
            print(f"SKIP (exists): {src} -> {dst}")
            continue

        print(f"MOVE: {src} -> {dst}")
        if not apply:
            continue

        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
        src.write_text(_stub_content(dst), encoding="utf-8")
        moved += 1

    return moved, skipped


def consolidate_stubs(aas_root: Path, apply: bool) -> tuple[int, Path, Path]:
    candidates = list(_iter_root_docs(aas_root)) + list(_iter_docs_root_docs(aas_root))

    stubs: list[Path] = []
    mapping: dict[str, str] = {}

    for src in sorted(candidates):
        if not _is_stub(src):
            continue
        rel = src.relative_to(aas_root).as_posix()
        mapping[rel] = _extract_stub_target(src)
        stubs.append(src)

    index_path = aas_root / "MOVED_DOCS_INDEX.md"
    map_path = aas_root / "docs" / "migrations" / "moved_docs_map.json"

    print(f"STUBS FOUND: {len(stubs)}")
    print(f"INDEX FILE: {index_path}")
    print(f"MAP FILE: {map_path}")

    if not apply:
        return len(stubs), index_path, map_path

    index_lines = [
        "# Moved Documents Index",
        "",
        "This file tracks documents moved from AAS to Library.",
        "",
        f"- Total moved stub files consolidated: **{len(stubs)}**",
        "- Full mapping: `docs/migrations/moved_docs_map.json`",
        "",
        "## Library import location",
        "",
        "`Library/docs/imports/aas-floating/`",
        "",
    ]

    map_path.parent.mkdir(parents=True, exist_ok=True)
    map_path.write_text(json.dumps(mapping, indent=2) + "\n", encoding="utf-8")
    index_path.write_text("\n".join(index_lines), encoding="utf-8")

    removed = 0
    for stub in stubs:
        try:
            stub.unlink()
            removed += 1
        except FileNotFoundError:
            continue

    return removed, index_path, map_path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Move floating AAS docs into Library while leaving stubs."
    )
    parser.add_argument(
        "--workspace-root",
        default=".",
        help="Workspace root containing AaroneousAutomationSuite and Library.",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Perform the migration. Without this flag, runs as dry-run.",
    )
    parser.add_argument(
        "--consolidate-stubs",
        action="store_true",
        help="Consolidate per-file stub docs into a single index + JSON map.",
    )
    args = parser.parse_args()

    workspace_root = Path(args.workspace_root).resolve()
    aas_root = workspace_root / "AaroneousAutomationSuite"
    library_root = workspace_root / "AaroneousAutomationSuite" / "Library"

    if not aas_root.exists():
        raise SystemExit(f"AAS root not found: {aas_root}")
    if not library_root.exists():
        raise SystemExit(f"Library root not found: {library_root}")

    if args.consolidate_stubs:
        removed, index_path, map_path = consolidate_stubs(aas_root, apply=args.apply)
        mode = "APPLY" if args.apply else "DRY-RUN"
        print(
            f"\n[{mode}] stubs_consolidated={removed}, index={index_path}, map={map_path}"
        )
    else:
        moved, skipped = migrate(aas_root, library_root, apply=args.apply)
        mode = "APPLY" if args.apply else "DRY-RUN"
        print(f"\n[{mode}] moved={moved}, skipped={skipped}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
