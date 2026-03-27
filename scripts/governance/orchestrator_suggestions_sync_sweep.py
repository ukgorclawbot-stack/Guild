#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple


SYNC_FILENAME = "MASTER_SUGGESTIONS_SYNC.md"
SUGGESTIONS_FILENAMES = (
    "SUGGESTIONS_BIN.md",
    "SUGGESTIONS.md",
)
PREFERRED_BOOTSTRAP_PATH = Path("docs/research/SUGGESTIONS_BIN.md")


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_gitmodules(repo_root: Path) -> List[Path]:
    gitmodules = repo_root / ".gitmodules"
    if not gitmodules.exists():
        return []
    submodules: List[Path] = []
    for line in gitmodules.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped.startswith("path ="):
            continue
        rel = stripped.split("=", 1)[1].strip()
        candidate = (repo_root / rel).resolve()
        if candidate.exists():
            submodules.append(candidate)
    return submodules


def _target_repos(aas_root: Path, workspace_root: Path) -> List[Path]:
    targets: Set[Path] = {aas_root.resolve()}
    for submodule in _parse_gitmodules(aas_root):
        targets.add(submodule.resolve())
    sibling_guild = workspace_root / "Guild"
    if (sibling_guild / ".git").exists():
        targets.add(sibling_guild.resolve())
    return sorted(targets)


def _owning_repo_for_path(path: Path, repo_roots: Iterable[Path]) -> Optional[Path]:
    owner: Optional[Path] = None
    for repo_root in repo_roots:
        try:
            path.relative_to(repo_root)
        except ValueError:
            continue
        if owner is None or len(repo_root.parts) > len(owner.parts):
            owner = repo_root
    return owner


def _discover_suggestion_docs(repo_root: Path, fast_scan: bool = False) -> List[Path]:
    preferred_paths = [
        repo_root / "docs" / "research" / "SUGGESTIONS_BIN.md",
        repo_root / "docs" / "source-of-truth" / "SUGGESTIONS_BIN.md",
        repo_root / "docs" / "SUGGESTIONS_BIN.md",
        repo_root / "SUGGESTIONS_BIN.md",
    ]
    found: Set[Path] = set(path.resolve() for path in preferred_paths if path.exists())

    if not fast_scan:
        skip_dir_fragments = {
            ".git",
            ".venv",
            "venv",
            "node_modules",
            "__pycache__",
            "worktrees",
        }

        for root, dirs, files in os.walk(repo_root, topdown=True, followlinks=False):
            dirs[:] = [
                name
                for name in dirs
                if not any(fragment in name.lower() for fragment in skip_dir_fragments)
            ]
            for filename in files:
                if filename not in SUGGESTIONS_FILENAMES:
                    continue
                path = (Path(root) / filename).resolve()
                found.add(path)

    return sorted(found)


_BULLET_RE = re.compile(r"^(?P<indent>\s*)[-*]\s+(?P<text>.+?)\s*$")
_NUMBERED_RE = re.compile(r"^(?P<indent>\s*)\d+\.\s+(?P<text>.+?)\s*$")
_HEADING_RE = re.compile(r"^\s*#{1,6}\s+(.+?)\s*$")
_RISK_RE = re.compile(r"\bR([0-3])\b", re.IGNORECASE)
_HORIZON_RE = re.compile(r"\bH([0-5])\b", re.IGNORECASE)
_LANE_RE = re.compile(r"\blane\s*[:=]\s*([A-Ja-j]|10|[1-9])\b", re.IGNORECASE)
_PLACEHOLDER_RE = re.compile(r"<[^>]+>")
_META_KEY_RE = re.compile(
    r"^(problem|impact|dependencies|verify|rollback|source|notes?|repo_fit|risk_class|lane|horizon)\s*:\s*(.+)$",
    re.IGNORECASE,
)


def _parse_list_line(line: str) -> Optional[Tuple[int, str]]:
    match = _BULLET_RE.match(line) or _NUMBERED_RE.match(line)
    if not match:
        return None
    indent = len(match.group("indent") or "")
    text = (match.group("text") or "").strip()
    return indent, text


