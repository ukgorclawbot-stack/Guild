#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Set


SYNC_FILENAME = "MASTER_ROADMAP_SYNC.md"


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _first_heading(path: Path) -> str:
    try:
        for line in _read_text(path).splitlines():
            stripped = line.strip()
            if stripped.startswith("#"):
                return stripped.lstrip("#").strip()
    except OSError:
        pass
    return path.stem


def _parse_gitmodules(repo_root: Path) -> List[Path]:
    gitmodules = repo_root / ".gitmodules"
    if not gitmodules.exists():
        return []
    submodules: List[Path] = []
    for line in _read_text(gitmodules).splitlines():
        stripped = line.strip()
        if not stripped.startswith("path ="):
            continue
        rel = stripped.split("=", 1)[1].strip()
        candidate = (repo_root / rel).resolve()
        if candidate.exists():
            submodules.append(candidate)
    return submodules


def _discover_repo_roots(workspace_root: Path, aas_root: Path) -> List[Path]:
    roots: Set[Path] = {aas_root.resolve()}

    for child in workspace_root.iterdir():
        if not child.is_dir():
            continue
        if child.name.startswith("."):
            continue
        if (child / ".git").exists():
            roots.add(child.resolve())

    for submodule in _parse_gitmodules(aas_root):
        roots.add(submodule.resolve())

    sibling_guild = workspace_root / "Guild"
    if (sibling_guild / ".git").exists():
        roots.add(sibling_guild.resolve())

    return sorted(roots)


def _discover_roadmap_files(repo_root: Path) -> List[Path]:
    include_name_fragments = {
        "roadmap",
        "execution_plan",
        "next_phases_execution_plan",
        "multi_phase_plan",
    }
    skip_file_fragments = {
        "master_roadmap_sync",
    }
    skip_dir_fragments = {
        ".git",
        ".venv-codex",
        ".venv",
        "venv",
        "node_modules",
        "__pycache__",
        "worktrees",
        "artifacts",
        "logs",
        "log",
        "data",
        "temp",
        "tmp",
        "backups",
        "screenshots",
        "dist",
        "build",
        "bin",
        "obj",
        "packages",
        ".gradle",
        ".idea",
        ".vs",
    }
    found: Set[Path] = set()

    # Fast-path scan: only top-level markdown files and docs tree.
    candidates: List[Path] = []
    candidates.extend(sorted(repo_root.glob("*.md")))
    docs_dir = repo_root / "docs"
    if docs_dir.exists() and docs_dir.is_dir():
        candidates.extend(sorted(docs_dir.rglob("*.md")))

    for path in candidates:
        parts_lower = [part.lower() for part in path.parts]
        if any(
            any(fragment in part for fragment in skip_dir_fragments)
            for part in parts_lower
        ):
            continue
        lower = path.name.lower()
        if any(fragment in lower for fragment in skip_file_fragments):
            continue
        if not any(fragment in lower for fragment in include_name_fragments):
            continue
        found.add(path.resolve())
    return sorted(found)


def _build_inventory(
    workspace_root: Path, repo_roots: Iterable[Path]
) -> List[Dict[str, str]]:
    rows: List[Dict[str, str]] = []
    seen: Set[Path] = set()
    for repo_root in sorted(
        repo_roots, key=lambda value: len(value.parts), reverse=True
    ):
        for file_path in _discover_roadmap_files(repo_root):
            if file_path in seen:
                continue
            seen.add(file_path)
            try:
                rel = file_path.relative_to(workspace_root)
            except ValueError:
                rel = file_path
            rows.append(
                {
                    "repo": repo_root.name,
                    "path": str(rel).replace("\\", "/"),
                    "title": _first_heading(file_path),
                }
            )
    rows.sort(key=lambda row: (row["repo"].lower(), row["path"].lower()))
    return rows


