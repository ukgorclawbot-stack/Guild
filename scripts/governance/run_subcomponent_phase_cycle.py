#!/usr/bin/env python3
"""Run sequential phase cycle checks across AAS subcomponents."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _run(args: list[str], *, cwd: Path) -> subprocess.CompletedProcess[str]:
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


def _discover_components(repo_root: Path) -> list[dict[str, Any]]:
    components: list[dict[str, Any]] = [
        {
            "name": repo_root.name,
            "path": str(repo_root),
            "source": "root",
        }
    ]
    proc = _run(["git", "submodule", "status", "--recursive"], cwd=repo_root)
    for raw in (proc.stdout or "").splitlines():
        line = raw.rstrip()
        if not line:
            continue
        state = line[0]
        parts = line[1:].strip().split()
        if len(parts) < 2:
            continue
        components.append(
            {
                "name": parts[1],
                "path": str(repo_root / parts[1]),
                "source": "submodule",
                "git_state": state,
            }
        )
    return components


def _find_cp6_doc(component_root: Path) -> Path | None:
    docs_root = component_root / "docs" / "research"
    if not docs_root.exists():
        return None
    candidates = list(docs_root.glob("CHIMERA_V2_CP6*.md"))
    if not candidates:
        return None
    candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return candidates[0]


def _resolve_component_python(component_root: Path) -> str:
    candidates = [
        component_root / ".venv" / "bin" / "python",
        component_root / ".venv" / "Scripts" / "python.exe",
        component_root / ".venv_wsl" / "bin" / "python",
        component_root / ".venv_win" / "Scripts" / "python.exe",
    ]
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    return "python3"


def _risk_lines(path: Path, limit: int = 3) -> list[str]:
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
    for line in lines[anchor + 1 :]:
        stripped = line.strip()
        if stripped.startswith("#"):
            break
        if stripped.startswith("- "):
            items.append(stripped[2:].strip())
        elif stripped[:2].isdigit() and ". " in stripped:
            items.append(stripped.split(". ", 1)[1].strip())
        if len(items) >= limit:
            break
    return [item for item in items if item]


def _command_record(name: str, command: str, proc: subprocess.CompletedProcess[str]) -> dict[str, Any]:
    stderr = proc.stderr or ""
    stdout = proc.stdout or ""
    combined = f"{stdout}\n{stderr}"
    failure_class = ""
    if proc.returncode != 0:
        if "No module named" in combined or "ModuleNotFoundError" in combined:
            failure_class = "missing_dependency"
        elif "not found" in combined.lower() or "not recognized" in combined.lower():
            failure_class = "missing_tooling"
        elif "no tests ran" in combined and "FileNotFoundError" in combined:
            failure_class = "pytest_capture_runtime"
        else:
            failure_class = "command_failed"
    return {
        "name": name,
        "command": command,
        "exit_code": int(proc.returncode),
        "ok": proc.returncode == 0,
        "failure_class": failure_class,
        "stdout_tail": stdout[-4000:],
        "stderr_tail": stderr[-4000:],
    }


def _build_component_status(
    repo_root: Path,
    component: dict[str, Any],
    run_merlin_tests: bool,
    run_consumer_smoke: bool,
    run_live_merlin_probe: bool,
) -> dict[str, Any]:
    component_root = Path(component["path"]).resolve()
    name = str(component["name"])
    branch = _git_read(component_root, ["rev-parse", "--abbrev-ref", "HEAD"])
    head = _git_read(component_root, ["rev-parse", "--short", "HEAD"])
    dirty = _git_read(component_root, ["status", "--short"])
    dirty_entries = len([line for line in dirty.splitlines() if line.strip()])

    cp6_doc = _find_cp6_doc(component_root)
    risk_lines = _risk_lines(cp6_doc) if cp6_doc else []

    checks: list[dict[str, Any]] = []
    cp6_ok = cp6_doc is not None
    checks.append(
        {
            "name": "cp6_doc_presence",
            "ok": cp6_ok,
            "detail": str(cp6_doc) if cp6_doc else "missing docs/research/CHIMERA_V2_CP6*.md",
        }
    )
    git_probe_cmd = ["git", "status", "--short"]
    git_probe_proc = _run(git_probe_cmd, cwd=component_root)
    checks.append(
        _command_record(
            "component_git_status_probe",
            " ".join(git_probe_cmd),
            git_probe_proc,
        )
    )

    if name == repo_root.name:
        cmd = [
            "bash",
            "scripts/check_governance_guardrails.sh",
            "--emit-json",
            "artifacts/diagnostics/governance_guardrails_status.json",
        ]
        proc = _run(cmd, cwd=repo_root)
        checks.append(
            _command_record(
                "governance_guardrails",
                " ".join(cmd),
                proc,
            )
        )

    if run_merlin_tests and name.lower() == "merlin":
        target = component_root / "tests" / "test_merlin_research_manager.py"
        if target.exists():
            python_bin = _resolve_component_python(component_root)
            cmd = [
                python_bin,
                "-m",
                "pytest",
                "--capture=no",
                "-q",
                "tests/test_merlin_research_manager.py",
                "tests/test_operation_expected_responses.py",
            ]
            proc = _run(cmd, cwd=component_root)
            checks.append(
                _command_record(
                    "merlin_research_manager_targeted_tests",
                    " ".join(cmd),
                    proc,
                )
            )

    if run_consumer_smoke:
        python_bin = _resolve_component_python(component_root)
        repo_name = name.lower()
        smoke_specs: list[tuple[str, list[str], Path | None]] = []
        if repo_name == repo_root.name.lower():
            smoke_specs.append(
                (
                    "aas_consumer_smoke_tests",
                    [
                        python_bin,
                        "-m",
                        "pytest",
                        "-q",
                        "tests/test_merlin_research_manager_consumer.py",
                    ],
                    component_root / "tests" / "test_merlin_research_manager_consumer.py",
                )
            )
        elif repo_name == "androidapp":
            smoke_specs.append(
                (
                    "androidapp_consumer_reference_probe",
                    [
                        "rg",
                        "-n",
                        "MerlinResearchManagerConsumer",
                        "app/src/main",
                        "app/src/test",
                    ],
                    component_root / "app" / "src" / "main" / "java",
                )
            )
        elif repo_name == "library":
            smoke_specs.append(
                (
                    "library_consumer_script_probe",
                    [
                        python_bin,
                        "scripts/chimera_v2_merlin_research_manager_consumer.py",
                        "--help",
                    ],
                    component_root / "scripts" / "chimera_v2_merlin_research_manager_consumer.py",
                )
            )
        elif repo_name == "maelstrom":
            smoke_specs.append(
                (
                    "maelstrom_consumer_smoke_tests",
                    [
                        python_bin,
                        "-m",
                        "pytest",
                        "-q",
                        "tests/python/test_merlin_research_manager_consumer.py",
                    ],
                    component_root / "tests" / "python" / "test_merlin_research_manager_consumer.py",
                )
            )
        elif repo_name == "myfortress":
            smoke_specs.append(
                (
                    "myfortress_consumer_smoke_tests",
                    [
                        python_bin,
                        "-m",
                        "pytest",
                        "-q",
                        "tests/test_merlin_research_manager_consumer.py",
                    ],
                    component_root / "tests" / "test_merlin_research_manager_consumer.py",
                )
            )
        elif repo_name == "workbench":
            smoke_specs.append(
                (
                    "workbench_consumer_smoke_tests",
                    [
                        python_bin,
                        "-m",
                        "pytest",
                        "-q",
                        "tests/test_merlin_research_manager_consumer.py",
                        "tests/test_merlin_mock_capabilities_server.py",
                    ],
                    component_root / "tests" / "test_merlin_research_manager_consumer.py",
                )
            )
        elif repo_name == "guild":
            smoke_specs.append(
                (
                    "guild_consumer_smoke_tests",
                    [
                        python_bin,
                        "-m",
                        "pytest",
                        "-q",
                        "tests/test_integration_merlin_research_routing.py",
                        "tests/test_developer_interface_merlin_op.py",
                    ],
                    component_root / "tests" / "test_integration_merlin_research_routing.py",
                )
            )

        for check_name, cmd, required_path in smoke_specs:
            if required_path is not None and not required_path.exists():
                checks.append(
                    {
                        "name": check_name,
                        "ok": True,
                        "detail": f"skipped (missing path): {required_path}",
                    }
                )
                continue
            proc = _run(cmd, cwd=component_root)
            checks.append(_command_record(check_name, " ".join(cmd), proc))

    if run_live_merlin_probe and name == repo_root.name:
        python_bin = _resolve_component_python(component_root)
        cmd = [
            python_bin,
            "scripts/governance/run_merlin_live_runtime_proof.py",
            "--base-url",
            "http://127.0.0.1:8001",
            "--api-key",
            "merlin-secret-key",
            "--verify-read-only-branch",
            "--auto-start",
            "--disable-metrics-on-start",
            "--artifact",
            "artifacts/diagnostics/merlin_live_runtime_proof_latest.json",
        ]
        proc = _run(cmd, cwd=component_root)
        checks.append(
            _command_record(
                "merlin_live_runtime_proof",
                " ".join(cmd),
                proc,
            )
        )

    failures = [item for item in checks if item.get("ok") is False]
    blocked = bool(failures)
    blocked_env = blocked and all(item.get("failure_class") == "missing_dependency" for item in failures)
    next_action = "none"
    if not cp6_ok:
        next_action = "add-or-refresh CP6 status artifact in docs/research"
    elif blocked_env:
        next_action = "install repo dependencies in component runtime before targeted tests"
    elif risk_lines:
        next_action = risk_lines[0]
    elif dirty_entries > 0:
        next_action = "review dirty worktree and isolate next safe micro-batch"
    return {
        "name": name,
        "path": str(component_root),
        "source": component.get("source", "unknown"),
        "git_state": component.get("git_state"),
        "branch": branch,
        "head": head,
        "dirty_entries": dirty_entries,
        "cp6_doc": str(cp6_doc) if cp6_doc else None,
        "risk_lines": risk_lines,
        "checks": checks,
        "status": "BLOCKED_ENV" if blocked_env else ("BLOCKED" if blocked else "PASS"),
        "next_action": next_action,
    }


def _write_markdown(path: Path, *, payload: dict[str, Any]) -> None:
    options = payload.get("options", {})
    run_consumer_smoke = bool(
        options.get("run_consumer_smoke") if isinstance(options, dict) else False
    )
    run_live_merlin_probe = bool(
        options.get("run_live_merlin_probe") if isinstance(options, dict) else False
    )
    phase_lines = [
        "1. Phase 1: Inventory and CP6 artifact detection",
        "2. Phase 2: Component-specific checks",
        "3. Phase 3: Next-action queue derivation",
    ]
    if run_consumer_smoke:
        phase_lines.append("4. Phase 4: Consumer-smoke validation wave")
    if run_live_merlin_probe:
        phase_lines.append("5. Phase 5: Live Merlin runtime proof (AAS root)")

    lines: list[str] = [
        "# Subcomponent Phase Cycle Status",
        "",
        f"- Generated UTC: `{payload['generated_at_utc']}`",
        "",
        "## Phase Progress",
        "",
        *phase_lines,
        "",
        "| Component | Status | Dirty | CP6 Doc | Next Action |",
        "| --- | --- | ---: | --- | --- |",
    ]

    for component in payload["components"]:
        cp6_doc = component.get("cp6_doc") or "-"
        lines.append(
            "| {name} | {status} | {dirty} | {cp6_doc} | {next_action} |".format(
                name=component["name"],
                status=component["status"],
                dirty=component["dirty_entries"],
                cp6_doc=cp6_doc,
                next_action=component["next_action"],
            )
        )

    lines.extend(["", "## Command Evidence", ""])
    for component in payload["components"]:
        lines.append(f"### {component['name']}")
        command_records = [item for item in component["checks"] if "command" in item]
        for record in command_records:
            outcome = "PASS" if record.get("ok") else "FAIL"
            lines.append(f"- `{record['command']}`")
            lines.append(f"  - Outcome: {outcome} (exit={record['exit_code']})")
        lines.append("")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run sequential phase checks across AAS subcomponents.",
    )
    parser.add_argument(
        "--repo-root",
        default=".",
        help="AAS parent repository root.",
    )
    parser.add_argument(
        "--json-out",
        default="artifacts/diagnostics/subcomponent_phase_cycle_latest.json",
        help="JSON status path.",
    )
    parser.add_argument(
        "--markdown-out",
        default="docs/planning/SUBCOMPONENT_PHASE_CYCLE_STATUS_LATEST.md",
        help="Markdown status path.",
    )
    parser.add_argument(
        "--skip-merlin-tests",
        action="store_true",
        help="Skip Merlin targeted pytest execution.",
    )
    parser.add_argument(
        "--run-consumer-smoke",
        action="store_true",
        help="Run repo-specific consumer smoke checks for each component.",
    )
    parser.add_argument(
        "--run-live-merlin-probe",
        action="store_true",
        help="Run live Merlin runtime proof check from AAS root component.",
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

    component_refs = _discover_components(repo_root)
    component_statuses = [
        _build_component_status(
            repo_root,
            component,
            run_merlin_tests=not bool(args.skip_merlin_tests),
            run_consumer_smoke=bool(args.run_consumer_smoke),
            run_live_merlin_probe=bool(args.run_live_merlin_probe),
        )
        for component in component_refs
    ]
    component_statuses.sort(key=lambda item: item["name"].lower())

    payload = {
        "schema_version": "aas.subcomponent_phase_cycle.v1",
        "generated_at_utc": _utc_now(),
        "repo_root": str(repo_root),
        "phase_count": (
            3
            + (1 if bool(args.run_consumer_smoke) else 0)
            + (1 if bool(args.run_live_merlin_probe) else 0)
        ),
        "options": {
            "run_merlin_tests": not bool(args.skip_merlin_tests),
            "run_consumer_smoke": bool(args.run_consumer_smoke),
            "run_live_merlin_probe": bool(args.run_live_merlin_probe),
        },
        "components": component_statuses,
        "summary": {
            "component_count": len(component_statuses),
            "pass_count": sum(1 for item in component_statuses if item["status"] == "PASS"),
            "blocked_count": sum(1 for item in component_statuses if item["status"] != "PASS"),
        },
    }

    json_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    _write_markdown(markdown_out, payload=payload)

    print(os.path.relpath(json_out, repo_root))
    print(os.path.relpath(markdown_out, repo_root))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
