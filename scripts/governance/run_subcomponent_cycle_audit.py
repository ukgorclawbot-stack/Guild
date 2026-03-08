#!/usr/bin/env python3
"""Run a divide-and-conquer unfinished-work cycle across AAS subcomponents."""

from __future__ import annotations

import argparse
import json
import os
import re
import socket
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


RUN_TIMEOUT_SECONDS: float | None = None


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


def _normalize_risk_lines(
    risk_lines: list[str], *, python_alias_available: bool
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
        normalized.append(line)
    return normalized


def _merlin_live_proof_max_age_hours() -> float:
    raw = os.getenv("AAS_MERLIN_LIVE_PROOF_MAX_AGE_HOURS", "6")
    try:
        value = float(raw)
    except ValueError:
        return 6.0
    if value <= 0:
        return 6.0
    return value


def _merlin_capabilities_probe_url() -> str:
    direct = os.getenv("AAS_MERLIN_CAPABILITIES_URL")
    if direct:
        return direct
    direct = os.getenv("CP6_MERLIN_CAPABILITIES_URL")
    if direct:
        return direct
    base = (
        os.getenv("AAS_MERLIN_BASE_URL")
        or os.getenv("CP6_MERLIN_BASE_URL")
        or "http://127.0.0.1:8001"
    )
    return f"{base.rstrip('/')}/merlin/operations/capabilities"


def _merlin_endpoint_probe_timeout_seconds() -> float:
    raw = os.getenv("AAS_MERLIN_ENDPOINT_PROBE_TIMEOUT_SEC", "0.25")
    try:
        value = float(raw)
    except ValueError:
        return 0.25
    if value <= 0:
        return 0.25
    return value


def _probe_merlin_endpoint_now(capabilities_url: str) -> dict[str, Any]:
    checked_at_utc = _utc_now()
    parsed = urlparse(capabilities_url)
    host = parsed.hostname
    if not host:
        return {
            "checked_at_utc": checked_at_utc,
            "reachable_now": False,
            "target": "",
            "error": "url_invalid",
        }
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    target = f"{host}:{port}"
    timeout = _merlin_endpoint_probe_timeout_seconds()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            pass
    except OSError as exc:
        return {
            "checked_at_utc": checked_at_utc,
            "reachable_now": False,
            "target": target,
            "error": exc.__class__.__name__,
        }
    return {
        "checked_at_utc": checked_at_utc,
        "reachable_now": True,
        "target": target,
        "error": "",
    }


def _infer_merlin_runtime_context(repo_root: Path) -> dict[str, Any]:
    artifact = (
        repo_root
        / "artifacts"
        / "diagnostics"
        / "merlin_live_runtime_proof_latest.json"
    )
    max_age_hours = _merlin_live_proof_max_age_hours()
    capabilities_url = _merlin_capabilities_probe_url()
    endpoint_probe = _probe_merlin_endpoint_now(capabilities_url)
    context: dict[str, Any] = {
        "available": False,
        "merlin_runtime_available": False,
        "availability_basis": "fresh_artifact_checks",
        "reason": "",
        "artifact": str(artifact),
        "generated_at_utc": None,
        "max_age_hours": max_age_hours,
        "endpoint_reachable_now": bool(endpoint_probe.get("reachable_now")),
        "endpoint_probe_target": str(endpoint_probe.get("target") or ""),
        "endpoint_probe_error": str(endpoint_probe.get("error") or ""),
        "endpoint_probe_checked_at_utc": str(
            endpoint_probe.get("checked_at_utc") or ""
        ),
    }
    if not artifact.exists():
        context["reason"] = "artifact_missing"
        return context
    try:
        payload = json.loads(artifact.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        context["reason"] = "artifact_invalid"
        return context

    generated_at = payload.get("generated_at_utc")
    if not isinstance(generated_at, str) or not generated_at.strip():
        context["reason"] = "generated_at_missing"
        return context
    context["generated_at_utc"] = generated_at
    try:
        generated_dt = datetime.strptime(generated_at, "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=timezone.utc
        )
    except ValueError:
        context["reason"] = "generated_at_invalid"
        return context

    now_dt = datetime.now(timezone.utc)
    max_age = timedelta(hours=max_age_hours)
    if generated_dt > now_dt + timedelta(minutes=5):
        context["reason"] = "generated_at_in_future"
        return context
    if now_dt - generated_dt > max_age:
        context["reason"] = "artifact_stale"
        return context

    checks = payload.get("checks")
    if not isinstance(checks, dict):
        context["reason"] = "checks_missing"
        return context
    health_ok = bool((checks.get("health") or {}).get("ok"))
    capabilities_ok = (checks.get("capabilities") or {}).get("status_code") == 200
    success_flow = checks.get("success_flow") or {}
    success_flow_ok = (
        success_flow.get("create_http_status") == 200
        and success_flow.get("signal_http_status") == 200
        and success_flow.get("brief_http_status") == 200
    )
    if bool(health_ok and capabilities_ok and success_flow_ok):
        context["available"] = True
        context["merlin_runtime_available"] = True
        context["reason"] = "ok"
    else:
        context["reason"] = "checks_incomplete"
    return context


def _infer_merlin_runtime_available(repo_root: Path) -> bool:
    return bool(
        _infer_merlin_runtime_context(repo_root).get("merlin_runtime_available")
    )


def _latest_cp6_doc(component_root: Path) -> Path | None:
    candidates: list[Path] = []
    docs_root = component_root / "docs" / "research"
    if not docs_root.exists():
        return None
    for p in docs_root.glob("CHIMERA_V2_CP6_*.md"):
        candidates.append(p)
    if not candidates:
        return None
    return sorted(candidates, key=lambda p: p.name, reverse=True)[0]


def _rg_line_count(component_root: Path, pattern: str) -> int:
    scopes = [
        component_root / "docs",
        component_root / "scripts",
        component_root / "tests",
    ]
    existing_scopes = [str(p) for p in scopes if p.exists()]
    if not existing_scopes:
        return 0

    if shutil.which("rg") is None:
        compiled = re.compile(pattern)
        count = 0
        for scope in [Path(p) for p in existing_scopes]:
            for path in scope.rglob("*"):
                if not path.is_file():
                    continue
                try:
                    text = path.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                for line in text.splitlines():
                    if compiled.search(line):
                        count += 1
        return count

    proc = _run(
        ["rg", "-n", "-S", pattern, *existing_scopes],
        cwd=component_root,
    )
    if proc.returncode != 0:
        return 0
    text = (proc.stdout or "").strip()
    if not text:
        return 0
    return len(text.splitlines())


def _collect_component(
    component: ComponentRef,
    *,
    python_alias_available: bool,
    merlin_runtime_available: bool,
    merlin_runtime_basis: str = "",
    merlin_endpoint_reachable_now: bool = False,
) -> dict[str, Any]:
    branch = _git_read(component.path, ["rev-parse", "--abbrev-ref", "HEAD"])
    head = _git_read(component.path, ["rev-parse", "--short", "HEAD"])
    dirty_text = _git_read(component.path, ["status", "--short"])
    dirty_entries = len([line for line in dirty_text.splitlines() if line.strip()])

    cp6_doc = _latest_cp6_doc(component.path)
    risk_lines = _risk_lines_from_doc(cp6_doc, max_lines=4) if cp6_doc else []
    risk_lines = _normalize_risk_lines(
        risk_lines,
        python_alias_available=python_alias_available,
    )
    suppress_offline_risks = merlin_endpoint_reachable_now or merlin_runtime_available
    if suppress_offline_risks:
        filtered: list[str] = []
        for line in risk_lines:
            lowered = line.lower()
            if "localhost:8001" in lowered and any(
                token in lowered
                for token in ("unavailable", "unreachable", "offline", "failed")
            ):
                continue
            if "capabilities endpoint" in lowered and "offline" in lowered:
                continue
            if "merlin is unreachable" in lowered:
                continue
            filtered.append(line)
        risk_lines = filtered
    has_merlin_offline_risk = any(
        (
            "localhost:8001" in line.lower()
            or "capabilities endpoint" in line.lower()
            or "merlin is unreachable" in line.lower()
        )
        and any(
            token in line.lower()
            for token in ("unavailable", "unreachable", "offline", "failed")
        )
        for line in risk_lines
    )
    merlin_runtime_blocked_now = bool(
        has_merlin_offline_risk and not merlin_endpoint_reachable_now
    )

    todo_like_hits = _rg_line_count(component.path, r"\b(?:TODO|FIXME|TBD)\b")
    next_pass_hits = _rg_line_count(component.path, r"RISKS_AND_NEXT_PASS|NEXT_PASS")
    priority_breakdown = {
        "dirty_entries": int(dirty_entries),
        "todo_like_bucket": int(todo_like_hits // 5),
        "next_pass_bucket": int(next_pass_hits // 3),
        "risk_lines_bonus": 10 if risk_lines else 0,
        "runtime_blocked_bonus": 15 if merlin_runtime_blocked_now else 0,
    }
    cycle_priority = sum(int(value) for value in priority_breakdown.values())
    priority_reasons: list[str] = []
    if priority_breakdown["dirty_entries"] > 0:
        priority_reasons.append(f"dirty_entries={priority_breakdown['dirty_entries']}")
    if priority_breakdown["todo_like_bucket"] > 0:
        priority_reasons.append(
            f"todo_like_bucket={priority_breakdown['todo_like_bucket']}"
        )
    if priority_breakdown["next_pass_bucket"] > 0:
        priority_reasons.append(
            f"next_pass_bucket={priority_breakdown['next_pass_bucket']}"
        )
    if priority_breakdown["risk_lines_bonus"] > 0:
        priority_reasons.append("risk_lines_present")
    if priority_breakdown["runtime_blocked_bonus"] > 0:
        priority_reasons.append("runtime_blocked_now")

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
        "merlin_runtime_blocked_now": merlin_runtime_blocked_now,
        "runtime_context": {
            "merlin_runtime_available": bool(merlin_runtime_available),
            "availability_basis": str(merlin_runtime_basis),
            "endpoint_reachable_now": bool(merlin_endpoint_reachable_now),
        },
        "priority_breakdown": priority_breakdown,
        "priority_reasons": priority_reasons,
        "cycle_priority": cycle_priority,
    }


def _build_components(repo_root: Path) -> list[ComponentRef]:
    components = [
        ComponentRef(
            name="AAS",
            path=repo_root,
            source="root",
            git_state=" ",
        )
    ]
    status_out = _git_read(repo_root, ["submodule", "status"])
    components.extend(parse_submodule_status(status_out, repo_root))
    return components


def _write_markdown(
    path: Path,
    *,
    generated_at_utc: str,
    components: list[dict[str, Any]],
    runtime_context: dict[str, Any] | None = None,
) -> None:
    lines: list[str] = [
        "# AAS Subcomponent Divide-and-Conquer Cycle Audit",
        "",
        f"- Generated UTC: `{generated_at_utc}`",
    ]
    if runtime_context:
        lines.append(
            "- Merlin Live Runtime Context: "
            "available={available} basis={basis} endpoint_now={endpoint_now} reason={reason} generated_at_utc={generated_at} max_age_hours={max_age}".format(
                available=runtime_context.get("merlin_runtime_available"),
                basis=runtime_context.get("availability_basis"),
                endpoint_now=runtime_context.get("endpoint_reachable_now"),
                reason=runtime_context.get("reason"),
                generated_at=runtime_context.get("generated_at_utc"),
                max_age=runtime_context.get("max_age_hours"),
            )
        )
    blocked_now = [
        str(item.get("name") or "-")
        for item in components
        if item.get("merlin_runtime_blocked_now")
    ]
    lines.append(
        "- Runtime Blockers Now: count={count} components={components}".format(
            count=len(blocked_now),
            components=", ".join(blocked_now) if blocked_now else "-",
        )
    )
    lines.extend(
        [
            "",
            "| Component | Branch | Head | Dirty | TODO/FIXME/TBD | NEXT_PASS | CP6 Doc |",
            "| --- | --- | --- | ---: | ---: | ---: | --- |",
        ]
    )
    for item in components:
        cp6_doc = item.get("latest_cp6_doc") or "-"
        lines.append(
            f"| {item['name']} | {item['branch']} | {item['head']} | {item['dirty_entries']} | "
            f"{item['todo_like_hits']} | {item['next_pass_hits']} | {cp6_doc} |"
        )

    lines.extend(["", "## Prioritized Queue", ""])
    prioritized = sorted(
        components, key=lambda item: int(item.get("cycle_priority") or 0), reverse=True
    )
    for idx, item in enumerate(prioritized, start=1):
        lines.append(
            f"{idx}. `{item['name']}` priority={item['cycle_priority']} "
            f"(dirty={item['dirty_entries']}, todo_hits={item['todo_like_hits']}, next_pass_hits={item['next_pass_hits']}, runtime_blocked_now={bool(item.get('merlin_runtime_blocked_now'))})"
        )
        risk_lines = item.get("risk_lines") or []
        if risk_lines:
            for risk in risk_lines:
                lines.append(f"    - [RISK] {risk}")

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run a divide-and-conquer unfinished-work cycle across AAS subcomponents."
    )
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument(
        "--json-out",
        type=Path,
        default="artifacts/diagnostics/subcomponent_cycle_audit_latest.json",
        help="JSON status output path.",
    )
    parser.add_argument(
        "--markdown-out",
        type=Path,
        default="docs/planning/SUBCOMPONENT_CYCLE_AUDIT_LATEST.md",
        help="Markdown summary output path.",
    )
    parser.add_argument(
        "--fail-on-runtime-blocked",
        action="store_true",
        help="Return non-zero when any component reports merlin_runtime_blocked_now=true.",
    )
    parser.add_argument(
        "--command-timeout-seconds",
        type=float,
        default=300.0,
        help="Per-command timeout for subprocess calls (0 disables internal timeout).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    global RUN_TIMEOUT_SECONDS
    RUN_TIMEOUT_SECONDS = (
        float(args.command_timeout_seconds)
        if float(args.command_timeout_seconds) > 0
        else None
    )
    repo_root = args.repo_root.resolve()
    json_out = args.json_out
    if not json_out.is_absolute():
        json_out = repo_root / json_out
    markdown_out = args.markdown_out
    if not markdown_out.is_absolute():
        markdown_out = repo_root / markdown_out

    components = _build_components(repo_root)
    python_alias_available = shutil.which("python") is not None
    merlin_runtime_context = _infer_merlin_runtime_context(repo_root)
    merlin_runtime_available = bool(
        merlin_runtime_context.get("merlin_runtime_available")
    )
    merlin_runtime_basis = str(merlin_runtime_context.get("availability_basis") or "")
    merlin_endpoint_reachable_now = bool(
        merlin_runtime_context.get("endpoint_reachable_now")
    )
    component_payloads = [
        _collect_component(
            component,
            python_alias_available=python_alias_available,
            merlin_runtime_available=merlin_runtime_available,
            merlin_runtime_basis=merlin_runtime_basis,
            merlin_endpoint_reachable_now=merlin_endpoint_reachable_now,
        )
        for component in components
    ]
    component_payloads.sort(key=lambda item: item["name"].lower())
    runtime_blocked_components = [
        str(item.get("name") or "-")
        for item in component_payloads
        if item.get("merlin_runtime_blocked_now")
    ]
    runtime_blocked_component_count = len(runtime_blocked_components)

    generated_at_utc = _utc_now()
    payload = {
        "schema_version": "aas.subcomponent_cycle_audit.v1",
        "generated_at_utc": generated_at_utc,
        "repo_root": str(repo_root),
        "component_count": len(component_payloads),
        "runtime_blocked_component_count": runtime_blocked_component_count,
        "runtime_blocked_components": runtime_blocked_components,
        "options": {
            "fail_on_runtime_blocked": bool(args.fail_on_runtime_blocked),
            "command_timeout_seconds": (
                float(args.command_timeout_seconds)
                if float(args.command_timeout_seconds) > 0
                else 0.0
            ),
        },
        "runtime_context": {
            "python_alias_available": python_alias_available,
            "merlin_live_runtime": merlin_runtime_context,
        },
        "components": component_payloads,
        "prioritized_queue": sorted(
            [
                {
                    "name": item["name"],
                    "cycle_priority": item["cycle_priority"],
                    "priority_breakdown": item["priority_breakdown"],
                    "priority_reasons": item["priority_reasons"],
                    "dirty_entries": item["dirty_entries"],
                    "todo_like_hits": item["todo_like_hits"],
                    "next_pass_hits": item["next_pass_hits"],
                    "merlin_runtime_blocked_now": bool(
                        item.get("merlin_runtime_blocked_now")
                    ),
                    "runtime_context": item.get("runtime_context") or {},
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
        runtime_context={
            "python_alias_available": python_alias_available,
            **merlin_runtime_context,
        },
    )

    rel_json = os.path.relpath(json_out, repo_root)
    rel_md = os.path.relpath(markdown_out, repo_root)
    print(rel_json)
    print(rel_md)
    if args.fail_on_runtime_blocked and runtime_blocked_component_count > 0:
        print(
            "runtime blockers detected: {}".format(
                ", ".join(runtime_blocked_components)
            ),
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
