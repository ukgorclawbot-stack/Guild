#!/usr/bin/env python3
"""Generate Guild task reports from guild/ACTIVE_TASKS.md.

Outputs (timestamped) in artifacts/guild/reports:
- ACTIVE_TASKS_COLLISION_MAP_*.md/json
- ACTIVE_TASKS_METADATA_FILL_*.md/csv/json
- ACTIVE_BACKLOG_*.csv/json
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path


def split_entries(raw: str) -> list[str]:
    """Split collision entries on semicolons not inside parentheses."""
    entries: list[str] = []
    buf: list[str] = []
    depth = 0
    for ch in raw:
        if ch == "(":
            depth += 1
        elif ch == ")" and depth > 0:
            depth -= 1
        if ch == ";" and depth == 0:
            entry = "".join(buf).strip()
            if entry:
                entries.append(entry)
            buf = []
            continue
        buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        entries.append(tail)
    return entries


def norm_title(title: str) -> str:
    return re.sub(r"\s+", " ", title.strip().lower())


def parse_active_tasks(path: Path):
    lines = path.read_text(encoding="utf-8").splitlines()
    state = "pre"
    id_rows = []
    noid_rows = []
    collisions_list = []

    skip_remap = False

    for line in lines:
        if line.startswith("## Consolidated Tasks (by ID)"):
            state = "id"
            continue
        if line.startswith("## Tasks Without IDs"):
            state = "noid"
            continue
        if line.startswith("## ID Collisions"):
            state = "collisions"
            continue

        if state == "id":
            if not line.startswith("|"):
                continue
            if re.match(r"^\|\s*:?-+", line):
                continue
            parts = [p.strip() for p in line.strip().strip("|").split("|")]
            if len(parts) < 9 or parts[0].lower() == "id":
                continue
            id_rows.append(
                {
                    "id": parts[0],
                    "priority": parts[1],
                    "title": parts[2],
                    "depends_on": parts[3],
                    "status": parts[4],
                    "assignee": parts[5],
                    "created": parts[6],
                    "updated": parts[7],
                    "sources": parts[8],
                }
            )
        elif state == "noid":
            if not line.startswith("|"):
                continue
            if re.match(r"^\|\s*:?-+", line):
                continue
            parts = [p.strip() for p in line.strip().strip("|").split("|")]
            if len(parts) < 3 or parts[0].lower() == "title":
                continue
            noid_rows.append(
                {"title": parts[0], "status": parts[1], "sources": parts[2]}
            )
        elif state == "collisions":
            if line.strip().startswith("### Collision Remaps"):
                skip_remap = True
                continue
            if skip_remap:
                if line.strip() == "":
                    skip_remap = False
                continue
            if line.strip().startswith("- "):
                collisions_list.append(line.strip())

    return id_rows, noid_rows, collisions_list


def build_collision_map(id_rows, collisions_list):
    id_index = {r["id"]: r for r in id_rows}

    # Prefix tracking
    prefix_max = defaultdict(int)
    prefix_width = defaultdict(int)
    for r in id_rows:
        m = re.match(r"^([A-Za-z]+)-(\d+)$", r["id"])
        if m:
            prefix, num = m.group(1), int(m.group(2))
            prefix_max[prefix] = max(prefix_max[prefix], num)
            prefix_width[prefix] = max(prefix_width[prefix], len(m.group(2)))

    next_id = {p: n + 1 for p, n in prefix_max.items()}

    title_to_ids = defaultdict(list)
    for r in id_rows:
        title_to_ids[norm_title(r["title"])].append(r["id"])

    collisions = []
    for line in collisions_list:
        m = re.match(r"^-\s+([^:]+):\s*(.*)$", line)
        if not m:
            continue
        cid = m.group(1).strip()
        rest = m.group(2).strip()
        entries_raw = split_entries(rest)
        entries = []
        for entry in entries_raw:
            title = entry
            sources = ""
            m2 = re.match(r"^(.*)\s*\(sources:\s*(.*)\)$", entry)
            if m2:
                title = m2.group(1).strip()
                sources = m2.group(2).strip()
            entries.append({"title": title, "sources": sources})

        canonical = id_index.get(cid)
        canonical_title = (
            canonical["title"]
            if canonical
            else (entries[0]["title"] if entries else None)
        )
        canonical_norm = norm_title(canonical_title) if canonical_title else ""

        proposed = []
        already_mapped = []

        for entry in entries:
            entry_norm = norm_title(entry["title"])
            if entry_norm == canonical_norm:
                continue
            if entry_norm in title_to_ids:
                already_mapped.append(
                    {
                        "title": entry["title"],
                        "sources": entry["sources"],
                        "existing_ids": title_to_ids[entry_norm],
                    }
                )
                continue

            m3 = re.match(r"^([A-Za-z]+)-(\d+)$", cid)
            prefix = m3.group(1) if m3 else "AAS"
            num = next_id.get(prefix, 1)
            width = prefix_width.get(prefix, 3)
            new_id = f"{prefix}-{num:0{width}d}"
            next_id[prefix] = num + 1
            proposed.append(
                {"new_id": new_id, "title": entry["title"], "sources": entry["sources"]}
            )

        collisions.append(
            {
                "id": cid,
                "canonical": canonical,
                "canonical_title": canonical_title,
                "conflicts": entries,
                "proposed": proposed,
                "already_mapped": already_mapped,
                "has_canonical_in_table": cid in id_index,
            }
        )

    return collisions


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Guild task reports.")
    parser.add_argument(
        "--board",
        default="guild/ACTIVE_TASKS.md",
        help="Path to ACTIVE_TASKS.md (relative to repo root).",
    )
    parser.add_argument(
        "--output-dir",
        default="artifacts/guild/reports",
        help="Directory to write reports (relative to repo root).",
    )
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[1]
    board_path = (repo_root / args.board).resolve()
    output_dir = (repo_root / args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    id_rows, noid_rows, collisions_list = parse_active_tasks(board_path)

    now = datetime.now(timezone.utc)
    stamp = now.strftime("%Y%m%d_%H%M")
    now_str = now.strftime("%Y-%m-%d %H:%M UTC")

    # Collision map
    collisions = build_collision_map(id_rows, collisions_list)
    collision_report = output_dir / f"ACTIVE_TASKS_COLLISION_MAP_{stamp}.md"
    collision_json = output_dir / f"ACTIVE_TASKS_COLLISION_MAP_{stamp}.json"

    with collision_report.open("w", encoding="utf-8", newline="") as f:
        f.write("# ACTIVE_TASKS Collision Resolution Map\n\n")
        f.write(f"Generated: {now_str}\n")
        f.write(f"Source: {board_path}\n\n")
        f.write("Resolution rules:\n")
        f.write("- Canonical entry uses the consolidated table row when present.\n")
        f.write(
            "- If no consolidated row exists, the first collision entry is proposed as canonical.\n"
        )
        f.write(
            "- Proposed IDs are assigned using the next available number per prefix.\n"
        )
        f.write(
            "- Entries already present in the table are reported as already_mapped.\n\n"
        )

        total = len(collisions)
        has_canonical = sum(1 for c in collisions if c["has_canonical_in_table"])
        f.write("Summary:\n")
        f.write(f"- Collisions: {total}\n")
        f.write(f"- IDs with canonical rows in table: {has_canonical}\n")
        f.write(f"- IDs without canonical rows in table: {total - has_canonical}\n\n")

        for c in collisions:
            f.write(f"## {c['id']}\n")
            if c["canonical_title"]:
                f.write(f"Canonical: {c['canonical_title']}\n")
            else:
                f.write("Canonical: -\n")
            if c["conflicts"]:
                f.write("Conflicts:\n")
                for entry in c["conflicts"]:
                    sources = (
                        f" (sources: {entry['sources']})" if entry["sources"] else ""
                    )
                    f.write(f"- {entry['title']}{sources}\n")
            if c["already_mapped"]:
                f.write("Already mapped:\n")
                for entry in c["already_mapped"]:
                    sources = (
                        f" (sources: {entry['sources']})" if entry["sources"] else ""
                    )
                    f.write(
                        f"- {entry['title']} -> {', '.join(entry['existing_ids'])}{sources}\n"
                    )
            if c["proposed"]:
                f.write("Proposed remaps:\n")
                for entry in c["proposed"]:
                    sources = (
                        f" (sources: {entry['sources']})" if entry["sources"] else ""
                    )
                    f.write(f"- {entry['new_id']}: {entry['title']}{sources}\n")
            f.write("\n")

    with collision_json.open("w", encoding="utf-8") as f:
        json.dump(
            {
                "generated_at": now_str,
                "source": str(board_path),
                "collisions": collisions,
            },
            f,
            indent=2,
        )

    # Metadata fill report
    metadata_rows = []
    for r in id_rows:
        reasons = []
        proposed_priority = r["priority"]
        proposed_status = r["status"]
        proposed_assignee = r["assignee"]
        if r["priority"] == "Unknown":
            proposed_priority = "Medium"
            reasons.append("priority: Unknown -> Medium")
        if r["status"] == "Unknown":
            proposed_status = "Queued"
            reasons.append("status: Unknown -> Queued")
        if r["assignee"] in ("-", ""):
            proposed_assignee = "Unassigned"
            reasons.append("assignee: - -> Unassigned")
        if reasons:
            metadata_rows.append(
                {
                    "has_id": True,
                    "id": r["id"],
                    "title": r["title"],
                    "current_priority": r["priority"],
                    "proposed_priority": proposed_priority,
                    "current_status": r["status"],
                    "proposed_status": proposed_status,
                    "current_assignee": r["assignee"],
                    "proposed_assignee": proposed_assignee,
                    "reason": "; ".join(reasons),
                }
            )

    for r in noid_rows:
        if r["status"] == "Unknown":
            metadata_rows.append(
                {
                    "has_id": False,
                    "id": "",
                    "title": r["title"],
                    "current_priority": "",
                    "proposed_priority": "",
                    "current_status": r["status"],
                    "proposed_status": "Queued",
                    "current_assignee": "",
                    "proposed_assignee": "",
                    "reason": "status: Unknown -> Queued",
                }
            )

    metadata_csv = output_dir / f"ACTIVE_TASKS_METADATA_FILL_{stamp}.csv"
    metadata_json = output_dir / f"ACTIVE_TASKS_METADATA_FILL_{stamp}.json"
    metadata_md = output_dir / f"ACTIVE_TASKS_METADATA_FILL_{stamp}.md"

    fields = [
        "has_id",
        "id",
        "title",
        "current_priority",
        "proposed_priority",
        "current_status",
        "proposed_status",
        "current_assignee",
        "proposed_assignee",
        "reason",
    ]
    with metadata_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(metadata_rows)

    with metadata_json.open("w", encoding="utf-8") as f:
        json.dump(
            {
                "generated_at": now_str,
                "source": str(board_path),
                "rows": metadata_rows,
            },
            f,
            indent=2,
        )

    id_unknown_priority = sum(1 for r in id_rows if r["priority"] == "Unknown")
    id_unknown_status = sum(1 for r in id_rows if r["status"] == "Unknown")
    id_missing_assignee = sum(1 for r in id_rows if r["assignee"] in ("-", ""))
    noid_unknown_status = sum(1 for r in noid_rows if r["status"] == "Unknown")

    with metadata_md.open("w", encoding="utf-8") as f:
        f.write("# ACTIVE_TASKS Metadata Fill Pass (Proposed)\n\n")
        f.write(f"Generated: {now_str}\n")
        f.write(f"Source: {board_path}\n\n")
        f.write("Counts:\n")
        f.write(f"- ID tasks with Unknown priority: {id_unknown_priority}\n")
        f.write(f"- ID tasks with Unknown status: {id_unknown_status}\n")
        f.write(f"- ID tasks missing assignee: {id_missing_assignee}\n")
        f.write(f"- No-ID tasks with Unknown status: {noid_unknown_status}\n")
        f.write("\n")
        f.write(f"Proposed rows exported to: {metadata_csv.name}\n")

    # Active backlog export
    active_statuses = {"Queued", "Blocked", "Unknown", "In Progress"}
    active_rows = []
    for r in id_rows:
        if r["status"] in active_statuses:
            active_rows.append(
                {
                    "has_id": True,
                    "id": r["id"],
                    "priority": r["priority"],
                    "status": r["status"],
                    "title": r["title"],
                    "depends_on": r["depends_on"],
                    "assignee": r["assignee"],
                    "created": r["created"],
                    "updated": r["updated"],
                    "sources": r["sources"],
                }
            )

    for r in noid_rows:
        if r["status"] in active_statuses:
            active_rows.append(
                {
                    "has_id": False,
                    "id": "",
                    "priority": "",
                    "status": r["status"],
                    "title": r["title"],
                    "depends_on": "",
                    "assignee": "",
                    "created": "",
                    "updated": "",
                    "sources": r["sources"],
                }
            )

    active_csv = output_dir / f"ACTIVE_BACKLOG_{stamp}.csv"
    active_json = output_dir / f"ACTIVE_BACKLOG_{stamp}.json"

    active_fields = [
        "has_id",
        "id",
        "priority",
        "status",
        "title",
        "depends_on",
        "assignee",
        "created",
        "updated",
        "sources",
    ]
    with active_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=active_fields)
        writer.writeheader()
        writer.writerows(active_rows)

    with active_json.open("w", encoding="utf-8") as f:
        json.dump(
            {
                "generated_at": now_str,
                "source": str(board_path),
                "active_statuses": sorted(active_statuses),
                "rows": active_rows,
            },
            f,
            indent=2,
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
