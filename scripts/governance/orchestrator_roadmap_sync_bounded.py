#!/usr/bin/env python3
"""Bounded roadmap sweep for AAS, root-only by default."""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path

SYNC_FILENAME = "MASTER_ROADMAP_SYNC.md"
INCLUDE_FRAGMENTS = (
    "roadmap",
    "execution_plan",
    "next_phases_execution_plan",
    "multi_phase_plan",
)
SKIP_FILE_FRAGMENTS = ("master_roadmap_sync",)


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def first_heading(path: Path) -> str:
    for line in read_text(path).splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            return stripped.lstrip("#").strip()
    return path.stem


def candidate_repos(aas_root: Path, include_submodules: bool = False) -> list[Path]:
    if not include_submodules:
        return [aas_root.resolve()]

    names = [
        ".",
        "Library",
        "guild",
        "Merlin",
        "Workbench",
        "AndroidApp",
        "Maelstrom",
        "MyFortress",
    ]
    out: list[Path] = []
    for name in names:
        path = (aas_root / name).resolve() if name != "." else aas_root.resolve()
        if path.exists() and path.is_dir():
            out.append(path)
    return out


def collect_markdown(repo_root: Path) -> list[Path]:
    found: set[Path] = set()

    # Top-level markdown files.
    for p in repo_root.glob("*.md"):
        found.add(p.resolve())

    # Restrict scan to direct docs/*.md plus docs/planning/** for bounded runtime.
    docs_dir = repo_root / "docs"
    if docs_dir.exists() and docs_dir.is_dir():
        for p in docs_dir.glob("*.md"):
            found.add(p.resolve())

    planning_dir = docs_dir / "planning"
    if planning_dir.exists() and planning_dir.is_dir():
        for root, _, files in os.walk(planning_dir, topdown=True, followlinks=False):
            root_path = Path(root)
            for filename in files:
                if filename.lower().endswith(".md"):
                    found.add((root_path / filename).resolve())

    return sorted(found)


def is_roadmap_file(path: Path) -> bool:
    name = path.name.lower()
    if not name.endswith(".md"):
        return False
    if any(fragment in name for fragment in SKIP_FILE_FRAGMENTS):
        return False
    return any(fragment in name for fragment in INCLUDE_FRAGMENTS)


def build_inventory(workspace_root: Path, repos: list[Path]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    seen: set[Path] = set()
    for repo in repos:
        for path in collect_markdown(repo):
            if path in seen:
                continue
            if not is_roadmap_file(path):
                continue
            seen.add(path)
            try:
                rel = path.relative_to(workspace_root)
            except ValueError:
                rel = path
            rows.append(
                {
                    "repo": repo.name,
                    "path": str(rel).replace("\\", "/"),
                    "title": first_heading(path),
                }
            )
    rows.sort(key=lambda row: (row["repo"].lower(), row["path"].lower()))
    return rows


def build_markdown(
    *,
    generated_utc: str,
    workspace_root: Path,
    inventory: list[dict[str, str]],
) -> str:
    repo_count = len({row["repo"] for row in inventory})

    lines: list[str] = []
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
        "- `AaroneousAutomationSuite/docs/planning/WORKSPACE_12_MONTH_PARALLEL_ROADMAP_2026-02-15.md`"
    )
    lines.append(
        "- `AaroneousAutomationSuite/docs/planning/YEAR_ONE_PARALLEL_EXECUTION_PLAN_2026-02-15.md`"
    )
    lines.append("")
    lines.append("## Synchronization policies")
    lines.append("")
    lines.append("1. Ownership non-overlap is mandatory (AAS vs Library vs Guild lanes).")
    lines.append("2. Stable promotion remains single-writer and fail-closed.")
    lines.append("3. Cross-lane merges use evidence-backed gate checks.")
    lines.append("4. Backward compatibility is preserved by default.")
    lines.append("5. Commit origins are limited to Guild/AAS/Library agents or owning submodules.")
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
        "Run `python3 scripts/governance/orchestrator_roadmap_sync_bounded.py` to"
    )
    lines.append("regenerate this bounded sync baseline and distribution outputs.")
    lines.append("")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Build and distribute bounded roadmap sync artifacts.")
    parser.add_argument(
        "--aas-root",
        default=str(Path(__file__).resolve().parents[2]),
        help="AAS repo root path.",
    )
    parser.add_argument(
        "--workspace-root",
        default=str(Path(__file__).resolve().parents[3]),
        help="Workspace root path.",
    )
    parser.add_argument(
        "--output-rel",
        default="docs/planning/MASTER_ROADMAP_SYNC_2026-02-15.md",
        help="Master output path relative to AAS root.",
    )
    parser.add_argument(
        "--report-rel",
        default="artifacts/diagnostics/roadmap_sync_sweep_report.json",
        help="JSON report path relative to AAS root.",
    )
    parser.add_argument(
        "--include-submodules",
        action="store_true",
        help="Include submodule and sibling repos in the sweep (default: root-only).",
    )
    parser.add_argument("--dry-run", action="store_true", help="Do not write files.")
    args = parser.parse_args()

    aas_root = Path(args.aas_root).resolve()
    workspace_root = Path(args.workspace_root).resolve()
    repos = candidate_repos(aas_root, include_submodules=bool(args.include_submodules))
    inventory = build_inventory(workspace_root=workspace_root, repos=repos)
    generated = now_utc()

    markdown = build_markdown(
        generated_utc=generated,
        workspace_root=workspace_root,
        inventory=inventory,
    )

    master_path = (aas_root / args.output_rel).resolve()
    report_path = (aas_root / args.report_rel).resolve()

    distribution_targets: list[dict[str, str]] = []
    for repo in repos:
        docs_dir = repo / "docs"
        destination = (docs_dir / SYNC_FILENAME) if docs_dir.exists() else (repo / SYNC_FILENAME)
        distribution_targets.append(
            {
                "repo": repo.name,
                "destination": str(destination.resolve()),
            }
        )

    if not args.dry_run:
        master_path.parent.mkdir(parents=True, exist_ok=True)
        master_path.write_text(markdown, encoding="utf-8")
        for item in distribution_targets:
            destination = Path(item["destination"])
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(markdown, encoding="utf-8")

        report = {
            "schemaVersion": "1.0.0",
            "generatedUtc": generated,
            "workspaceRoot": str(workspace_root),
            "aasRoot": str(aas_root),
            "repoCount": len(repos),
            "roadmapDocCount": len(inventory),
            "inventory": inventory,
            "masterOutput": str(master_path),
            "distributionTargets": distribution_targets,
            "dryRun": False,
        }
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(f"[ok] repos scanned: {len(repos)}")
    print(f"[ok] roadmap docs discovered: {len(inventory)}")
    print(f"[ok] master output: {master_path}")
    print(f"[ok] distribution targets: {len(distribution_targets)}")
    if args.dry_run:
        print("[ok] dry-run mode: no files written")
    else:
        print(f"[ok] report: {report_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
