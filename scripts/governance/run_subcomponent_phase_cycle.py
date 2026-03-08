#!/usr/bin/env python3
"""Run sequential phase cycle checks across AAS subcomponents."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


RUN_TIMEOUT_SECONDS: float | None = None


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _run(args: list[str], *, cwd: Path) -> subprocess.CompletedProcess[str]:
    kwargs: dict[str, Any] = {
        "cwd": str(cwd),
        "text": True,
        "capture_output": True,
        "check": False,
    }
    if RUN_TIMEOUT_SECONDS is not None and RUN_TIMEOUT_SECONDS > 0:
        kwargs["timeout"] = RUN_TIMEOUT_SECONDS
    try:
        return subprocess.run(args, **kwargs)
    except subprocess.TimeoutExpired as exc:
        stdout = exc.stdout if isinstance(exc.stdout, str) else ""
        stderr = exc.stderr if isinstance(exc.stderr, str) else ""
        timeout_detail = (
            f"command timed out after {exc.timeout} seconds: {' '.join(args)}"
        )
        merged_stderr = f"{stderr}\n{timeout_detail}".strip()
        return subprocess.CompletedProcess(
            args=args,
            returncode=124,
            stdout=stdout,
            stderr=merged_stderr,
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
    def _is_runnable(path: Path) -> bool:
        try:
            proc = subprocess.run(
                [str(path), "--version"],
                capture_output=True,
                text=True,
                check=False,
            )
        except OSError:
            return False
        return proc.returncode == 0

    candidates = [
        component_root / ".venv" / "bin" / "python",
        component_root / ".venv" / "Scripts" / "python.exe",
        component_root / ".venv_wsl" / "bin" / "python",
        component_root / ".venv_win" / "Scripts" / "python.exe",
    ]
    for candidate in candidates:
        if candidate.exists() and _is_runnable(candidate):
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
    bullet_re = re.compile(r"^\s*(?:[-*]\s+|\d+\.\s+)(.+)$")
    for line in lines[anchor + 1 :]:
        if line.strip().startswith("#"):
            break
        match = bullet_re.match(line)
        if match:
            items.append(match.group(1).strip())
        if len(items) >= limit:
            break
    return items


def _normalize_risk_lines(
    risk_lines: list[str],
    *,
    python_alias_available: bool,
    merlin_runtime_available: bool,
) -> list[str]:
    normalized: list[str] = []
    for line in risk_lines:
        lowered = line.lower()
        if python_alias_available and "python binary is unavailable" in lowered:
            continue
        if (
            python_alias_available
            and "local verification requires `python3`" in lowered
        ):
            continue
        if merlin_runtime_available and (
            "localhost:8001" in lowered
            or "capabilities endpoint" in lowered
            or "merlin is unreachable" in lowered
        ):
            if any(
                token in lowered
                for token in ("unavailable", "unreachable", "offline", "failed")
            ):
                continue
        normalized.append(line)
    return normalized


def _command_record(
    name: str, command: str, proc: subprocess.CompletedProcess[str]
) -> dict[str, Any]:
    stdout_tail = (proc.stdout or "")[-200:]
    stderr_tail = (proc.stderr or "")[-200:]
    failure_class = "none"
    if proc.returncode != 0:
        failure_class = "command_failed"
        combined = (proc.stdout or "") + (proc.stderr or "")
        if proc.returncode == 124 and "timed out" in combined.lower():
            failure_class = "timeout"
        if "ModuleNotFoundError" in combined:
            failure_class = "missing_dependency"
        if "not found" in combined.lower() or "not recognized" in combined.lower():
            failure_class = "missing_tooling"
        if "pytest" in command and ("FAILED" in combined or "failed in" in combined):
            failure_class = "test_failure"

    return {
        "name": name,
        "command": command,
        "exit_code": proc.returncode,
        "ok": proc.returncode == 0,
        "failure_class": failure_class,
        "stdout_tail": stdout_tail,
        "stderr_tail": stderr_tail,
    }


def _load_merlin_live_runtime_proof_metadata(repo_root: Path) -> dict[str, Any]:
    path = (
        repo_root
        / "artifacts"
        / "diagnostics"
        / "merlin_live_runtime_proof_latest.json"
    )
    if not path.exists():
        return {"artifact": str(path), "generated_at_utc": None}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return {"artifact": str(path), "generated_at_utc": data.get("generated_at_utc")}
    except (json.JSONDecodeError, OSError):
        return {"artifact": str(path), "generated_at_utc": None}


def _derive_merlin_runtime_context(
    *,
    root_status: dict[str, Any] | None,
    run_live_merlin_probe: bool,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    ctx = {
        "available": False,
        "merlin_runtime_available": False,
        "availability_basis": "probe_disabled",
        "reason": "disabled",
        "exit_code": None,
        "failure_class": None,
        "artifact": (metadata or {}).get("artifact"),
        "generated_at_utc": (metadata or {}).get("generated_at_utc"),
    }
    if not run_live_merlin_probe:
        return ctx

    ctx["availability_basis"] = "live_probe"
    if not root_status:
        ctx["reason"] = "root_status_missing"
        return ctx

    probe = next(
        (
            c
            for c in root_status.get("checks", [])
            if c["name"] == "merlin_live_runtime_proof"
        ),
        None,
    )
    if not probe:
        ctx["reason"] = "probe_check_missing"
        return ctx

    ctx["exit_code"] = probe.get("exit_code")
    ctx["failure_class"] = probe.get("failure_class")

    if probe.get("ok"):
        ctx["available"] = True
        ctx["merlin_runtime_available"] = True
        ctx["reason"] = "ok"
    else:
        ctx["reason"] = "probe_failed"

    return ctx


def _build_component_status(
    repo_root: Path,
    component: dict[str, Any],
    *,
    run_merlin_tests: bool,
    run_consumer_smoke: bool,
    run_live_merlin_probe: bool,
    python_alias_available: bool | None = None,
    merlin_runtime_available: bool = False,
) -> dict[str, Any]:
    comp_path = Path(component["path"])
    python_exe = _resolve_component_python(comp_path)
    if python_alias_available is None:
        python_alias_available = (
            subprocess.run(["python", "--version"], capture_output=True).returncode == 0
        )

    branch = _git_read(comp_path, ["rev-parse", "--abbrev-ref", "HEAD"])
    head = _git_read(comp_path, ["rev-parse", "--short", "HEAD"])
    dirty_text = _git_read(comp_path, ["status", "--short"])
    dirty_entries = len([line for line in dirty_text.splitlines() if line.strip()])

    checks: list[dict[str, Any]] = []
    if component["source"] == "root" and run_live_merlin_probe:
        probe_cmd = [
            python_exe,
            "scripts/governance/run_merlin_live_runtime_proof.py",
            "--auto-start",
            "--artifact",
            "artifacts/diagnostics/merlin_live_runtime_proof_latest.json",
        ]
        proc = _run(probe_cmd, cwd=repo_root)
        checks.append(
            _command_record("merlin_live_runtime_proof", " ".join(probe_cmd), proc)
        )

    if (
        run_merlin_tests
        and (comp_path / "tests" / "test_merlin_research_manager.py").exists()
    ):
        test_cmd = [python_exe, "-m", "pytest", "tests/test_merlin_research_manager.py"]
        proc = _run(test_cmd, cwd=comp_path)
        checks.append(_command_record("merlin_tests", " ".join(test_cmd), proc))

    if (
        run_consumer_smoke
        and (comp_path / "tests" / "test_merlin_research_manager_consumer.py").exists()
    ):
        smoke_cmd = [
            python_exe,
            "-m",
            "pytest",
            "tests/test_merlin_research_manager_consumer.py",
        ]
        proc = _run(smoke_cmd, cwd=comp_path)
        checks.append(
            _command_record("merlin_consumer_smoke", " ".join(smoke_cmd), proc)
        )

    status = "PASS"
    if any(not c["ok"] for c in checks):
        status = "BLOCKED"
        if any(c["failure_class"] == "missing_dependency" for c in checks):
            status = "BLOCKED_ENV"

    cp6_doc = _find_cp6_doc(comp_path)
    risk_lines = _risk_lines(cp6_doc) if cp6_doc else []
    risk_lines = _normalize_risk_lines(
        risk_lines,
        python_alias_available=python_alias_available,
        merlin_runtime_available=merlin_runtime_available,
    )

    return {
        "name": component["name"],
        "path": component["path"],
        "source": component["source"],
        "git_state": component.get("git_state", " "),
        "branch": branch,
        "head": head,
        "dirty_entries": dirty_entries,
        "cp6_doc": str(cp6_doc.relative_to(comp_path)) if cp6_doc else None,
        "risk_lines": risk_lines,
        "checks": checks,
        "status": status,
        "next_action": "manual_review" if status != "PASS" else "none",
    }


def _write_markdown(
    path: Path,
    *,
    generated_at_utc: str,
    components: list[dict[str, Any]],
    runtime_context: dict[str, Any] | None = None,
) -> None:
    lines = [
        "# AAS Subcomponent Phase Cycle Status",
        "",
        f"- Generated UTC: `{generated_at_utc}`",
    ]
    if runtime_context:
        ctx = runtime_context.get("merlin_live_runtime") or {}
        lines.append(
            "- Merlin Live Runtime Context: "
            "available={available} basis={basis} reason={reason} generated_at_utc={generated_at}".format(
                available=ctx.get("merlin_runtime_available"),
                basis=ctx.get("availability_basis"),
                reason=ctx.get("reason"),
                generated_at=ctx.get("generated_at_utc"),
            )
        )
    lines.extend(
        [
            "",
            "| Component | Status | Dirty | CP6 Doc | Next Action |",
            "| --- | --- | ---: | --- | --- |",
        ]
    )
    for comp in components:
        lines.append(
            f"| {comp['name']} | {comp['status']} | {comp['dirty_entries']} | "
            f"{comp['cp6_doc'] or '-'} | {comp['next_action']} |"
        )

    lines.extend(["", "## Check Details", ""])
    for comp in components:
        if not comp["checks"]:
            continue
        lines.append(f"### `{comp['name']}`")
        for check in comp["checks"]:
            mark = "✅" if check["ok"] else "❌"
            lines.append(f"- {mark} **{check['name']}** (exit={check['exit_code']})")
            if not check["ok"]:
                lines.append(f"  - Failure Class: `{check['failure_class']}`")
                combined = (check["stdout_tail"] + check["stderr_tail"]).strip()
                if combined:
                    excerpt = combined.splitlines()[-1].strip()
                    lines.append(f"  - Failure Excerpt: `{excerpt}`")

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run sequential phase cycle checks.")
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument(
        "--json-out",
        type=Path,
        default=Path(
            "artifacts/diagnostics/subcomponent_phase_cycle_status_latest.json"
        ),
    )
    parser.add_argument(
        "--markdown-out",
        type=Path,
        default=Path("docs/planning/SUBCOMPONENT_PHASE_CYCLE_STATUS_LATEST.md"),
    )
    parser.add_argument("--skip-merlin-tests", action="store_true")
    parser.add_argument("--skip-consumer-smoke", action="store_true")
    parser.add_argument("--run-live-merlin-probe", action="store_true")
    parser.add_argument(
        "--command-timeout-seconds",
        type=float,
        default=300.0,
        help="Per-command timeout for subprocess calls (0 disables internal timeout).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    global RUN_TIMEOUT_SECONDS
    RUN_TIMEOUT_SECONDS = (
        float(args.command_timeout_seconds)
        if float(args.command_timeout_seconds) > 0
        else None
    )

    repo_root = args.repo_root.resolve()
    components = _discover_components(repo_root)

    python_alias_available = (
        subprocess.run(["python", "--version"], capture_output=True).returncode == 0
    )
    metadata = _load_merlin_live_runtime_proof_metadata(repo_root)

    results: list[dict[str, Any]] = []
    merlin_runtime_available = False

    for comp in components:
        res = _build_component_status(
            repo_root,
            comp,
            run_merlin_tests=not args.skip_merlin_tests,
            run_consumer_smoke=not args.skip_consumer_smoke,
            run_live_merlin_probe=args.run_live_merlin_probe,
            python_alias_available=python_alias_available,
            merlin_runtime_available=merlin_runtime_available,
        )
        if comp["source"] == "root" and args.run_live_merlin_probe:
            probe = next(
                (c for c in res["checks"] if c["name"] == "merlin_live_runtime_proof"),
                None,
            )
            if probe and probe["ok"]:
                merlin_runtime_available = True
                metadata = _load_merlin_live_runtime_proof_metadata(repo_root)

        results.append(res)

    runtime_context = {
        "merlin_live_runtime": _derive_merlin_runtime_context(
            root_status=results[0] if results else None,
            run_live_merlin_probe=args.run_live_merlin_probe,
            metadata=metadata,
        )
    }

    generated_at_utc = _utc_now()
    payload = {
        "schema_version": "aas.subcomponent_phase_cycle.v1",
        "generated_at_utc": generated_at_utc,
        "phase_count": 3,
        "options": {
            "skip_merlin_tests": args.skip_merlin_tests,
            "skip_consumer_smoke": args.skip_consumer_smoke,
            "run_live_merlin_probe": args.run_live_merlin_probe,
        },
        "runtime_context": runtime_context,
        "components": results,
    }

    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    args.json_out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    _write_markdown(
        args.markdown_out,
        generated_at_utc=generated_at_utc,
        components=results,
        runtime_context=runtime_context,
    )

    print(f"wrote: {args.json_out}")
    print(f"wrote: {args.markdown_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