def _build_master_markdown(
    *, generated_utc: str, workspace_root: Path, inventory: List[Dict[str, str]]
) -> str:
    repo_count = len({row["repo"] for row in inventory})
    lines: List[str] = []
    lines.append("# Master Roadmap Synchronization Baseline")
    lines.append("")
    lines.append("Status: Active")
    lines.append(f"Generated UTC: {generated_utc}")
    lines.append(f"Workspace root: `{workspace_root}`")
    lines.append("")
    lines.append("## Purpose")
    lines.append("")
    lines.append(
        "This document is the synchronized master roadmap baseline for orchestrator-level"
    )
    lines.append(
        "delegation, lane planning, and long-running parallel execution across AAS, Guild,"
    )
    lines.append("Library, and submodule repos.")
    lines.append("")
    lines.append("## Delegation lanes (orchestrator default)")
    lines.append("")
    lines.append("1. Lifecycle governance and promotion flow")
    lines.append("2. Capability routing and runtime policy")
    lines.append("3. Contract and comm evolution")
    lines.append("4. Memory substrate and policy controls")
    lines.append("5. Mesh discovery and directory")
    lines.append("6. Swarm membership and failover")
    lines.append("7. Reliability, interventions, and observability")
    lines.append("8. Validation, gates, and release readiness")
    lines.append("9. Research-first scaffolding (optional flex lane)")
    lines.append("10. Bounded AutoML/personalization (optional flex lane)")
    lines.append("")
    lines.append("## One-year execution frame")
    lines.append("")
    lines.append("- Q1: governance lock and deterministic lifecycle gating")
    lines.append("- Q2: durable memory substrate and policy hardening")
    lines.append("- Q3: mesh/swarm distributed control-plane completion")
    lines.append("- Q4: research-first and bounded autonomy pilots")
    lines.append("")
    lines.append("Reference plans:")
    lines.append(
        "- `AaroneousAutomationSuite/docs/planning/LONG_TERM_DEVELOPMENT_ROADMAP_2026-02-15.md`"
    )
    lines.append(
        "- `AaroneousAutomationSuite/docs/planning/YEAR_ONE_PARALLEL_EXECUTION_PLAN_2026-02-15.md`"
    )
    lines.append("")
    lines.append("## Synchronization policies")
    lines.append("")
    lines.append(
        "1. Ownership non-overlap is mandatory (AAS vs Library vs Guild lanes)."
    )
    lines.append("2. Stable promotion remains single-writer and fail-closed.")
    lines.append("3. Cross-lane merges use evidence-backed gate checks.")
    lines.append("4. Backward compatibility is preserved by default.")
    lines.append("")
    lines.append("## Sweep inventory")
    lines.append("")
    lines.append(
        f"Reviewed roadmap/planning docs in sweep: **{len(inventory)}** across **{repo_count}** repos."
    )
    lines.append("")
    lines.append("| Repo | Path | Title |")
    lines.append("|---|---|---|")
    for row in inventory:
        repo = row["repo"].replace("|", "\\|")
        path = row["path"].replace("|", "\\|")
        title = row["title"].replace("|", "\\|")
        lines.append(f"| {repo} | `{path}` | {title} |")
    lines.append("")
    lines.append("## Usage")
    lines.append("")
    lines.append(
        "Run `python scripts/governance/orchestrator_roadmap_sync_sweep.py` as needed"
    )
    lines.append(
        "to regenerate this master baseline, refresh inventory, and distribute it"
    )
    lines.append("to the synchronized repo set.")
    lines.append("")
    return "\n".join(lines) + "\n"


def _target_repos_for_distribution(aas_root: Path, workspace_root: Path) -> List[Path]:
    targets: Set[Path] = {aas_root.resolve()}
    for submodule in _parse_gitmodules(aas_root):
        targets.add(submodule.resolve())
    sibling_guild = workspace_root / "Guild"
    if (sibling_guild / ".git").exists():
        targets.add(sibling_guild.resolve())
    return sorted(targets)


def _distribution_path(repo_root: Path, filename: str) -> Path:
    docs_dir = repo_root / "docs"
    if docs_dir.exists() and docs_dir.is_dir():
        return docs_dir / filename
    return repo_root / filename


def run(args: argparse.Namespace) -> int:
    aas_root = Path(args.aas_root).resolve()
    workspace_root = Path(args.workspace_root).resolve()
    generated_utc = _now_utc()

    repo_roots = _discover_repo_roots(workspace_root=workspace_root, aas_root=aas_root)
    inventory = _build_inventory(workspace_root=workspace_root, repo_roots=repo_roots)

    master_markdown = _build_master_markdown(
        generated_utc=generated_utc,
        workspace_root=workspace_root,
        inventory=inventory,
    )

    output_rel = Path(args.output_rel)
    master_output = (aas_root / output_rel).resolve()
    report_output = (aas_root / Path(args.report_json)).resolve()

    targets = _target_repos_for_distribution(
        aas_root=aas_root, workspace_root=workspace_root
    )
    writes: List[Dict[str, str]] = []

    if not args.dry_run:
        master_output.parent.mkdir(parents=True, exist_ok=True)
        master_output.write_text(master_markdown, encoding="utf-8")

    for target in targets:
        destination = _distribution_path(target, args.distribution_filename).resolve()
        writes.append(
            {
                "repo": target.name,
                "destination": str(destination),
            }
        )
        if args.dry_run:
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(master_markdown, encoding="utf-8")

    report = {
        "schema_version": 1,
        "generated_utc": generated_utc,
        "workspace_root": str(workspace_root),
        "aas_root": str(aas_root),
        "repo_count": len(repo_roots),
        "roadmap_doc_count": len(inventory),
        "inventory": inventory,
        "master_output": str(master_output),
        "distribution_targets": writes,
        "dry_run": bool(args.dry_run),
    }

    if not args.dry_run:
        report_output.parent.mkdir(parents=True, exist_ok=True)
        report_output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(f"[ok] discovered repos: {len(repo_roots)}")
    print(f"[ok] roadmap/planning docs reviewed: {len(inventory)}")
    print(f"[ok] master output: {master_output}")
    print(f"[ok] distribution targets: {len(writes)}")
    if args.dry_run:
        print("[ok] dry-run mode: no files written")
    else:
        print(f"[ok] report: {report_output}")
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Run roadmap synchronization sweep across workspace repos, generate a "
            "master roadmap baseline, and distribute it to Guild + submodule repos."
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
        help="Path to workspace root (default: parent of AAS repo).",
    )
    parser.add_argument(
        "--output-rel",
        default="docs/planning/MASTER_ROADMAP_SYNC_2026-02-15.md",
        help="Master roadmap output path relative to AAS root.",
    )
    parser.add_argument(
        "--distribution-filename",
        default=SYNC_FILENAME,
        help="Filename to distribute into each target repo (docs/<filename> or root).",
    )
    parser.add_argument(
        "--report-json",
        default="artifacts/diagnostics/roadmap_sync_sweep_report.json",
        help="JSON report output path relative to AAS root.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run discovery and planning without writing files.",
    )
    return parser.parse_args()


def main() -> int:
    return run(parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
