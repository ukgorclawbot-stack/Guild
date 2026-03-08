#!/usr/bin/env python3
"""Run live Merlin runtime proof checks and emit a JSON artifact."""

from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests


REQUIRED_RESEARCH_MANAGER_OPERATIONS = (
    "merlin.research.manager.session.create",
    "merlin.research.manager.sessions.list",
    "merlin.research.manager.session.get",
    "merlin.research.manager.session.signal.add",
    "merlin.research.manager.brief.get",
)


@dataclass
class ManagedProcess:
    process: subprocess.Popen[str]
    log_path: Path
    base_url: str


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _base_url_port(base_url: str) -> int:
    parsed = urlparse(base_url)
    if parsed.port is not None:
        return parsed.port
    if parsed.scheme == "https":
        return 443
    return 80


def _port_open(host: str, port: int) -> bool:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(0.5)
    try:
        return sock.connect_ex((host, port)) == 0
    finally:
        sock.close()


def _health_check(
    base_url: str, timeout_s: float = 5.0
) -> tuple[bool, int | None, dict | None, str | None]:
    try:
        response = requests.get(f"{base_url}/health", timeout=timeout_s)
    except Exception as exc:  # pragma: no cover - network error path
        return False, None, None, str(exc)
    payload: dict | None
    try:
        parsed = response.json()
        payload = parsed if isinstance(parsed, dict) else {"value": parsed}
    except Exception:
        payload = None
    return response.status_code == 200, response.status_code, payload, None


def _build_operation_envelope(
    operation_name: str, payload: dict, idempotency_prefix: str
) -> dict:
    return {
        "schema_name": "AAS.OperationEnvelope",
        "schema_version": "1.0.0",
        "message_id": str(uuid.uuid4()),
        "correlation_id": str(uuid.uuid4()),
        "trace_id": str(uuid.uuid4()),
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "source": {
            "repo": "AaroneousAutomationSuite/Hub",
            "component": "hub_orchestrator",
        },
        "target": {
            "repo": "AaroneousAutomationSuite/Merlin",
            "component": "merlin_api_server",
        },
        "operation": {
            "name": operation_name,
            "version": "1.0.0",
            "timeout_ms": 30000,
            "idempotency_key": f"{idempotency_prefix}-{uuid.uuid4().hex}",
            "expects_ack": True,
            "retry": {"max_attempts": 2},
        },
        "payload": payload,
    }


def _envelope_trace(
    *,
    envelope: dict,
    response_status: int,
    response_payload: dict | None,
) -> dict:
    operation = envelope.get("operation") if isinstance(envelope, dict) else None
    response_operation = (
        response_payload.get("operation")
        if isinstance(response_payload, dict)
        else None
    )
    trace: dict[str, object] = {
        "operation_name": (
            operation.get("name") if isinstance(operation, dict) else None
        ),
        "message_id": envelope.get("message_id")
        if isinstance(envelope, dict)
        else None,
        "correlation_id": (
            envelope.get("correlation_id") if isinstance(envelope, dict) else None
        ),
        "idempotency_key": (
            operation.get("idempotency_key") if isinstance(operation, dict) else None
        ),
        "http_status": int(response_status),
    }
    if isinstance(response_operation, dict):
        trace["response_operation_name"] = response_operation.get("name")
    return trace


def _extract_error_code(operation_response: dict) -> str | None:
    payload = operation_response.get("payload")
    if not isinstance(payload, dict):
        return None
    error = payload.get("error")
    if not isinstance(error, dict):
        return None
    code = error.get("code")
    if isinstance(code, str) and code.strip():
        return code.strip()
    return None


def _build_merlin_launch_command(python_command: list[str]) -> list[str]:
    return [
        *python_command,
        "merlin_api_server.py",
    ]


