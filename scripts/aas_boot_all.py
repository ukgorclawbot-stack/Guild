"""Full AAS boot sequence: deps, hub, runtimes, startup tasks, Mission Control."""

from __future__ import annotations

import argparse
import json
import os
import secrets
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path
from typing import Any, Dict, List, Optional


PROJECT_ROOT = Path(__file__).resolve().parent.parent
ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
STARTUP_TASKS_FILE = Path(
    os.getenv("AAS_STARTUP_TASKS_FILE", ARTIFACTS_DIR / "startup_tasks.json")
)
DEPENDENCY_RUNTIME_FILE = ARTIFACTS_DIR / "dependency_runtime.json"
DEPENDENCY_AUDIT_FILE = ARTIFACTS_DIR / "dependency_audit.json"
RUNTIME_ACTIVE = ARTIFACTS_DIR / "runtime_active.json"
RUNTIME_FILE = ARTIFACTS_DIR / "runtime.json"
RUNTIME_REGISTRY = ARTIFACTS_DIR / "runtime_registry.json"


def _http_json(url: str, timeout: float = 3.0) -> Optional[dict]:
    try:
        req = urllib.request.Request(url, method="GET")
        token = os.getenv("AAS_STARTUP_TOKEN") or os.getenv("AAS_API_TOKEN")
        if token:
            req.add_header("X-AAS-Token", token)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read().decode("utf-8")
        return json.loads(data)
    except Exception:
        return None


def _http_post(url: str, payload: Optional[dict] = None, timeout: float = 3.0) -> dict:
    data = json.dumps(payload or {}).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    token = os.getenv("AAS_STARTUP_TOKEN") or os.getenv("AAS_API_TOKEN")
    if token:
        req.add_header("X-AAS-Token", token)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
    return json.loads(raw) if raw else {}


def _ensure_venv() -> Path:
    venv = PROJECT_ROOT / ".venv"
    if venv.exists():
        return venv
    print("[boot] Creating virtual environment (.venv)")
    subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
    return venv


def _resolve_python() -> str:
    venv = _ensure_venv()
    if os.name == "nt":
        candidate = venv / "Scripts" / "python.exe"
    else:
        candidate = venv / "bin" / "python"
    if candidate.exists():
        return str(candidate)
    return sys.executable


def _load_env_lines(env_path: Path) -> list[str]:
    if not env_path.exists():
        return []
    return env_path.read_text(encoding="utf-8").splitlines()


def _has_env_key(lines: list[str], key: str) -> bool:
    prefix = f"{key}="
    export_prefix = f"export {key}="
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith(prefix) or stripped.startswith(export_prefix):
            return True
    return False


def ensure_env_keys(root: Path) -> Dict[str, Any]:
    env_path = root / ".env"
    lines = _load_env_lines(env_path)
    env_map: Dict[str, str] = {}
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("export "):
            stripped = stripped[len("export ") :]
        if "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        env_map[key.strip()] = value.strip().strip('"').strip("'")
    updates = []
    keys_created: list[str] = []

    api_token = env_map.get("AAS_API_TOKEN")
    tokens_raw = env_map.get("AAS_API_TOKENS")
    tokens_value = None
    if tokens_raw:
        try:
            tokens_value = json.loads(tokens_raw)
        except Exception:
            tokens_value = None

    admin_token = None
    startup_token = None
    local_agent_token = None

    if not _has_env_key(lines, "AAS_API_TOKENS") and not tokens_raw:
        admin_token = secrets.token_urlsafe(32)
        startup_token = secrets.token_urlsafe(32)
        local_agent_token = secrets.token_urlsafe(32)

        tokens_payload = [
            {
                "name": "admin",
                "token": admin_token,
                "scopes": ["*"],
            },
            {
                "name": "startup",
                "token": startup_token,
                "scopes": [
                    "startup:run",
                    "merlin:manage",
                    "agents:read",
                    "tasks:write",
                    "approvals:write",
                    "runtime:read",
                ],
            },
            {
                "name": "local-agent",
                "token": local_agent_token,
                "scopes": ["local_agent:manage", "files:write", "files:read"],
            },
        ]
        updates.append(f"AAS_API_TOKENS={json.dumps(tokens_payload)}")
        keys_created.append("AAS_API_TOKENS")

    if not _has_env_key(lines, "AAS_API_TOKEN"):
        api_token = admin_token or api_token or secrets.token_urlsafe(32)
        updates.append(f"AAS_API_TOKEN={api_token}")
        keys_created.append("AAS_API_TOKEN")

    if not _has_env_key(lines, "AAS_STARTUP_TOKEN"):
        startup_token = startup_token or api_token or secrets.token_urlsafe(32)
        updates.append(f"AAS_STARTUP_TOKEN={startup_token}")
        keys_created.append("AAS_STARTUP_TOKEN")

    if not _has_env_key(lines, "AAS_LOCAL_AGENT_TOKEN"):
        local_agent_token = local_agent_token or api_token or secrets.token_urlsafe(32)
        updates.append(f"AAS_LOCAL_AGENT_TOKEN={local_agent_token}")
        keys_created.append("AAS_LOCAL_AGENT_TOKEN")

    if not updates:
        return {"keys_created": []}

    env_path.parent.mkdir(parents=True, exist_ok=True)
    with env_path.open("a", encoding="utf-8") as handle:
        handle.write("\n# Auto-generated by AAS boot sequence\n")
        for entry in updates:
            handle.write(entry + "\n")
    print("[boot] Added missing auth keys to .env")
    return {"keys_created": keys_created}


