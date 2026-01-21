#!/usr/bin/env python3
"""Consolidate task lists across the Dev library into the AAS master board."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable


ID_RE = re.compile(r"\b([A-Z][A-Z0-9]+-\d{1,5})\b")
HEADING_ID_RE = re.compile(r"^\s{0,3}#{1,6}\s*([A-Z][A-Z0-9]+-\d{1,5})\s*[:\-]\s*(.+)$")
INLINE_ID_RE = re.compile(r"([A-Z][A-Z0-9]+-\d{1,5})\s*[:\-]\s*(.+)")
CHECKBOX_RE = re.compile(r"^(\s*)[-*]\s+\[(?P<checked>[ xX])\]\s+(?P<title>.+)")
NUMBERED_RE = re.compile(r"^(\s*)\d+\.\s+(?P<title>.+)")

PRIORITY_VALUES = {"urgent", "high", "medium", "low"}
STATUS_NORMALIZED = {
    "done": "Done",
    "complete": "Done",
    "completed": "Done",
    "closed": "Done",
    "resolved": "Done",
    "in progress": "In Progress",
    "in-progress": "In Progress",
    "active": "In Progress",
    "blocked": "Blocked",
    "queue": "Queued",
    "queued": "Queued",
    "todo": "Queued",
    "backlog": "Queued",
    "pending": "Queued",
    "open": "Queued",
}

STATUS_RANK = {
    "Done": 4,
    "In Progress": 3,
    "Blocked": 2,
    "Queued": 1,
    "Unknown": 0,
}

PRIORITY_RANK = {
    "Urgent": 4,
    "High": 3,
    "Medium": 2,
    "Low": 1,
    "Unknown": 0,
}

TITLE_RANK = {
    "heading": 3,
    "table": 3,
    "inline": 2,
    "id_only": 1,
}
PLACEHOLDER_TITLES = {"-", "n/a", "na", "tbd"}


@dataclass
class TaskEntry:
    task_id: str
    title: str = ""
    title_rank: int = 0
    status: str = "Unknown"
    priority: str = "Unknown"
    depends_on: str = "-"
    assignee: str = "-"
    created: str = "-"
    updated: str = "-"
    sources: set[str] = field(default_factory=set)
    title_sources: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    meta_ranks: dict[str, int] = field(default_factory=dict)


@dataclass
class NoIdEntry:
    title: str
    status: str
    sources: set[str] = field(default_factory=set)


def normalize_space(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def normalize_status(value: str | None) -> str:
    if not value:
        return "Unknown"
    cleaned = normalize_space(value).lower()
    for key, norm in STATUS_NORMALIZED.items():
        if cleaned == key:
            return norm
    if "progress" in cleaned:
        return "In Progress"
    if "block" in cleaned:
        return "Blocked"
    if cleaned in {"done", "complete", "completed"}:
        return "Done"
    if cleaned in {"queue", "queued", "todo", "backlog", "pending", "open"}:
        return "Queued"
    return "Unknown"


def normalize_priority(value: str | None) -> str:
    if not value:
        return "Unknown"
    cleaned = normalize_space(value).lower()
    if cleaned in PRIORITY_VALUES:
        return cleaned.capitalize()
    return "Unknown"


def normalize_meta_value(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = normalize_space(value)
    if cleaned.lower() in {"-", "n/a", "na", "none"}:
        return None
    return cleaned


def source_rank(source: str) -> int:
    normalized = source.replace("\\", "/")
    if normalized.endswith("guild/ACTIVE_TASKS.md") and "/artifacts/" not in normalized:
        return 2
    if normalized.endswith("artifacts/guild/ACTIVE_TASKS.md"):
        return 1
    if normalized.endswith("artifacts/handoff/ACTIVE_TASKS.md"):
        return 1
    return 0


def best_status(current: str, candidate: str) -> str:
    return (
        candidate
        if STATUS_RANK.get(candidate, 0) > STATUS_RANK.get(current, 0)
        else current
    )


def best_priority(current: str, candidate: str) -> str:
    return (
        candidate
        if PRIORITY_RANK.get(candidate, 0) > PRIORITY_RANK.get(current, 0)
        else current
    )


def extract_table_header(cells: list[str]) -> dict[str, int] | None:
    lowered = [cell.lower() for cell in cells]
    if "id" in lowered and any("title" in cell for cell in lowered):
        header = {}
        for idx, cell in enumerate(lowered):
            if cell == "id":
                header["id"] = idx
            if "title" in cell or cell == "task":
                header["title"] = idx
            if "priority" in cell:
                header["priority"] = idx
            if "status" in cell:
                header["status"] = idx
            if "depend" in cell:
                header["depends_on"] = idx
            if "assignee" in cell or "owner" in cell:
                header["assignee"] = idx
            if "created" in cell:
                header["created"] = idx
            if "updated" in cell or "modified" in cell:
                header["updated"] = idx
        return header
    return None


def parse_table_row(
    cells: list[str], header: dict[str, int] | None
) -> tuple[
    str | None,
    str | None,
    str | None,
    str | None,
    str | None,
    str | None,
    str | None,
    str | None,
]:
    row_id = None
    title = None
    priority = None
    status = None
    depends_on = None
    assignee = None
    created = None
    updated = None
    if header and "id" in header:
        idx = header["id"]
        if idx < len(cells):
            match = ID_RE.search(cells[idx])
            if match:
                row_id = match.group(1)
    if not row_id:
        for cell in cells:
            match = ID_RE.search(cell)
            if match:
                row_id = match.group(1)
                break
    if not row_id:
        return None, None, None, None
    if header:
        if "title" in header and header["title"] < len(cells):
            title = cells[header["title"]].strip()
        if "priority" in header and header["priority"] < len(cells):
            priority = normalize_priority(cells[header["priority"]])
        if "status" in header and header["status"] < len(cells):
            status = normalize_status(cells[header["status"]])
        if "depends_on" in header and header["depends_on"] < len(cells):
            depends_on = cells[header["depends_on"]].strip()
        if "assignee" in header and header["assignee"] < len(cells):
            assignee = cells[header["assignee"]].strip()
        if "created" in header and header["created"] < len(cells):
            created = cells[header["created"]].strip()
        if "updated" in header and header["updated"] < len(cells):
            updated = cells[header["updated"]].strip()
    if not title:
        for cell in cells:
            if ID_RE.search(cell):
                continue
            if (
                normalize_priority(cell) != "Unknown"
                or normalize_status(cell) != "Unknown"
            ):
                continue
            cleaned = normalize_space(cell)
            if cleaned:
                title = cleaned
                break
    if not priority:
        for cell in cells:
            candidate = normalize_priority(cell)
            if candidate != "Unknown":
                priority = candidate
                break
    if not status:
        for cell in cells:
            candidate = normalize_status(cell)
            if candidate != "Unknown":
                status = candidate
                break
    return row_id, title, priority, status, depends_on, assignee, created, updated


def read_git_head(repo_root: Path, rel_path: Path) -> str | None:
    result = subprocess.run(
        ["git", "-C", str(repo_root), "show", f"HEAD:{rel_path.as_posix()}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode == 0:
        return result.stdout
    return None


def extract_tasks_from_text(
    text: str,
    source: str,
    tasks: dict[str, TaskEntry],
    no_id_tasks: dict[str, NoIdEntry],
) -> None:
    header = None
    skip_collisions = False
    for line in text.splitlines():
        if line.strip().lower().startswith("## id collisions"):
            skip_collisions = True
            continue
        if skip_collisions:
            if line.strip().lower().startswith("## sources scanned"):
                skip_collisions = False
            else:
                continue
        if "|" in line:
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if not cells or all(set(cell) <= {"-", ":"} for cell in cells):
                continue
            header_candidate = extract_table_header(cells)
            if header_candidate:
                header = header_candidate
                continue
            if ID_RE.search(line):
                (
                    row_id,
                    title,
                    priority,
                    status,
                    depends_on,
                    assignee,
                    created,
                    updated,
                ) = parse_table_row(cells, header)
                if row_id:
                    add_task(
                        tasks,
                        row_id,
                        title,
                        priority,
                        status,
                        source,
                        "table",
                        depends_on=depends_on,
                        assignee=assignee,
                        created=created,
                        updated=updated,
                    )
                continue

        heading_match = HEADING_ID_RE.match(line)
        if heading_match:
            task_id, title = heading_match.group(1), heading_match.group(2)
            add_task(tasks, task_id, title, None, None, source, "heading")
            continue

        checkbox_match = CHECKBOX_RE.match(line)
        if checkbox_match:
            indent = len(checkbox_match.group(1) or "")
            if indent > 2:
                continue
            title = checkbox_match.group("title")
            checked = checkbox_match.group("checked").strip().lower() == "x"
            inline_match = INLINE_ID_RE.search(title)
            if inline_match:
                task_id, inline_title = inline_match.group(1), inline_match.group(2)
                status = "Done" if checked else "Queued"
                add_task(tasks, task_id, inline_title, None, status, source, "inline")
            else:
                status = "Done" if checked else "Queued"
                add_no_id_task(no_id_tasks, title, status, source)
            continue

        numbered_match = NUMBERED_RE.match(line)
        if numbered_match:
            indent = len(numbered_match.group(1) or "")
            if indent > 2:
                continue
            title = numbered_match.group("title")
            inline_match = INLINE_ID_RE.search(title)
            if inline_match:
                task_id, inline_title = inline_match.group(1), inline_match.group(2)
                add_task(tasks, task_id, inline_title, None, None, source, "inline")
            else:
                add_no_id_task(no_id_tasks, title, "Unknown", source)
            continue

        inline_match = INLINE_ID_RE.search(line)
        if inline_match:
            task_id, title = inline_match.group(1), inline_match.group(2)
            add_task(tasks, task_id, title, None, None, source, "inline")


def add_task(
    tasks: dict[str, TaskEntry],
    task_id: str,
    title: str | None,
    priority: str | None,
    status: str | None,
    source: str,
    title_kind: str,
    depends_on: str | None = None,
    assignee: str | None = None,
    created: str | None = None,
    updated: str | None = None,
) -> None:
    task_id = task_id.strip()
    title_text = normalize_space(title or "")
    if title_text.lower() in PLACEHOLDER_TITLES or title_text == task_id:
        title_text = ""
    entry = tasks.get(task_id)
    if not entry:
        entry = TaskEntry(task_id=task_id)
        tasks[task_id] = entry
    entry.sources.add(source)
    if title_text:
        entry.title_sources[title_text].add(source)
        rank = TITLE_RANK.get(title_kind, 0)
        if rank > entry.title_rank or (
            rank == entry.title_rank and len(title_text) > len(entry.title)
        ):
            entry.title = title_text
            entry.title_rank = rank
    if status:
        entry.status = best_status(entry.status, normalize_status(status))
    if priority:
        entry.priority = best_priority(entry.priority, normalize_priority(priority))
    meta_rank = source_rank(source)
    meta_fields = {
        "depends_on": depends_on,
        "assignee": assignee,
        "created": created,
        "updated": updated,
    }
    for field_name, candidate in meta_fields.items():
        value = normalize_meta_value(candidate)
        if not value:
            continue
        current_rank = entry.meta_ranks.get(field_name, -1)
        current_value = getattr(entry, field_name, "-")
        if current_rank < meta_rank or current_value in {"", "-"}:
            setattr(entry, field_name, value)
            entry.meta_ranks[field_name] = meta_rank


def add_no_id_task(
    no_id_tasks: dict[str, NoIdEntry], title: str, status: str, source: str
) -> None:
    title_text = normalize_space(title)
    if not title_text:
        return
    key = title_text.lower()
    entry = no_id_tasks.get(key)
    if not entry:
        entry = NoIdEntry(title=title_text, status=status)
        no_id_tasks[key] = entry
    entry.status = best_status(entry.status, normalize_status(status))
    entry.sources.add(source)


def sort_task_id(task_id: str) -> tuple[str, int, str]:
    match = re.match(r"([A-Z][A-Z0-9]+)-(\d+)", task_id)
    if match:
        return (match.group(1), int(match.group(2)), task_id)
    return (task_id, 0, task_id)


def build_output(
    tasks: dict[str, TaskEntry],
    no_id_tasks: dict[str, NoIdEntry],
    collisions: dict[str, dict[str, set[str]]],
    sources: Iterable[str],
    head_sources: Iterable[str],
) -> str:
    def normalize_title(title: str) -> str:
        cleaned = normalize_space(title)
        cleaned = re.sub(r"[`*_]+", "", cleaned).strip()
        return cleaned.lower()

    filtered_collisions: dict[str, dict[str, dict[str, Any]]] = {}
    for task_id, title_map in collisions.items():
        entry = tasks.get(task_id)
        canonical_norm = normalize_title(entry.title) if entry else ""
        merged: dict[str, dict[str, Any]] = {}
        for title, srcs in title_map.items():
            norm = normalize_title(title)
            if not norm or norm in PLACEHOLDER_TITLES:
                continue
            if canonical_norm and norm == canonical_norm:
                continue
            if norm not in merged:
                merged[norm] = {
                    "title": normalize_space(re.sub(r"[`*_]+", "", title)),
                    "sources": set(),
                }
            merged[norm]["sources"].update(srcs)
        if merged:
            filtered_collisions[task_id] = merged

    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    status_counts = defaultdict(int)
    for entry in tasks.values():
        status_counts[entry.status] += 1
    for entry in no_id_tasks.values():
        status_counts[entry.status] += 1

    lines = [
        "# AAS Master Task Board (Consolidated)",
        "",
        f"Updated: {now}",
        "",
        "## Summary",
        f"- Sources scanned: {len(list(sources))}",
        f"- Tasks with IDs: {len(tasks)}",
        f"- Tasks without IDs: {len(no_id_tasks)}",
        f"- ID collisions: {len(filtered_collisions)}",
        "- Status counts: "
        + " | ".join(
            f"{status} {status_counts.get(status, 0)}"
            for status in ["Done", "In Progress", "Blocked", "Queued", "Unknown"]
        ),
        "- Official board: guild/ACTIVE_TASKS.md (mirrored to artifacts/guild and artifacts/handoff)",
    ]
    head_sources_list = list(head_sources)
    if head_sources_list:
        lines.append(
            "- Sources read from git HEAD: " + ", ".join(sorted(head_sources_list))
        )
    lines.append(
        "- Notes: Priorities and statuses are only set when explicit in source content."
    )
    lines.append("")
    lines.append("## Consolidated Tasks (by ID)")
    lines.append(
        "| ID | Priority | Title | Depends On | Status | Assignee | Created | Updated | Sources |"
    )
    lines.append("|:---|:---|:---|:---|:---|:---|:---|:---|:---|")

    for task_id in sorted(tasks.keys(), key=sort_task_id):
        entry = tasks[task_id]
        sources_text = ", ".join(sorted(entry.sources))
        lines.append(
            f"| {entry.task_id} | {entry.priority} | {entry.title or 'Unknown'} | "
            f"{entry.depends_on} | {entry.status} | {entry.assignee} | "
            f"{entry.created} | {entry.updated} | {sources_text} |"
        )

    lines.append("")
    lines.append("## Tasks Without IDs")
    lines.append("| Title | Status | Sources |")
    lines.append("|:---|:---|:---|")
    for key in sorted(no_id_tasks.keys()):
        entry = no_id_tasks[key]
        sources_text = ", ".join(sorted(entry.sources))
        lines.append(f"| {entry.title} | {entry.status} | {sources_text} |")

    lines.append("")
    lines.append("## ID Collisions")
    if filtered_collisions:
        for task_id in sorted(filtered_collisions.keys(), key=sort_task_id):
            variants = []
            for entry in sorted(
                filtered_collisions[task_id].values(),
                key=lambda item: item["title"],
            ):
                sources_text = ", ".join(sorted(entry["sources"]))
                variants.append(f"{entry['title']} (sources: {sources_text})")
            lines.append(f"- {task_id}: " + "; ".join(variants))
    else:
        lines.append("- None")

    lines.append("")
    lines.append("## Sources Scanned")
    for source in sorted(sources):
        lines.append(f"- {source}")

    lines.append("")
    return "\n".join(lines)


def build_registry(tasks: dict[str, TaskEntry], registry_path: Path) -> dict:
    existing = {}
    if registry_path.exists():
        try:
            existing = json.loads(registry_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            existing = {}

    metadata = dict(existing.get("metadata", {}))
    if "description" not in metadata:
        metadata["description"] = "Task registry for AAS Autonomous Handoff Protocol"
    metadata["source"] = "guild/ACTIVE_TASKS.md"

    def normalize_assignee(value: str) -> str | None:
        if value.strip() in {"", "-"}:
            return None
        return value

    def normalize_date(value: str) -> str | None:
        if value.strip() in {"", "-"}:
            return None
        return value

    task_entries: dict[str, dict] = {}
    for task_id in sorted(tasks.keys(), key=sort_task_id):
        entry = tasks[task_id]
        depends_on = entry.depends_on.strip()
        dependencies = (
            []
            if depends_on in {"", "-"}
            else [d.strip() for d in depends_on.split(",") if d.strip()]
        )
        task_entries[task_id] = {
            "id": entry.task_id,
            "priority": entry.priority,
            "title": entry.title or "Unknown",
            "status": entry.status,
            "assignee": normalize_assignee(entry.assignee),
            "dependencies": dependencies,
            "created": normalize_date(entry.created),
            "updated": normalize_date(entry.updated),
        }

    completed = sum(
        1 for entry in tasks.values() if entry.status.lower() == "done"
    )
    in_progress = sum(
        1
        for entry in tasks.values()
        if entry.status.lower() in {"in progress", "in-progress"}
    )
    queued = sum(
        1 for entry in tasks.values() if entry.status.lower() == "queued"
    )

    return {
        "$schema": existing.get(
            "$schema", "https://json-schema.org/draft-07/schema"
        ),
        "version": existing.get("version", "1.0.0"),
        "last_updated": dt.datetime.now(dt.timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        ),
        "metadata": metadata,
        "tasks": task_entries,
        "statistics": {
            "total_tasks": len(tasks),
            "completed": completed,
            "in_progress": in_progress,
            "queued": queued,
            "agents_active": existing.get("statistics", {}).get("agents_active", 0),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Consolidate task lists into the AAS master board."
    )
    parser.add_argument(
        "--base", type=Path, help="Base directory to scan (defaults to repo parent)."
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Output file path (defaults to guild/ACTIVE_TASKS.md).",
    )
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[1]
    base_dir = args.base or repo_root.parent
    guild_path = repo_root / "guild" / "ACTIVE_TASKS.md"
    output_path = args.output or guild_path
    handoff_path = repo_root / "artifacts" / "handoff" / "ACTIVE_TASKS.md"
    artifact_guild_path = repo_root / "artifacts" / "guild" / "ACTIVE_TASKS.md"

    exclude_dirs = {
        ".git",
        "node_modules",
        "bin",
        "obj",
        "dist",
        "build",
        ".venv",
        "venv",
        "__pycache__",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        ".cache",
        "_secrets",
        "_tmp",
        "temp",
        "temp_restore",
    }
    include_name = re.compile(r"(task|todo|roadmap|plan|backlog)", re.IGNORECASE)
    include_exts = {".md", ".txt"}

    mirror_paths = {
        guild_path.resolve(),
        handoff_path.resolve(),
        artifact_guild_path.resolve(),
    }
    mirror_paths.add(output_path.resolve())
    output_excludes = set(mirror_paths)
    output_excludes.discard(guild_path.resolve())
    head_sources: set[Path] = set()

    file_paths: list[Path] = []
    for root, dirs, files in os.walk(base_dir):
        dirs[:] = [d for d in dirs if d not in exclude_dirs]
        for name in files:
            if Path(name).suffix.lower() not in include_exts:
                continue
            if not include_name.search(name):
                continue
            path = (Path(root) / name).resolve()
            if path in output_excludes:
                continue
            file_paths.append(path)

    file_paths.extend(head_sources)
    file_paths = sorted(set(file_paths))

    tasks: dict[str, TaskEntry] = {}
    no_id_tasks: dict[str, NoIdEntry] = {}
    sources: list[str] = []
    head_source_labels: list[str] = []

    for path in file_paths:
        rel_source = (
            str(path.relative_to(base_dir))
            if path.is_relative_to(base_dir)
            else str(path)
        )
        content = None
        if path in head_sources and path.is_relative_to(repo_root):
            rel_path = path.relative_to(repo_root)
            content = read_git_head(repo_root, rel_path)
            if content is not None:
                head_source_labels.append(rel_source)
        if content is None:
            try:
                content = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
        sources.append(rel_source)
        extract_tasks_from_text(content, rel_source, tasks, no_id_tasks)

    collisions: dict[str, dict[str, set[str]]] = {}
    for task_id, entry in tasks.items():
        if len(entry.title_sources) > 1:
            collisions[task_id] = dict(entry.title_sources)

    output = build_output(tasks, no_id_tasks, collisions, sources, head_source_labels)
    for path in sorted(mirror_paths):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(output, encoding="utf-8")
    registry_path = repo_root / "guild" / "registry.json"
    registry = build_registry(tasks, registry_path)
    registry_path.write_text(json.dumps(registry, indent=2), encoding="utf-8")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