def _probe_merlin_runtime_python(
    python_command: list[str],
    *,
    merlin_dir: Path,
) -> bool:
    probe = [
        *python_command,
        "-c",
        (
            "import fastapi, uvicorn, jose, passlib; "
            "from enum import StrEnum; "
            "print('ok')"
        ),
    ]
    try:
        completed = subprocess.run(
            probe,
            cwd=str(merlin_dir),
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except OSError:
        return False
    return completed.returncode == 0


def _select_managed_python_command(
    *,
    merlin_dir: Path,
    override_executable: str | None,
) -> list[str]:
    if override_executable:
        return [override_executable]

    candidates: list[list[str]] = []
    repo_root = merlin_dir.parent
    venv_candidates = [
        repo_root / ".venv_wsl" / "bin" / "python",
        repo_root / ".venv" / "bin" / "python",
        repo_root / ".venv_wsl" / "Scripts" / "python.exe",
        repo_root / ".venv" / "Scripts" / "python.exe",
    ]
    for candidate in venv_candidates:
        try:
            if candidate.exists():
                candidates.append([str(candidate)])
        except OSError:
            # Some cross-host paths (e.g. WSL venv entries under Windows) can be inaccessible.
            continue

    if os.name == "nt":
        candidates.extend(
            [
                ["py", "-3.12"],
                ["py", "-3.13"],
                ["py", "-3.14"],
                ["py", "-3.11"],
            ]
        )
    candidates.append([sys.executable])

    seen: set[tuple[str, ...]] = set()
    for candidate in candidates:
        key = tuple(candidate)
        if key in seen:
            continue
        seen.add(key)
        if _probe_merlin_runtime_python(candidate, merlin_dir=merlin_dir):
            return candidate

    return [sys.executable]


def _start_merlin(
    *,
    merlin_dir: Path,
    python_command: list[str],
    base_url: str,
    api_key: str,
    disable_metrics: bool,
    read_only: bool,
    log_path: Path,
) -> ManagedProcess:
    port = _base_url_port(base_url)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_file = log_path.open("a", encoding="utf-8")

    env = os.environ.copy()
    env["MERLIN_API_KEY"] = api_key
    env["MERLIN_API_HOST"] = "0.0.0.0"
    env["MERLIN_API_PORT"] = str(port)
    env["MERLIN_API_RELOAD"] = "0"
    if disable_metrics:
        env["MERLIN_DISABLE_PROMETHEUS_METRICS"] = "1"
    if read_only:
        env["MERLIN_RESEARCH_MANAGER_READ_ONLY"] = "1"

    process = subprocess.Popen(
        _build_merlin_launch_command(python_command),
        cwd=str(merlin_dir),
        env=env,
        stdout=log_file,
        stderr=subprocess.STDOUT,
        text=True,
    )
    return ManagedProcess(process=process, log_path=log_path, base_url=base_url)


def _wait_for_health(
    base_url: str, timeout_s: int
) -> tuple[bool, int | None, dict | None, str | None]:
    deadline = time.time() + timeout_s
    latest: tuple[bool, int | None, dict | None, str | None] = (
        False,
        None,
        None,
        "startup_timeout",
    )
    while time.time() < deadline:
        latest = _health_check(base_url)
        if latest[0]:
            return latest
        time.sleep(1)
    return latest


def _stop_managed_process(managed: ManagedProcess | None) -> None:
    if managed is None:
        return
    if managed.process.poll() is None:
        managed.process.terminate()
        try:
            managed.process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            managed.process.kill()


def _required_research_ops_present(capabilities_response: dict) -> bool:
    rows = capabilities_response.get("capabilities")
    if not isinstance(rows, list):
        return False
    names: set[str] = set()
    for row in rows:
        if isinstance(row, dict):
            name = row.get("name")
            if isinstance(name, str):
                names.add(name)
        elif isinstance(row, str):
            names.add(row)
    return all(required in names for required in REQUIRED_RESEARCH_MANAGER_OPERATIONS)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run live Merlin runtime proof checks."
    )
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--base-url", default="http://localhost:8001")
    parser.add_argument("--api-key", default="merlin-secret-key")
    parser.add_argument(
        "--artifact",
        default="artifacts/diagnostics/merlin_live_runtime_proof_latest.json",
    )
    parser.add_argument(
        "--log-path",
        default="Merlin/artifacts/merlin_server_live_runtime_proof.log",
    )
    parser.add_argument(
        "--auto-start",
        action="store_true",
        help="Start Merlin if /health is not reachable.",
    )
    parser.add_argument(
        "--startup-timeout-seconds",
        type=int,
        default=45,
    )
    parser.add_argument(
        "--disable-metrics-on-start",
        action="store_true",
        help="Set MERLIN_DISABLE_PROMETHEUS_METRICS=1 for managed launches.",
    )
    parser.add_argument(
        "--verify-read-only-branch",
        action="store_true",
        help="Launch temporary read-only Merlin instance and verify RESEARCH_MANAGER_READ_ONLY branch.",
    )
    parser.add_argument(
        "--read-only-port",
        type=int,
        default=8002,
    )
    parser.add_argument(
        "--managed-python-exe",
        default="",
        help="Optional explicit Python executable for managed Merlin launches.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    repo_root = Path(args.repo_root).resolve()
    merlin_dir = repo_root / "Merlin"
    artifact_path = repo_root / args.artifact
    log_path = repo_root / args.log_path

    if not merlin_dir.exists():
        print("[FAIL] Merlin directory not found", file=sys.stderr)
        return 2

    primary_managed: ManagedProcess | None = None
    read_only_managed: ManagedProcess | None = None
    managed_python_command = _select_managed_python_command(
        merlin_dir=merlin_dir,
        override_executable=(args.managed_python_exe.strip() or None),
    )

    health_ok, health_status, health_payload, health_error = _health_check(
        args.base_url
    )
    started_primary = False

    if not health_ok and args.auto_start:
        primary_managed = _start_merlin(
            merlin_dir=merlin_dir,
            python_command=managed_python_command,
            base_url=args.base_url,
            api_key=args.api_key,
            disable_metrics=bool(args.disable_metrics_on_start),
            read_only=False,
            log_path=log_path,
        )
        started_primary = True
        health_ok, health_status, health_payload, health_error = _wait_for_health(
            args.base_url,
            timeout_s=int(args.startup_timeout_seconds),
        )

    result: dict[str, object] = {
        "schema_version": "aas.merlin.live_runtime_proof.v1",
        "generated_at_utc": _utc_now_iso(),
        "base_url": args.base_url,
        "checks": {
            "health": {
                "ok": health_ok,
                "status_code": health_status,
                "payload": health_payload,
                "error": health_error,
            }
        },
        "managed_runtime": {
            "auto_start_requested": bool(args.auto_start),
            "primary_started_by_script": started_primary,
            "primary_log_path": str(log_path.relative_to(repo_root).as_posix()),
            "managed_python_command": managed_python_command,
        },
    }

    if not health_ok:
        artifact_path.parent.mkdir(parents=True, exist_ok=True)
        artifact_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(artifact_path.relative_to(repo_root).as_posix())
        return 1

    cap_response = requests.get(
        f"{args.base_url}/merlin/operations/capabilities",
        headers={"X-Merlin-Key": args.api_key},
        timeout=20,
    )
    cap_payload = cap_response.json()

    result_checks = result["checks"]
    assert isinstance(result_checks, dict)
    result_checks["capabilities"] = {
        "status_code": cap_response.status_code,
        "required_research_operations_present": _required_research_ops_present(
            cap_payload
        ),
        "capability_count": len(cap_payload.get("capabilities", []))
        if isinstance(cap_payload, dict)
        else 0,
    }

    create_envelope = _build_operation_envelope(
        "merlin.research.manager.session.create",
        {
            "objective": "Automated live runtime proof",
            "constraints": ["repo-local-only"],
            "horizon_days": 7,
        },
        "create",
    )
    create_response = requests.post(
        f"{args.base_url}/merlin/operations",
        headers={"X-Merlin-Key": args.api_key, "Content-Type": "application/json"},
        json=create_envelope,
        timeout=20,
    )
    create_payload = create_response.json()
    create_session = (
        create_payload.get("payload") if isinstance(create_payload, dict) else None
    )
    session = (
        create_session.get("session") if isinstance(create_session, dict) else None
    )
    session_id = session.get("session_id") if isinstance(session, dict) else None
    if not isinstance(session_id, str) or not session_id:
        artifact_path.parent.mkdir(parents=True, exist_ok=True)
        result_checks["success_flow"] = {
            "create_http_status": create_response.status_code,
            "error": "missing_session_id",
            "trace": {
                "create": _envelope_trace(
                    envelope=create_envelope,
                    response_status=create_response.status_code,
                    response_payload=create_payload
                    if isinstance(create_payload, dict)
                    else None,
                )
            },
        }
        artifact_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(artifact_path.relative_to(repo_root).as_posix())
        return 1

    signal_envelope = _build_operation_envelope(
        "merlin.research.manager.session.signal.add",
        {
            "session_id": session_id,
            "source": "run_merlin_live_runtime_proof",
            "claim": "Server reached stable runtime state",
            "confidence": 0.95,
            "supports": ["h_runtime_live"],
        },
        "signal",
    )
    signal_response = requests.post(
        f"{args.base_url}/merlin/operations",
        headers={"X-Merlin-Key": args.api_key, "Content-Type": "application/json"},
        json=signal_envelope,
        timeout=20,
    )
    signal_payload = signal_response.json()

    brief_envelope = _build_operation_envelope(
        "merlin.research.manager.brief.get",
        {"session_id": session_id},
        "brief",
    )
    brief_response = requests.post(
        f"{args.base_url}/merlin/operations",
        headers={"X-Merlin-Key": args.api_key, "Content-Type": "application/json"},
        json=brief_envelope,
        timeout=20,
    )
    brief_payload = brief_response.json()

    result_checks["success_flow"] = {
        "sequence": "create->signal->brief",
        "session_id": session_id,
        "create_http_status": create_response.status_code,
        "signal_http_status": signal_response.status_code,
        "brief_http_status": brief_response.status_code,
        "trace": {
            "create": _envelope_trace(
                envelope=create_envelope,
                response_status=create_response.status_code,
                response_payload=create_payload
                if isinstance(create_payload, dict)
                else None,
            ),
            "signal": _envelope_trace(
                envelope=signal_envelope,
                response_status=signal_response.status_code,
                response_payload=signal_payload
                if isinstance(signal_payload, dict)
                else None,
            ),
            "brief": _envelope_trace(
                envelope=brief_envelope,
                response_status=brief_response.status_code,
                response_payload=brief_payload
                if isinstance(brief_payload, dict)
                else None,
            ),
        },
    }

    invalid_envelope = _build_operation_envelope(
        "merlin.research.manager.session.get",
        {"session_id": "../bad"},
        "invalid-session",
    )
    invalid_response = requests.post(
        f"{args.base_url}/merlin/operations",
        headers={"X-Merlin-Key": args.api_key, "Content-Type": "application/json"},
        json=invalid_envelope,
        timeout=20,
    )
    invalid_payload = invalid_response.json()
    invalid_code = _extract_error_code(
        invalid_payload if isinstance(invalid_payload, dict) else {}
    )

    result_checks["expected_failure_invalid_session"] = {
        "http_status": invalid_response.status_code,
        "error_code": invalid_code,
        "trace": _envelope_trace(
            envelope=invalid_envelope,
            response_status=invalid_response.status_code,
            response_payload=invalid_payload
            if isinstance(invalid_payload, dict)
            else None,
        ),
    }

    if args.verify_read_only_branch:
        read_only_url = f"http://localhost:{int(args.read_only_port)}"
        read_only_port_busy = _port_open("127.0.0.1", int(args.read_only_port))
        if read_only_port_busy:
            ro_ok, _, _, _ = _health_check(read_only_url)
            if not ro_ok:
                result_checks["expected_failure_read_only"] = {
                    "error": "read_only_port_in_use_unhealthy",
                    "port": int(args.read_only_port),
                }
            else:
                ro_envelope = _build_operation_envelope(
                    "merlin.research.manager.session.create",
                    {"objective": "Expected read-only block"},
                    "readonly",
                )
                ro_response = requests.post(
                    f"{read_only_url}/merlin/operations",
                    headers={
                        "X-Merlin-Key": args.api_key,
                        "Content-Type": "application/json",
                    },
                    json=ro_envelope,
                    timeout=20,
                )
                ro_payload = ro_response.json()
                result_checks["expected_failure_read_only"] = {
                    "managed": False,
                    "base_url": read_only_url,
                    "http_status": ro_response.status_code,
                    "error_code": _extract_error_code(
                        ro_payload if isinstance(ro_payload, dict) else {}
                    ),
                    "trace": _envelope_trace(
                        envelope=ro_envelope,
                        response_status=ro_response.status_code,
                        response_payload=ro_payload
                        if isinstance(ro_payload, dict)
                        else None,
                    ),
                }
        else:
            read_only_log = (
                repo_root / "Merlin/artifacts/merlin_server_read_only_runtime_proof.log"
            )
            read_only_managed = _start_merlin(
                merlin_dir=merlin_dir,
                python_command=managed_python_command,
                base_url=read_only_url,
                api_key=args.api_key,
                disable_metrics=bool(args.disable_metrics_on_start),
                read_only=True,
                log_path=read_only_log,
            )
            ro_ok, ro_status, _, ro_error = _wait_for_health(
                read_only_url,
                timeout_s=int(args.startup_timeout_seconds),
            )
            if not ro_ok:
                result_checks["expected_failure_read_only"] = {
                    "managed": True,
                    "base_url": read_only_url,
                    "startup_ok": False,
                    "status_code": ro_status,
                    "error": ro_error,
                }
            else:
                ro_envelope = _build_operation_envelope(
                    "merlin.research.manager.session.create",
                    {"objective": "Expected read-only block"},
                    "readonly",
                )
                ro_response = requests.post(
                    f"{read_only_url}/merlin/operations",
                    headers={
                        "X-Merlin-Key": args.api_key,
                        "Content-Type": "application/json",
                    },
                    json=ro_envelope,
                    timeout=20,
                )
                ro_payload = ro_response.json()
                result_checks["expected_failure_read_only"] = {
                    "managed": True,
                    "base_url": read_only_url,
                    "http_status": ro_response.status_code,
                    "error_code": _extract_error_code(
                        ro_payload if isinstance(ro_payload, dict) else {}
                    ),
                    "trace": _envelope_trace(
                        envelope=ro_envelope,
                        response_status=ro_response.status_code,
                        response_payload=ro_payload
                        if isinstance(ro_payload, dict)
                        else None,
                    ),
                }

    artifact_path.parent.mkdir(parents=True, exist_ok=True)
    artifact_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    success_http = result_checks["success_flow"]
    assert isinstance(success_http, dict)
    pass_conditions = [
        bool(result_checks["capabilities"].get("required_research_operations_present")),
        int(success_http.get("create_http_status", 0)) == 200,
        int(success_http.get("signal_http_status", 0)) == 200,
        int(success_http.get("brief_http_status", 0)) == 200,
        int(result_checks["expected_failure_invalid_session"].get("http_status", 0))
        == 422,
        str(result_checks["expected_failure_invalid_session"].get("error_code", ""))
        == "VALIDATION_ERROR",
    ]
    if args.verify_read_only_branch:
        ro = result_checks.get("expected_failure_read_only")
        if isinstance(ro, dict):
            pass_conditions.extend(
                [
                    int(ro.get("http_status", 0)) == 403,
                    str(ro.get("error_code", "")) == "RESEARCH_MANAGER_READ_ONLY",
                ]
            )
        else:
            pass_conditions.append(False)

    print(artifact_path.relative_to(repo_root).as_posix())

    _stop_managed_process(read_only_managed)
    _stop_managed_process(primary_managed)

    return 0 if all(pass_conditions) else 1


if __name__ == "__main__":
    raise SystemExit(main())