def write_boot_report(root: Path, keys_created: list[str]) -> None:
    report_path = root / "artifacts" / "boot_report.json"
    payload = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "keys_created": keys_created,
    }
    try:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    except Exception:
        return


def _run_dependency_runtime(skip: bool, force: bool) -> int:
    cmd = [
        _resolve_python(),
        "scripts/aas_dependency_runtime.py",
    ]
    if skip:
        cmd.append("--skip")
    if force:
        cmd.append("--force")
    print(f"[boot] Dependency runtime: {' '.join(cmd)}")
    return subprocess.call(cmd, cwd=str(PROJECT_ROOT))


def _launch_hub(args: argparse.Namespace) -> int:
    cmd = [
        _resolve_python(),
        "scripts/aas_orchestrator.py",
        "launch",
        "--startup-profile",
        "hub-only",
        "--skip-deps",
    ]
    if args.web_host:
        cmd.extend(["--web-host", args.web_host])
    if args.web_port:
        cmd.extend(["--web-port", str(args.web_port)])
    if args.ipc_port:
        cmd.extend(["--ipc-port", str(args.ipc_port)])
    if args.no_kill_zombies:
        cmd.append("--no-kill-zombies")
    if args.no_wait:
        cmd.append("--no-wait")
    if args.attach:
        cmd.append("--attach")
    if args.single_instance:
        cmd.append("--single-instance")

    print(f"[boot] Launching hub: {' '.join(cmd)}")
    return subprocess.call(cmd, cwd=str(PROJECT_ROOT))


def _wait_for_hub(host: str, port: int, timeout: float) -> bool:
    runtime_url = f"http://{host}:{port}/.well-known/aas-runtime"
    health_url = f"http://{host}:{port}/health"
    deadline = time.time() + timeout
    while time.time() < deadline:
        if _http_json(runtime_url) or _http_json(health_url):
            return True
        time.sleep(0.5)
    return False


def _resolve_runtime() -> Dict[str, Any]:
    for path in (RUNTIME_ACTIVE, RUNTIME_FILE, RUNTIME_REGISTRY):
        if not path.exists():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if path == RUNTIME_REGISTRY and isinstance(data, dict):
            active = data.get("active_instance")
            if isinstance(active, dict):
                return active
        if isinstance(data, dict):
            return data
    return {}


def _start_merlin(base_url: str) -> dict:
    try:
        return _http_post(f"{base_url}/merlin/start")
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _wait_merlin_ready(base_url: str, timeout: float) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        status = _http_json(f"{base_url}/merlin/status")
        if status and status.get("running"):
            return True
        time.sleep(0.5)
    return False


def _start_local_agent(base_url: str) -> dict:
    if not os.getenv("AAS_LOCAL_AGENT_ROOTS"):
        return {"ok": False, "status": "skipped", "reason": "roots_missing"}
    try:
        return _http_post(f"{base_url}/local-agent/start", payload={})
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _wait_local_agent_ready(base_url: str, timeout: float) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        status = _http_json(f"{base_url}/local-agent/status")
        if status and status.get("process_running"):
            return True
        time.sleep(0.5)
    return False


def _retry_start(
    label: str,
    start_fn,
    wait_fn,
    *,
    attempts: int,
    delay: float,
) -> tuple[dict, bool, int]:
    last_result: dict = {"ok": False, "status": "not_started"}
    for attempt in range(1, attempts + 1):
        last_result = start_fn()
        if not wait_fn:
            return last_result, bool(last_result.get("ok")), attempt
        if last_result.get("ok") and wait_fn():
            return last_result, True, attempt
        time.sleep(delay)
    return last_result, False, attempts