def _strip_inline_tags(text: str) -> str:
    cleaned = text
    cleaned = re.sub(
        r"^(\[(?:R[0-3]|H[0-5]|lane\s*[:=]\s*[A-Ja-j]|lane\s*[:=]\s*10|lane\s*[:=]\s*[1-9])\]\s*)+",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    return cleaned.strip()


def _classify_priority(text: str) -> str:
    lower = text.lower()
    if "urgent" in lower or "critical" in lower:
        return "urgent"
    if "high" in lower:
        return "high"
    if "low" in lower:
        return "low"
    return "medium"


def _extract_risk_class(text: str) -> str:
    match = _RISK_RE.search(text)
    if not match:
        return "R1"
    return f"R{match.group(1)}"


def _extract_horizon(text: str) -> Optional[str]:
    match = _HORIZON_RE.search(text)
    if not match:
        return None
    return f"H{match.group(1)}"


def _normalize_horizon(value: str) -> Optional[str]:
    match = _HORIZON_RE.search(value.strip())
    if not match:
        return None
    return f"H{match.group(1)}"


def _normalize_risk_class(value: str) -> Optional[str]:
    match = _RISK_RE.search(value.strip())
    if not match:
        return None
    return f"R{match.group(1)}"


def _normalize_lane(value: str) -> Optional[str]:
    return _extract_lane(f"lane={value.strip()}")


def _extract_lane(text: str) -> Optional[str]:
    match = _LANE_RE.search(text)
    if not match:
        return None
    raw = match.group(1).upper()
    numeric_map = {
        "1": "A",
        "2": "B",
        "3": "C",
        "4": "D",
        "5": "E",
        "6": "F",
        "7": "G",
        "8": "H",
        "9": "I",
        "10": "J",
    }
    return numeric_map.get(raw, raw)


def _is_reference_heavy(text: str) -> bool:
    lower = text.lower().strip()
    if lower.startswith("http://") or lower.startswith("https://"):
        return True
    if "source:" in lower and "http" in lower:
        return True
    if re.fullmatch(r"`?.+://.+`?", lower):
        return True
    return False


def _build_actionability(entry: Dict[str, Any]) -> Dict[str, Any]:
    score = 0
    fields: Dict[str, str] = entry.get("fields", {})
    text = str(entry.get("text", ""))

    has_problem = bool(fields.get("problem"))
    has_impact = bool(fields.get("impact"))
    has_verify = bool(fields.get("verify"))
    has_rollback = bool(fields.get("rollback"))
    has_dependencies = bool(fields.get("dependencies"))
    has_source = bool(fields.get("source"))
    has_repo_fit = bool(fields.get("repo_fit"))
    has_risk_field = bool(fields.get("risk_class"))
    explicit_risk = bool(_RISK_RE.search(text))
    explicit_horizon = bool(_HORIZON_RE.search(text))
    lane_hint = bool(entry.get("lane"))

    if has_problem:
        score += 2
    if has_impact:
        score += 2
    if has_verify:
        score += 2
    if has_rollback:
        score += 1
    if has_dependencies:
        score += 1
    if has_source:
        score += 1
    if has_repo_fit:
        score += 1
    if has_risk_field:
        score += 1
    if explicit_risk:
        score += 1
    if explicit_horizon:
        score += 1
    if lane_hint:
        score += 1

    if _is_reference_heavy(text):
        score -= 2

    if score >= 7:
        tier = "high"
    elif score >= 4:
        tier = "medium"
    else:
        tier = "low"

    return {
        "score": score,
        "tier": tier,
        "reference_heavy": _is_reference_heavy(text),
        "signals": {
            "problem": has_problem,
            "impact": has_impact,
            "verify": has_verify,
            "rollback": has_rollback,
            "dependencies": has_dependencies,
            "source": has_source,
            "repo_fit": has_repo_fit,
            "risk_field": has_risk_field,
            "explicit_risk": explicit_risk,
            "explicit_horizon": explicit_horizon,
            "lane_hint": lane_hint,
        },
    }


def _entry_id(path: str, line: int, text: str) -> str:
    digest = hashlib.sha256(f"{path}:{line}:{text}".encode("utf-8")).hexdigest()
    return digest[:16]


def _normalize_dedupe_text(text: str) -> str:
    lowered = text.lower().strip()
    lowered = re.sub(r"`+", "", lowered)
    lowered = re.sub(r"[^a-z0-9]+", " ", lowered)
    return re.sub(r"\s+", " ", lowered).strip()


def _priority_score(entry: Dict[str, Any]) -> int:
    risk_weight = {"R0": 0, "R1": 1, "R2": 2, "R3": 3}
    horizon_weight = {"H0": 0, "H1": 4, "H2": 3, "H3": 2, "H4": 1, "H5": 0}

    actionability = int(entry.get("actionability", {}).get("score", 0))
    risk = str(entry.get("risk_class") or "R1").upper()
    horizon = str(entry.get("horizon") or "").upper()
    lane_bonus = 2 if entry.get("lane") else 0
    fields = entry.get("fields", {})
    repo_fit_bonus = 1 if isinstance(fields, dict) and fields.get("repo_fit") else 0
    dedupe_group_size = int(entry.get("dedupe_group_size", 1) or 1)
    duplicate_penalty = max(0, dedupe_group_size - 1) * 3

    return (
        (actionability * 10)
        + (risk_weight.get(risk, 1) * 20)
        + (horizon_weight.get(horizon, 0) * 5)
        + lane_bonus
        + repo_fit_bonus
        - duplicate_penalty
    )


def _annotate_priority_and_dedupe(
    suggestions: List[Dict[str, Any]]
) -> Dict[str, Any]:
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for entry in suggestions:
        dedupe_key = _normalize_dedupe_text(str(entry.get("text", "")))
        if not dedupe_key:
            dedupe_key = f"id:{entry.get('suggestion_id', '')}"
        entry["dedupe_key"] = dedupe_key
        groups.setdefault(dedupe_key, []).append(entry)

    top_duplicate_groups: List[Dict[str, Any]] = []
    duplicate_entry_count = 0
    duplicate_group_count = 0

    for dedupe_key, entries in groups.items():
        entries.sort(
            key=lambda row: (
                str(row.get("repo", "")).lower(),
                str(row.get("source_path", "")).lower(),
                int(row.get("source_line", 0)),
                str(row.get("suggestion_id", "")),
            )
        )
        canonical_id = str(entries[0].get("suggestion_id", ""))
        group_size = len(entries)
        if group_size > 1:
            duplicate_group_count += 1
            duplicate_entry_count += group_size
            top_duplicate_groups.append(
                {
                    "dedupe_key": dedupe_key,
                    "count": group_size,
                    "canonical_suggestion_id": canonical_id,
                    "canonical_text": str(entries[0].get("text", ""))[:120],
                }
            )
        for index, entry in enumerate(entries, start=1):
            entry["dedupe_group_size"] = group_size
            entry["dedupe_group_index"] = index
            entry["dedupe_canonical_id"] = canonical_id
            entry["priority_score"] = _priority_score(entry)

    top_duplicate_groups.sort(
        key=lambda row: (-int(row.get("count", 0)), str(row.get("dedupe_key", "")))
    )
    top_duplicate_groups = top_duplicate_groups[:20]

    ranked = sorted(
        suggestions,
        key=lambda row: (
            -int(row.get("priority_score", 0)),
            str(row.get("risk_class", "R1")),
            -int(row.get("actionability", {}).get("score", 0)),
            str(row.get("repo", "")).lower(),
            str(row.get("source_path", "")).lower(),
            int(row.get("source_line", 0)),
        ),
    )
    for rank, entry in enumerate(ranked, start=1):
        entry["priority_rank"] = rank

    return {
        "duplicate_group_count": duplicate_group_count,
        "duplicate_entry_count": duplicate_entry_count,
        "top_duplicate_groups": top_duplicate_groups,
    }


def _extract_suggestions_from_file(
    *,
    repo_name: str,
    workspace_root: Path,
    file_path: Path,
) -> Tuple[List[Dict[str, Any]], str]:
    text = file_path.read_text(encoding="utf-8")
    title = file_path.stem
    for line in text.splitlines():
        heading = _HEADING_RE.match(line)
        if heading:
            title = heading.group(1).strip()
            break

    rel = file_path
    try:
        rel = file_path.relative_to(workspace_root)
    except ValueError:
        pass

    current_section = "unsectioned"
    suggestions: List[Dict[str, Any]] = []
    current_entry: Optional[Dict[str, Any]] = None

    def _finalize_current_entry() -> None:
        nonlocal current_entry
        if current_entry is None:
            return
        if len(str(current_entry.get("text", "")).strip()) < 5:
            current_entry = None
            return
        actionability = _build_actionability(current_entry)
        current_entry["actionability"] = actionability
        suggestions.append(current_entry)
        current_entry = None

    for idx, line in enumerate(text.splitlines(), start=1):
        heading = _HEADING_RE.match(line)
        if heading:
            _finalize_current_entry()
            current_section = heading.group(1).strip()
            continue

        parsed = _parse_list_line(line)
        if not parsed:
            continue
        indent, entry_text = parsed

        if len(entry_text) < 5:
            continue
        if entry_text.startswith("`") and entry_text.endswith("`"):
            continue
        if _PLACEHOLDER_RE.search(entry_text):
            continue

        meta_match = _META_KEY_RE.match(entry_text)
        if indent > 0 and current_entry is not None and meta_match:
            key = meta_match.group(1).lower()
            value = meta_match.group(2).strip()
            if key == "note":
                key = "notes"
            if key == "notes":
                existing_notes = current_entry.setdefault("notes", [])
                if isinstance(existing_notes, list):
                    existing_notes.append(value)
            elif key == "risk_class":
                normalized_risk = _normalize_risk_class(value)
                if normalized_risk:
                    current_entry["risk_class"] = normalized_risk
                fields = current_entry.setdefault("fields", {})
                if isinstance(fields, dict):
                    fields[key] = value
            elif key == "lane":
                normalized_lane = _normalize_lane(value)
                if normalized_lane:
                    current_entry["lane"] = normalized_lane
                fields = current_entry.setdefault("fields", {})
                if isinstance(fields, dict):
                    fields[key] = value
            elif key == "horizon":
                normalized_horizon = _normalize_horizon(value)
                if normalized_horizon:
                    current_entry["horizon"] = normalized_horizon
                fields = current_entry.setdefault("fields", {})
                if isinstance(fields, dict):
                    fields[key] = value
            else:
                fields = current_entry.setdefault("fields", {})
                if isinstance(fields, dict):
                    fields[key] = value
            continue

        if indent > 0:
            continue

        _finalize_current_entry()
        cleaned_entry_text = _strip_inline_tags(entry_text)
        current_entry = {
            "suggestion_id": _entry_id(
                str(rel).replace("\\", "/"), idx, cleaned_entry_text
            ),
            "repo": repo_name,
            "source_path": str(rel).replace("\\", "/"),
            "source_line": idx,
            "section": current_section,
            "text": cleaned_entry_text,
            "raw_text": entry_text,
            "priority": _classify_priority(entry_text),
            "risk_class": _extract_risk_class(entry_text),
            "horizon": _extract_horizon(entry_text),
            "lane": _extract_lane(entry_text),
            "fields": {},
            "notes": [],
        }

    _finalize_current_entry()

    return suggestions, title


def _distribution_path(repo_root: Path, filename: str) -> Path:
    docs_dir = repo_root / "docs"
    if docs_dir.exists() and docs_dir.is_dir():
        return docs_dir / filename
    return repo_root / filename


def _build_sync_markdown(
    *,
    generated_utc: str,
    workspace_root: Path,
    files_index: List[Dict[str, Any]],
    suggestions: List[Dict[str, Any]],
    min_actionability_score: int,
    dedupe_summary: Dict[str, Any],
) -> str:
    by_repo: Dict[str, int] = {}
    by_risk: Dict[str, int] = {"R0": 0, "R1": 0, "R2": 0, "R3": 0}
    by_lane: Dict[str, int] = {}
    by_tier: Dict[str, int] = {"high": 0, "medium": 0, "low": 0}
    for entry in suggestions:
        by_repo[entry["repo"]] = by_repo.get(entry["repo"], 0) + 1
        risk = entry.get("risk_class") or "R1"
        by_risk[risk] = by_risk.get(risk, 0) + 1
        lane = entry.get("lane") or "unassigned"
        by_lane[lane] = by_lane.get(lane, 0) + 1
        tier = str(entry.get("actionability", {}).get("tier", "low"))
        by_tier[tier] = by_tier.get(tier, 0) + 1

    lines: List[str] = []
    lines.append("# Master Suggestions Synchronization Baseline")
    lines.append("")
    lines.append("Status: Active")
    lines.append(f"Generated UTC: {generated_utc}")
    lines.append(f"Workspace root: `{workspace_root}`")
    lines.append("")
    lines.append("## Purpose")
    lines.append("")
    lines.append(
        "Aggregate repo-side suggestion bins into one orchestrator-level input for"
    )
    lines.append("lane planning, delegation prep, and next roadmap drafting cycles.")
    lines.append("")
    lines.append("## Summary")
    lines.append("")
    lines.append(f"- Suggestion documents discovered: **{len(files_index)}**")
    lines.append(f"- Suggestion entries extracted: **{len(suggestions)}**")
    lines.append(f"- Repos with suggestions: **{len(by_repo)}**")
    lines.append("")
    lines.append("### Risk class distribution")
    lines.append("")
    for risk in ("R0", "R1", "R2", "R3"):
        lines.append(f"- {risk}: {by_risk.get(risk, 0)}")
    lines.append("")
    lines.append("### Lane hint distribution")
    lines.append("")
    for lane, count in sorted(by_lane.items(), key=lambda item: item[0]):
        lines.append(f"- {lane}: {count}")
    lines.append("")
    lines.append("### Actionability tier distribution")
    lines.append("")
    lines.append(f"- high: {by_tier.get('high', 0)}")
    lines.append(f"- medium: {by_tier.get('medium', 0)}")
    lines.append(f"- low: {by_tier.get('low', 0)}")
    lines.append("")
    lines.append("### De-duplication summary")
    lines.append("")
    lines.append(
        f"- Duplicate groups: {int(dedupe_summary.get('duplicate_group_count', 0))}"
    )
    lines.append(
        f"- Duplicate entries: {int(dedupe_summary.get('duplicate_entry_count', 0))}"
    )
    top_dupes = dedupe_summary.get("top_duplicate_groups", [])
    if isinstance(top_dupes, list) and top_dupes:
        lines.append("- Top duplicate clusters:")
        for row in top_dupes[:5]:
            text = str(row.get("canonical_text", "")).replace("|", "\\|")
            count = int(row.get("count", 0))
            lines.append(f"  - ({count}) {text}")
    lines.append("")
    lines.append("## Source inventory")
    lines.append("")
    lines.append("| Repo | Path | Title | Entries |")
    lines.append("|---|---|---|---:|")
    for row in files_index:
        repo = str(row["repo"]).replace("|", "\\|")
        path = str(row["path"]).replace("|", "\\|")
        title = str(row["title"]).replace("|", "\\|")
        lines.append(f"| {repo} | `{path}` | {title} | {row['entry_count']} |")
    lines.append("")
    lines.append("## Top candidate suggestions (first 30 by priority score)")
    lines.append("")
    lines.append(
        f"Feed threshold currently uses actionability score >= {min_actionability_score}."
    )
    lines.append("")

    def _sort_key(entry: Dict[str, Any]) -> Tuple[int, int, int, str, str, int]:
        risk_order = {"R3": 0, "R2": 1, "R1": 2, "R0": 3}
        score = int(entry.get("actionability", {}).get("score", 0))
        return (
            int(entry.get("priority_rank", 10**9)),
            risk_order.get(entry.get("risk_class", "R1"), 2),
            -score,
            entry.get("repo", ""),
            entry.get("source_path", ""),
            int(entry.get("source_line", 0)),
        )

    feed_candidates = [
        entry
        for entry in suggestions
        if int(entry.get("actionability", {}).get("score", 0))
        >= min_actionability_score
    ]
    shortlist = sorted(feed_candidates, key=_sort_key)[:30]
    if not shortlist:
        shortlist = sorted(suggestions, key=_sort_key)[:30]

    for entry in shortlist:
        lane = entry.get("lane") or "unassigned"
        horizon = entry.get("horizon") or "none"
        score = int(entry.get("actionability", {}).get("score", 0))
        tier = str(entry.get("actionability", {}).get("tier", "low"))
        priority_score = int(entry.get("priority_score", 0))
        priority_rank = int(entry.get("priority_rank", 0))
        dedupe_group_size = int(entry.get("dedupe_group_size", 1))
        lines.append(
            "- "
            f"[{entry['risk_class']}] "
            f"[{entry['repo']}] "
            f"[{lane}] "
            f"[{horizon}] "
            f"[{tier}:{score}] "
            f"[prio:{priority_score}/#{priority_rank}] "
            f"[dup:{dedupe_group_size}] "
            f"{entry['text']} "
            f"(`{entry['source_path']}:{entry['source_line']}`)"
        )
    lines.append("")
    lines.append("## Usage")
    lines.append("")
    lines.append(
        "Run `python scripts/governance/orchestrator_suggestions_sync_sweep.py`"
    )
    lines.append(
        "as needed to refresh this baseline and produce machine-readable feed output."
    )
    lines.append("")
    return "\n".join(lines) + "\n"


def _bootstrap_template(repo_name: str) -> str:
    return (
        "# Suggestions Bin\n\n"
        f"Repository: {repo_name}\n"
        "Status: Active intake\n\n"
        "Use this during roadmap downtime to capture research-backed suggestions.\n\n"
        "Entry format (recommended):\n"
        "- [R1] [H1] [lane=A] <suggestion text>\n"
        "- problem: <what is broken or missing>\n"
        "- impact: <expected value>\n"
        "- dependencies: <optional>\n"
        "- verify: <how to validate>\n"
        "- rollback: <if applicable>\n\n"
        "## Intake\n\n"
    )


def _packet_id(entry: Dict[str, Any], cycle_id: str) -> str:
    repo = str(entry["repo"]).lower()
    short_repo = re.sub(r"[^a-z0-9]+", "-", repo).strip("-")
    suffix = str(entry["suggestion_id"])[:8]
    return f"{cycle_id}-{short_repo}-{suffix}"


def _build_machine_feed(
    *,
    generated_utc: str,
    cycle_id: str,
    suggestions: List[Dict[str, Any]],
    min_actionability_score: int,
) -> Dict[str, Any]:
    candidates: List[Dict[str, Any]] = []
    for entry in suggestions:
        actionability = entry.get("actionability", {})
        score = int(actionability.get("score", 0))
        if score < min_actionability_score:
            continue
        candidates.append(entry)

    candidates.sort(
        key=lambda row: (
            int(row.get("priority_rank", 10**9)),
            -int(row.get("priority_score", 0)),
            str(row.get("repo", "")).lower(),
            str(row.get("source_path", "")).lower(),
            int(row.get("source_line", 0)),
        )
    )

    packets: List[Dict[str, Any]] = []
    for entry in candidates:
        actionability = entry.get("actionability", {})
        score = int(actionability.get("score", 0))
        packet_id = _packet_id(entry, cycle_id)
        feed_version = "1.0.0"
        idem_seed = f"{cycle_id}:{packet_id}:{feed_version}"
        idempotency_key = hashlib.sha256(idem_seed.encode("utf-8")).hexdigest()[:20]
        lane = entry.get("lane") or "unassigned"
        packets.append(
            {
                "packet_id": packet_id,
                "cycle_id": cycle_id,
                "feed_version": feed_version,
                "idempotency_key": idempotency_key,
                "repo": entry["repo"],
                "repo_scope": [entry["repo"]],
                "paths_in_scope": [entry["source_path"]],
                "lane": lane,
                "risk_class": entry.get("risk_class", "R1"),
                "approval_level": (
                    "change_board"
                    if entry.get("risk_class") in {"R2", "R3"}
                    else "maintainer"
                ),
                "dependencies": [],
                "verify_commands": [],
                "title": entry["text"][:120],
                "description": entry["text"],
                "actionability": {
                    "score": score,
                    "tier": actionability.get("tier", "low"),
                    "reference_heavy": bool(
                        actionability.get("reference_heavy", False)
                    ),
                },
                "priority": {
                    "score": int(entry.get("priority_score", 0)),
                    "rank": int(entry.get("priority_rank", 0)),
                    "dedupe_key": str(entry.get("dedupe_key", "")),
                    "dedupe_group_size": int(entry.get("dedupe_group_size", 1)),
                    "dedupe_group_index": int(entry.get("dedupe_group_index", 1)),
                    "dedupe_canonical_id": str(entry.get("dedupe_canonical_id", "")),
                },
                "fields": entry.get("fields", {}),
                "source": {
                    "path": entry["source_path"],
                    "line": entry["source_line"],
                    "suggestion_id": entry["suggestion_id"],
                    "section": entry["section"],
                    "priority": entry["priority"],
                    "horizon": entry.get("horizon"),
                },
            }
        )

    return {
        "schemaName": "MasterSuggestionsFeed",
        "schemaVersion": "1.0.0",
        "schema_name": "MasterSuggestionsFeed",
        "schema_version": "1.0.0",
        "generated_utc": generated_utc,
        "cycle_id": cycle_id,
        "min_actionability_score": min_actionability_score,
        "packet_count": len(packets),
        "packets": packets,
    }


def run(args: argparse.Namespace) -> int:
    aas_root = Path(args.aas_root).resolve()
    workspace_root = Path(args.workspace_root).resolve()
    generated_utc = _now_utc()
    cycle_id = args.cycle_id or datetime.now(timezone.utc).strftime("C%Y%m%d")

    if args.current_repo_only:
        targets = [aas_root]
    else:
        targets = _target_repos(aas_root=aas_root, workspace_root=workspace_root)

    suggestions: List[Dict[str, Any]] = []
    files_index: List[Dict[str, Any]] = []
    bootstrap_created: List[str] = []

    for repo_root in targets:
        docs = _discover_suggestion_docs(
            repo_root, fast_scan=bool(args.current_repo_only)
        )
        docs = [
            path for path in docs if _owning_repo_for_path(path, targets) == repo_root
        ]
        if not docs and args.bootstrap_missing:
            bootstrap_path = (repo_root / PREFERRED_BOOTSTRAP_PATH).resolve()
            if args.dry_run:
                bootstrap_created.append(str(bootstrap_path))
                continue
            else:
                bootstrap_path.parent.mkdir(parents=True, exist_ok=True)
                bootstrap_path.write_text(
                    _bootstrap_template(repo_root.name), encoding="utf-8"
                )
                docs = [bootstrap_path]
                bootstrap_created.append(str(bootstrap_path))

        for doc in docs:
            entries, title = _extract_suggestions_from_file(
                repo_name=repo_root.name,
                workspace_root=workspace_root,
                file_path=doc,
            )
            suggestions.extend(entries)
            try:
                rel = doc.relative_to(workspace_root)
            except ValueError:
                rel = doc
            files_index.append(
                {
                    "repo": repo_root.name,
                    "path": str(rel).replace("\\", "/"),
                    "title": title,
                    "entry_count": len(entries),
                }
            )

    files_index.sort(key=lambda row: (row["repo"].lower(), row["path"].lower()))
    suggestions.sort(
        key=lambda row: (
            str(row["repo"]).lower(),
            str(row["source_path"]).lower(),
            int(row["source_line"]),
        )
    )

    dedupe_summary = _annotate_priority_and_dedupe(suggestions)

    markdown = _build_sync_markdown(
        generated_utc=generated_utc,
        workspace_root=workspace_root,
        files_index=files_index,
        suggestions=suggestions,
        min_actionability_score=max(0, int(args.feed_min_actionability_score)),
        dedupe_summary=dedupe_summary,
    )
    machine_feed = _build_machine_feed(
        generated_utc=generated_utc,
        cycle_id=cycle_id,
        suggestions=suggestions,
        min_actionability_score=max(0, int(args.feed_min_actionability_score)),
    )

    master_output = (aas_root / Path(args.output_rel)).resolve()
    feed_output = (aas_root / Path(args.feed_output_json)).resolve()
    report_output = (aas_root / Path(args.report_json)).resolve()

    distribution_writes: List[Dict[str, str]] = []
    for repo_root in targets:
        destination = _distribution_path(
            repo_root, args.distribution_filename
        ).resolve()
        distribution_writes.append(
            {
                "repo": repo_root.name,
                "destination": str(destination),
            }
        )

    if not args.dry_run:
        master_output.parent.mkdir(parents=True, exist_ok=True)
        master_output.write_text(markdown, encoding="utf-8")

        for row in distribution_writes:
            destination = Path(row["destination"])
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(markdown, encoding="utf-8")

        feed_output.parent.mkdir(parents=True, exist_ok=True)
        feed_output.write_text(
            json.dumps(machine_feed, indent=2) + "\n", encoding="utf-8"
        )

    report = {
        "schema_version": 1,
        "generated_utc": generated_utc,
        "cycle_id": cycle_id,
        "workspace_root": str(workspace_root),
        "aas_root": str(aas_root),
        "target_repo_count": len(targets),
        "suggestion_doc_count": len(files_index),
        "suggestion_entry_count": len(suggestions),
        "feed_packet_count": int(machine_feed.get("packet_count", 0)),
        "feed_min_actionability_score": int(
            machine_feed.get("min_actionability_score", 0)
        ),
        "duplicate_group_count": int(dedupe_summary.get("duplicate_group_count", 0)),
        "duplicate_entry_count": int(dedupe_summary.get("duplicate_entry_count", 0)),
        "top_duplicate_groups": dedupe_summary.get("top_duplicate_groups", []),
        "files_index": files_index,
        "master_output": str(master_output),
        "feed_output": str(feed_output),
        "distribution_targets": distribution_writes,
        "bootstrap_created": bootstrap_created,
        "dry_run": bool(args.dry_run),
    }

    if not args.dry_run:
        report_output.parent.mkdir(parents=True, exist_ok=True)
        report_output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(f"[ok] target repos: {len(targets)}")
    print(f"[ok] suggestion docs discovered: {len(files_index)}")
    print(f"[ok] suggestion entries extracted: {len(suggestions)}")
    print(
        f"[ok] suggestion packets emitted: {int(machine_feed.get('packet_count', 0))}"
    )
    print(f"[ok] master output: {master_output}")
    print(f"[ok] machine feed output: {feed_output}")
    if bootstrap_created:
        print(f"[ok] bootstrap files created: {len(bootstrap_created)}")
    if args.dry_run:
        print("[ok] dry-run mode: no files written")
    else:
        print(f"[ok] report: {report_output}")
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Run suggestions-bin synchronization sweep, generate a master human summary, "
            "and emit a machine feed for delegation planning."
        )
    )
    parser.add_argument(
        "--aas-root",
        default=str(Path(__file__).resolve().parents[2]),
        help="Path to AaroneousAutomationSuite repo root.",
    )
    parser.add_argument(
        "--workspace-root",
        default=str(Path(__file__).resolve().parents[3]),
        help="Path to workspace root (default: parent of AAS root).",
    )
    parser.add_argument(
        "--output-rel",
        default="docs/planning/MASTER_SUGGESTIONS_SYNC_2026-02-15.md",
        help="Master suggestions markdown output path relative to AAS root.",
    )
    parser.add_argument(
        "--distribution-filename",
        default=SYNC_FILENAME,
        help="Filename to distribute into each target repo (docs/<filename> or root).",
    )
    parser.add_argument(
        "--feed-output-json",
        default="artifacts/handoff/MASTER_SUGGESTIONS_FEED.json",
        help="Machine feed JSON output path relative to AAS root.",
    )
    parser.add_argument(
        "--report-json",
        default="artifacts/diagnostics/suggestions_sync_sweep_report.json",
        help="Diagnostics report JSON path relative to AAS root.",
    )
    parser.add_argument(
        "--cycle-id",
        default="",
        help="Cycle identifier for emitted machine feed (default: UTC date-based CYYYYMMDD).",
    )
    parser.add_argument(
        "--feed-min-actionability-score",
        type=int,
        default=4,
        help=(
            "Minimum actionability score required for suggestion-to-packet conversion "
            "in machine feed output."
        ),
    )
    parser.add_argument(
        "--bootstrap-missing",
        action="store_true",
        help="Create docs/research/SUGGESTIONS_BIN.md in repos missing suggestion bins.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run discovery and extraction without writing files.",
    )
    parser.add_argument(
        "--current-repo-only",
        action="store_true",
        help="Limit sweep scope to the current AAS repo root only.",
    )
    return parser.parse_args()


def main() -> int:
    return run(parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
