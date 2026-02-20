#!/usr/bin/env python3
"""Run a divide-and-conquer unfinished-work cycle across AAS subcomponents."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ComponentRef:
    name: str
    path: Path
    source: str
    git_state: str


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _run(
    args: list[str],
    *,
    cwd: Path,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        cwd=str(cwd),
        text=True,
        capture_output=True,
        check=False,
    )


def _git_read(cwd: Path, args: list[str]) -> str:
    proc = _run(["git", *args], cwd=cwd)
    if proc.returncode != 0:
        return ""
    return (proc.stdout or "").strip()


def parse_submodule_status(output: str, repo_root: Path) -> list[ComponentRef]:
    refs: list[ComponentRef] = []
    for raw in output.splitlines():
        line = raw.rstrip()
        if not line:
            continue
        state = line[0]
        payload = line[1:].strip()
        parts = payload.split()
        if len(parts) < 2:
            continue
        path = repo_root / parts[1]
        refs.append(
            ComponentRef(
                name=parts[1],
                path=path,
                source="submodule",
                git_state=state,
            )
        )
    return refs


def _risk_lines_from_doc(path: Path, max_lines: int) -> list[str]:
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    anchor = None
    for idx, line in enumerate(lines):
        if "RISKS_AND_NEXT_PASS" in line.upper():
            anchor = idx
            break
    if anchor is None:
        return []

    items: list[str] = []
    bullet_re = re.compile(r"^\s*(?:[-*]\s+|\d+\.\s+)(.+)$")
    for line in lines[anchor + 1 :]:
        stripped = line.strip()
        if stripped.startswith("#"):
            break
        match = bullet_re.match(line)
        if not match:
            continue
        item = match.group(1).strip()
        if not item:
            continue
        items.append(item)
        if len(items) >= max_lines:
            break
    return items


def _latest_cp6_doc(component_root: Path) -> Path | None:
    candidates: list[Path] = []
    docs_root = component_root / "docs" / "research"
    if docs_root.exists():
        candidates.extend(docs_root.glob("CHIMERA_V2_CP6*.md"))
    if not candidates:
        return None
    candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return candidates[0]


def _rg_line_count(component_root: Path, pattern: str) -> int:
    scopes = [component_root / "docs", component_root / "scripts", component_root / "tests"]
    existing_scopes = [str(p) for p in scopes if p.exists()]
    if not existing_scopes:
        return 0
    proc = _run(
        ["rg", "-n", "-S", pattern, *existing_scopes],
        cwd=component_root,
    )
    # ripgrep exits 1 when no matches; that's not an error for this audit.
    if proc.returncode not in (0, 1):
        return 0
    text = (proc.stdout or "").strip()
    if not text:
        return 0
    return len(text.splitlines())


def _collect_component(component: ComponentRef) -> dict[str, Any]:
    branch = _git_read(component.path, ["rev-parse", "--abbrev-ref", "HEAD"])
    head = _git_read(component.path, ["rev-parse", "--short", "HEAD"])
    dirty_text = _git_read(component.path, ["status", "--short"])
    dirty_entries = len([line for line in dirty_text.splitlines() if line.strip()])

    cp6_doc = _latest_cp6_doc(component.path)
    risk_lines = _risk_lines_from_doc(cp6_doc, max_lines=4) if cp6_doc else []
    todo_like_hits = _rg_line_count(component.path, r"\b(?:TODO|FIXME|TBD)\b")
    next_pass_hits = _rg_line_count(component.path, r"RISKS_AND_NEXT_PASS|NEXT_PASS")
    cycle_priority = (
        int(dirty_entries)
        + int(todo_like_hits // 5)
        + int(next_pass_hits // 3)
        + (10 if risk_lines else 0)
    )

    return {
        "name": component.name,
        "path": str(component.path),
        "source": component.source,
        "git_state": component.git_state,
        "branch": branch,
        "head": head,
        "dirty_entries": dirty_entries,
        "todo_like_hits": todo_like_hits,
        "next_pass_hits": next_pass_hits,
        "latest_cp6_doc": str(cp6_doc) if cp6_doc else None,
        "risk_lines": risk_lines,
        "cycle_priority": cycle_priority,
    }


def _build_components(repo_root: Path) -> list[ComponentRef]:
    refs: list[ComponentRef] = [
        ComponentRef(
            name=repo_root.name,
            path=repo_root,
            source="root",
            git_state=" ",
        )
    ]
    submodules = _run(["git", "submodule", "status", "--recursive"], cwd=repo_root)
    refs.extend(parse_submodule_status(submodules.stdout or "", repo_root))
    return refs


def _write_markdown(
    markdown_out: Path,
    *,
    generated_at_utc: str,
    components: list[dict[str, Any]],
) -> None:
    lines: list[str] = [
        "# AAS Subcomponent Divide-and-Conquer Cycle Audit",
        "",
        f"- Generated UTC: `{generated_at_utc}`",
        "",
        "| Component | Branch | Head | Dirty | TODO/FIXME/TBD | NEXT_PASS | CP6 Doc |",
        "| --- | --- | --- | ---: | ---: | ---: | --- |",
    ]
    for item in components:
        cp6_doc = item.get("latest_cp6_doc") or "-"
        lines.append(
            "| {name} | {branch} | {head} | {dirty} | {todo_hits} | {next_hits} | {cp6_doc} |".format(
                name=item.get("name") or "-",
                branch=item.get("branch") or "-",
                head=item.get("head") or "-",
                dirty=item.get("dirty_entries") or 0,
                todo_hits=item.get("todo_like_hits") or 0,
                next_hits=item.get("next_pass_hits") or 0,
                cp6_doc=cp6_doc,
            )
        )

    lines.extend(["", "## Prioritized Queue", ""])
    prioritized = sorted(components, key=lambda item: int(item.get("cycle_priority") or 0), reverse=True)
    for idx, item in enumerate(prioritized, start=1):
        lines.append(
            f"{idx}. `{item['name']}` priority={item['cycle_priority']} "
            f"(dirty={item['dirty_entries']}, todo_hits={item['todo_like_hits']}, next_pass_hits={item['next_pass_hits']})"
        )
        risk_lines = item.get("risk_lines") or []
        if risk_lines:
            for risk in risk_lines:
                lines.append(f"   - {risk}")

    markdown_out.parent.mkdir(parents=True, exist_ok=True)
    markdown_out.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run a sequential unfinished-work cycle audit across AAS subcomponents.",
    )
    parser.add_argument(
        "--repo-root",
        default=".",
        help="Repository root path (AAS parent).",
    )
    parser.add_argument(
        "--json-out",
        default="artifacts/diagnostics/subcomponent_cycle_audit_latest.json",
        help="JSON output path.",
    )
    parser.add_argument(
        "--markdown-out",
        default="docs/planning/SUBCOMPONENT_CYCLE_AUDIT_LATEST.md",
        help="Markdown summary output path.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    repo_root = Path(args.repo_root).resolve()
    json_out = Path(args.json_out)
    if not json_out.is_absolute():
        json_out = repo_root / json_out
    markdown_out = Path(args.markdown_out)
    if not markdown_out.is_absolute():
        markdown_out = repo_root / markdown_out

    components = _build_components(repo_root)
    component_payloads = [_collect_component(component) for component in components]
    component_payloads.sort(key=lambda item: item["name"].lower())

    generated_at_utc = _utc_now()
    payload = {
        "schema_version": "aas.subcomponent_cycle_audit.v1",
        "generated_at_utc": generated_at_utc,
        "repo_root": str(repo_root),
        "component_count": len(component_payloads),
        "components": component_payloads,
        "prioritized_queue": sorted(
            [
                {
                    "name": item["name"],
                    "cycle_priority": item["cycle_priority"],
                    "dirty_entries": item["dirty_entries"],
                    "todo_like_hits": item["todo_like_hits"],
                    "next_pass_hits": item["next_pass_hits"],
                    "risk_lines": item["risk_lines"],
                }
                for item in component_payloads
            ],
            key=lambda item: int(item["cycle_priority"]),
            reverse=True,
        ),
    }

    json_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    _write_markdown(
        markdown_out,
        generated_at_utc=generated_at_utc,
        components=component_payloads,
    )

    rel_json = os.path.relpath(json_out, repo_root)
    rel_md = os.path.relpath(markdown_out, repo_root)
    print(rel_json)
    print(rel_md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