def _start_tray() -> dict:
    if os.name != "nt":
        return {"ok": False, "status": "unsupported"}
    python_exe = _resolve_python()
    pythonw = Path(python_exe).with_name("pythonw.exe")
    if not pythonw.exists():
        pythonw = Path(python_exe)
    try:
        subprocess.Popen(
            [str(pythonw), "scripts/aas_tray.py"],
            cwd=str(PROJECT_ROOT),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "DETACHED_PROCESS", 0),
        )
        return {"ok": True, "status": "started"}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _open_mission_control(base_url: str) -> dict:
    mode = os.getenv("AAS_DASHBOARD_MODE", "auto").lower()
    desktop_hint = os.getenv("AAS_DESKTOP_APP_PATH")
    if mode in {"desktop", "tauri"} or desktop_hint:
        candidates = [
            desktop_hint,
            str(
                PROJECT_ROOT
                / "dashboard"
                / "src-tauri"
                / "target"
                / "release"
                / "AAS Mission Control.exe"
            ),
        ]
        for candidate in candidates:
            if not candidate:
                continue
            exe = Path(candidate)
            if exe.exists():
                try:
                    subprocess.Popen(
                        [str(exe)],
                        cwd=str(exe.parent),
                        env={**os.environ, "AAS_DISABLE_TRAY": "1"},
                    )
                    return {"ok": True, "status": "desktop_started", "path": str(exe)}
                except Exception as exc:
                    return {"ok": False, "error": str(exc)}
    try:
        webbrowser.open(base_url)
        return {"ok": True, "status": "browser_opened", "url": base_url}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _load_startup_tasks() -> Dict[str, Any]:
    if not STARTUP_TASKS_FILE.exists():
        return {"tasks": []}
    try:
        data = json.loads(STARTUP_TASKS_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {"tasks": []}
    except Exception:
        return {"tasks": []}


def _load_json_file(path: Path) -> Optional[Dict[str, Any]]:
    try:
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _write_boot_report(payload: Dict[str, Any]) -> None:
    report_path = ARTIFACTS_DIR / "boot_report.json"
    payload = dict(payload)
    payload["timestamp"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _start_tasks(base_url: str) -> List[dict]:
    cfg = _load_startup_tasks()
    actor = cfg.get("actor") or "AAS Boot"
    tasks = cfg.get("tasks") or []
    results = []
    for entry in tasks:
        task_id = entry.get("id") if isinstance(entry, dict) else entry
        if not task_id:
            continue
        try:
            resp = _http_post(
                f"{base_url}/tasks/{task_id}/start?actor={actor}", payload={}
            )
            results.append({"task_id": task_id, "response": resp})
        except Exception as exc:
            results.append({"task_id": task_id, "error": str(exc)})
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="AAS Full Boot")
    parser.add_argument("--skip-deps", action="store_true")
    parser.add_argument("--force-deps", action="store_true")
    parser.add_argument("--web-host", default=os.getenv("AAS_WEB_HOST", "127.0.0.1"))
    parser.add_argument(
        "--web-port", type=int, default=int(os.getenv("AAS_WEB_PORT", "8000"))
    )
    parser.add_argument(
        "--ipc-port", type=int, default=int(os.getenv("AAS_IPC_PORT", "50051"))
    )
    parser.add_argument(
        "--startup-profile", default=os.getenv("AAS_STARTUP_PROFILE", "full")
    )
    parser.add_argument("--no-merlin", action="store_true")
    parser.add_argument("--no-tray", action="store_true")
    parser.add_argument("--no-dashboard", action="store_true")
    parser.add_argument("--no-local-agent", action="store_true")
    parser.add_argument("--no-startup-tasks", action="store_true")
    parser.add_argument("--no-wait", action="store_true")
    parser.add_argument("--no-kill-zombies", action="store_true")
    parser.add_argument("--attach", action="store_true")
    parser.add_argument("--single-instance", action="store_true")
    parser.add_argument("--audit-deps", action="store_true")
    parser.add_argument(
        "--retry-count",
        type=int,
        default=int(os.getenv("AAS_BOOT_RETRY_COUNT", "3")),
    )
    parser.add_argument(
        "--retry-delay",
        type=float,
        default=float(os.getenv("AAS_BOOT_RETRY_DELAY", "2")),
    )
    parser.add_argument("--timeout", type=float, default=150.0)
    args = parser.parse_args(argv)

    key_report = ensure_env_keys(PROJECT_ROOT)
    keys_created = key_report.get("keys_created", [])

    dep_exit = _run_dependency_runtime(args.skip_deps, args.force_deps)
    dep_runtime = _load_json_file(DEPENDENCY_RUNTIME_FILE)
    if dep_exit != 0:
        print("[boot] Dependency runtime failed")
        return 1

    dep_audit = None
    if args.audit_deps or os.getenv("AAS_DEPENDENCY_AUDIT", "").lower() in {
        "1",
        "true",
        "yes",
        "on",
    }:
        cmd = [
            _resolve_python(),
            "scripts/aas_dependency_audit.py",
        ]
        print(f"[boot] Dependency audit: {' '.join(cmd)}")
        subprocess.call(cmd, cwd=str(PROJECT_ROOT))
        dep_audit = _load_json_file(DEPENDENCY_AUDIT_FILE)

    hub_result = _launch_hub(args)
    if hub_result != 0:
        print("[boot] Hub launch failed")
        return hub_result

    runtime = _resolve_runtime()
    runtime_host = runtime.get("web_host") or args.web_host
    if runtime_host == "0.0.0.0":
        runtime_host = "127.0.0.1"
    runtime_port = int(runtime.get("web_port") or args.web_port)
    base_url = f"http://{runtime_host}:{runtime_port}"
    hub_ready = True
    if not args.no_wait and not _wait_for_hub(runtime_host, runtime_port, args.timeout):
        print("[boot] Hub not ready within timeout")
        hub_ready = False

    profile = (args.startup_profile or "full").lower()
    if profile == "hub-only":
        return 0

    if profile == "headless":
        args.no_tray = True
        args.no_dashboard = True

    tray_ready = True
    tray_attempts = 0
    if not args.no_tray:
        tray_result, tray_ready, tray_attempts = _retry_start(
            "tray",
            _start_tray,
            None,
            attempts=args.retry_count,
            delay=args.retry_delay,
        )
        print(f"[boot] Tray: {tray_result}")

    merlin_ready = True
    merlin_attempts = 0
    if not args.no_merlin:
        merlin_result, merlin_ready, merlin_attempts = _retry_start(
            "merlin",
            lambda: _start_merlin(base_url),
            None
            if args.no_wait
            else (lambda: _wait_merlin_ready(base_url, args.timeout)),
            attempts=args.retry_count,
            delay=args.retry_delay,
        )
        print(f"[boot] Merlin: {merlin_result}")

    local_agent_ready = True
    local_agent_attempts = 0
    if not args.no_local_agent:
        local_agent_result, local_agent_ready, local_agent_attempts = _retry_start(
            "local_agent",
            lambda: _start_local_agent(base_url),
            None
            if args.no_wait
            else (lambda: _wait_local_agent_ready(base_url, args.timeout)),
            attempts=args.retry_count,
            delay=args.retry_delay,
        )
        print(f"[boot] Local agent: {local_agent_result}")

    startup_task_results: List[dict] = []
    if not args.no_startup_tasks:
        startup_task_results = _start_tasks(base_url)
        if startup_task_results:
            print(f"[boot] Startup tasks: {startup_task_results}")

    mission_control_result = None
    if not args.no_dashboard:
        allow_partial = os.getenv("AAS_ALLOW_PARTIAL_DASHBOARD", "").lower() in {
            "1",
            "true",
            "yes",
            "on",
        }
        required_ready = [merlin_ready, local_agent_ready]
        if not tray_ready and os.name == "nt":
            required_ready.append(tray_ready)
        if all(required_ready) or allow_partial:
            mission_control_result = _open_mission_control(base_url)
            print(f"[boot] Mission Control: {mission_control_result}")
        else:
            print("[boot] Mission Control skipped; required runtimes not ready")

    _write_boot_report(
        {
            "dependency_runtime": dep_runtime,
            "dependency_audit": dep_audit,
            "keys_created": keys_created,
            "hub": {"ready": hub_ready, "base_url": base_url, "runtime": runtime},
            "merlin": {
                "ready": merlin_ready,
                "skipped": args.no_merlin,
                "attempts": merlin_attempts,
            },
            "local_agent": {
                "ready": local_agent_ready,
                "skipped": args.no_local_agent,
                "attempts": local_agent_attempts,
            },
            "tray": {
                "ready": tray_ready,
                "skipped": args.no_tray,
                "attempts": tray_attempts,
            },
            "mission_control": {
                "result": mission_control_result,
                "skipped": args.no_dashboard,
            },
            "startup_tasks": startup_task_results,
        }
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
