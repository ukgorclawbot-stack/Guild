#!/usr/bin/env python3
"""Run hub-layer Merlin binding live-proof checks and emit a JSON artifact."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.integrations.merlin_client import MerlinClient  # noqa: E402


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _select_hub_python_command(
    *,
    repo_root: Path,
    override_executable: str | None,
) -> str:
    if override_executable:
        return override_executable

    candidates = [
        repo_root / ".venv_wsl" / "bin" / "python",
        repo_root / ".venv" / "bin" / "python",
        repo_root / ".venv_wsl" / "Scripts" / "python.exe",
        repo_root / ".venv" / "Scripts" / "python.exe",
    ]
    for candidate in candidates:
        try:
            if candidate.exists():
                return str(candidate)
        except OSError:
            continue
    return sys.executable


def _run_command(*, repo_root: Path, args: list[str]) -> dict[str, Any]:
    completed = subprocess.run(
        args,
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        check=False,
    )
    return {
        "cmd": " ".join(args),
        "exit_code": int(completed.returncode),
        "stdout": completed.stdout.strip(),
        "stderr": completed.stderr.strip(),
    }


def _wait_for_health(
    *,
    base_url: str,
    timeout_seconds: int,
    poll_milliseconds: int,
) -> tuple[bool, int | None]:
    deadline = time.time() + max(1, int(timeout_seconds))
    latest_status: int | None = None
    while time.time() < deadline:
        try:
            response = requests.get(f"{base_url}/health", timeout=3)
            latest_status = response.status_code
            if response.status_code == 200:
                return True, response.status_code
        except requests.RequestException:
            pass
        time.sleep(max(0.05, int(poll_milliseconds) / 1000.0))
    return False, latest_status


def _operation_error_code(result: dict[str, Any]) -> str | None:
    data = result.get("data")
    if not isinstance(data, dict):
        return None
    payload = data.get("payload")
    if not isinstance(payload, dict):
        return None
    error = payload.get("error")
    if not isinstance(error, dict):
        return None
    code = error.get("code")
    if isinstance(code, str) and code.strip():
        return code.strip()
    return None


def _extract_session_id(result: dict[str, Any]) -> str | None:
    data = result.get("data")
    if not isinstance(data, dict):
        return None
    payload = data.get("payload")
    if not isinstance(payload, dict):
        return None
    session = payload.get("session")
    if not isinstance(session, dict):
        return None
    session_id = session.get("session_id")
    if isinstance(session_id, str) and session_id.strip():
        return session_id.strip()
    return None


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run hub Merlin binding live-proof checks and emit an artifact.",
    )
    parser.add_argument(
        "--repo-root",
        default=str(REPO_ROOT),
        help="Repository root containing hub.py (default: script parent repo root).",
    )
    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:8000",
        help="Merlin base URL for hub-layer checks.",
    )
    parser.add_argument(
        "--api-key",
        default="merlin-secret-key",
        help="Merlin API key for operation calls.",
    )
    parser.add_argument(
        "--artifact",
        default="artifacts/diagnostics/hub_merlin_binding_live_proof_latest.json",
        help="Output artifact path (absolute or repo-root relative).",
    )
    parser.add_argument(
        "--objective",
        default="hub binding live proof refresh",
        help="Objective text for session create.",
    )
    parser.add_argument(
        "--signal-source",
        default="hub_binding_live_proof",
        help="Signal source string.",
    )
    parser.add_argument(
        "--signal-claim",
        default="create_signal_brief_path_verified",
        help="Signal claim string.",
    )
    parser.add_argument(
        "--signal-confidence",
        type=float,
        default=0.81,
        help="Signal confidence float.",
    )
    parser.add_argument(
        "--invalid-session-id",
        default="../bad",
        help="Session ID used to validate expected failure mapping.",
    )
    parser.add_argument(
        "--health-timeout-seconds",
        type=int,
        default=15,
        help="How long to wait for /health after hub start.",
    )
    parser.add_argument(
        "--health-poll-milliseconds",
        type=int,
        default=300,
        help="Polling interval while waiting for /health.",
    )
    parser.add_argument(
        "--hub-python-exe",
        default="",
        help="Optional explicit Python executable for hub.py commands.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    repo_root = Path(args.repo_root).resolve()
    artifact_path = Path(args.artifact)
    if not artifact_path.is_absolute():
        artifact_path = repo_root / artifact_path

    hub_python = _select_hub_python_command(
        repo_root=repo_root,
        override_executable=(args.hub_python_exe.strip() or None),
    )

    commands: list[dict[str, Any]] = []
    health_ok = False
    health_status: int | None = None
    gate: dict[str, Any] = {}
    create: dict[str, Any] = {}
    signal: dict[str, Any] = {}
    brief: dict[str, Any] = {}
    bad: dict[str, Any] = {}
    bad_fallback: dict[str, Any] | None = None

    try:
        start_cmd = _run_command(
            repo_root=repo_root,
            args=[hub_python, "hub.py", "merlin", "start"],
        )
        commands.append(start_cmd)

        health_ok, health_status = _wait_for_health(
            base_url=args.base_url,
            timeout_seconds=int(args.health_timeout_seconds),
            poll_milliseconds=int(args.health_poll_milliseconds),
        )

        status_cmd = _run_command(
            repo_root=repo_root,
            args=[hub_python, "hub.py", "merlin", "status"],
        )
        commands.append(status_cmd)

        client = MerlinClient(base_url=args.base_url, api_key=args.api_key)
        gate = client.research_manager_capability_gate(refresh=True)
        create = client.create_research_session(objective=args.objective)
        session_id = _extract_session_id(create)
        if session_id:
            signal = client.add_research_signal(
                session_id=session_id,
                source=args.signal_source,
                claim=args.signal_claim,
                confidence=float(args.signal_confidence),
            )
            brief = client.get_research_brief(session_id=session_id)
        else:
            signal = {"success": False, "flow": {"path": "session_create_failed"}}
            brief = {"success": False, "flow": {"path": "session_create_failed"}}

        bad = client.get_research_session(session_id=args.invalid_session_id)
        bad_fallback = client.map_research_manager_fallback(
            {
                "success": bool(bad.get("success")),
                "data": bad.get("data"),
                "error": bad.get("error"),
            }
        )
    finally:
        stop_cmd = _run_command(
            repo_root=repo_root,
            args=[hub_python, "hub.py", "merlin", "stop"],
        )
        commands.append(stop_cmd)

    checks = {
        "health_after_hub_start": {
            "ok": bool(health_ok),
            "status_code": health_status,
        },
        "capability_gate": gate,
        "success_flow": {
            "sequence": "create->signal->brief",
            "create_success": bool(create.get("success")),
            "create_flow_path": (create.get("flow") or {}).get("path"),
            "signal_success": bool(signal.get("success")),
            "signal_flow_path": (signal.get("flow") or {}).get("path"),
            "brief_success": bool(brief.get("success")),
            "brief_flow_path": (brief.get("flow") or {}).get("path"),
            "session_id": _extract_session_id(create),
        },
        "expected_failure_invalid_session": {
            "operation_success": bool(bad.get("success")),
            "flow_path": (bad.get("flow") or {}).get("path"),
            "error_code": _operation_error_code(bad),
            "fallback_code": (bad_fallback or {}).get("code"),
        },
    }

    result = {
        "schema_version": "aas.hub_merlin.binding.live_proof.v1",
        "generated_at_utc": _utc_now_iso(),
        "base_url": args.base_url,
        "commands": commands,
        "checks": checks,
    }
    artifact_path.parent.mkdir(parents=True, exist_ok=True)
    artifact_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    pass_conditions = [
        bool(checks["health_after_hub_start"]["ok"]),
        bool((checks["capability_gate"] or {}).get("enabled")),
        bool((checks["success_flow"] or {}).get("create_success")),
        bool((checks["success_flow"] or {}).get("signal_success")),
        bool((checks["success_flow"] or {}).get("brief_success")),
        str((checks["success_flow"] or {}).get("create_flow_path", ""))
        == "research_manager_operations",
        str((checks["expected_failure_invalid_session"] or {}).get("flow_path", ""))
        == "research_manager_operations_error",
        str((checks["expected_failure_invalid_session"] or {}).get("error_code", ""))
        == "VALIDATION_ERROR",
        str((checks["expected_failure_invalid_session"] or {}).get("fallback_code", ""))
        == "VALIDATION_ERROR",
    ]

    try:
        print(artifact_path.relative_to(repo_root).as_posix())
    except Exception:
        print(str(artifact_path))

    return 0 if all(pass_conditions) else 1


if __name__ == "__main__":
    raise SystemExit(main())
