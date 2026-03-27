#!/usr/bin/env python3
"""
AAS Orchestrator - pre-stages dependencies and launches the Hub with runtime registry.

Usage:
  python scripts/aas_orchestrator.py launch
  python scripts/aas_orchestrator.py launch --instance dev --web-port 8002
  python scripts/aas_orchestrator.py launch --report-only
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path
from typing import Any, Dict, List, Optional

import psutil
from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent.resolve()
ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
RUNTIME_FILE = ARTIFACTS_DIR / "runtime.json"
RUNTIME_DIR = ARTIFACTS_DIR / "runtime.d"
REGISTRY_FILE = ARTIFACTS_DIR / "runtime_registry.json"
ACTIVE_FILE = ARTIFACTS_DIR / "runtime_active.json"
BOOTSTRAP_REPORT = ARTIFACTS_DIR / "bootstrap_report.json"
BOOT_REPORT = ARTIFACTS_DIR / "boot_report.json"
STARTUP_PROFILE_FILE = Path(
    os.getenv("AAS_STARTUP_CONFIG", ARTIFACTS_DIR / "startup_profile.json")
)
STARTUP_CONFIG = Path(
    os.getenv("AAS_STARTUP_CONFIG", ARTIFACTS_DIR / "startup_profile.json")
)

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def load_workspace_env() -> None:
    try:
        from core.config import find_workspace_env
        from dotenv import load_dotenv, dotenv_values

        env_path = find_workspace_env(PROJECT_ROOT)
        if env_path:
            load_dotenv(dotenv_path=env_path, override=False)
            # Ensure LM Studio URL honors .env even if a stale env var is present.
            try:
                env_values = dotenv_values(env_path)
                lm_url = env_values.get("LM_STUDIO_URL")
                if lm_url and os.getenv("LM_STUDIO_URL") != lm_url:
                    os.environ["LM_STUDIO_URL"] = str(lm_url)
            except Exception:
                pass
    except Exception:
        return


def load_startup_config() -> Dict[str, Any]:
    try:
        if not STARTUP_CONFIG.exists():
            return {}
        raw = STARTUP_CONFIG.read_text(encoding="utf-8")
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _http_json(url: str, timeout: float = 2.0) -> Optional[dict]:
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


def _http_post_json(
    url: str, payload: Optional[dict] = None, timeout: float = 2.0
) -> Optional[dict]:
    try:
        data = json.dumps(payload or {}).encode("utf-8")
        req = urllib.request.Request(url, data=data, method="POST")
        req.add_header("Content-Type", "application/json")
        token = os.getenv("AAS_STARTUP_TOKEN") or os.getenv("AAS_API_TOKEN")
        if token:
            req.add_header("X-AAS-Token", token)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
        return json.loads(raw) if raw else {}
    except Exception:
        return None


def _parse_bool(value: Optional[str]) -> Optional[bool]:
    if value is None:
        return None
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    return None


def _parse_int(value: Optional[str], default: int) -> int:
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        return default


def _looks_like_local_model(model: Optional[str]) -> bool:
    if not model:
        return False
    model_lower = model.lower()
    if "gpt-oss" in model_lower:
        return True
    return "/" in model_lower


def _get_gpu_metrics() -> Optional[Dict[str, float]]:
    if not shutil.which("nvidia-smi"):
        return None
    try:
        result = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=utilization.gpu,memory.used,memory.total",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        if result.returncode != 0 or not result.stdout:
            return None

        utils = []
        mem_pcts = []
        for line in result.stdout.splitlines():
            parts = [part.strip() for part in line.split(",")]
            if len(parts) < 3:
                continue
            try:
                util = float(parts[0])
                mem_used = float(parts[1])
                mem_total = float(parts[2])
            except ValueError:
                continue
            if mem_total <= 0:
                continue
            utils.append(util)
            mem_pcts.append((mem_used / mem_total) * 100)

        if not utils:
            return None

        return {
            "util": round(sum(utils) / len(utils), 2),
            "memory": round(sum(mem_pcts) / len(mem_pcts), 2),
            "count": float(len(utils)),
        }
    except Exception:
        return None


def _tray_running() -> bool:
    if os.name != "nt":
        return False
    try:
        for proc in psutil.process_iter(["cmdline"]):
            cmdline = " ".join(proc.info.get("cmdline") or [])
            if "aas_tray.py" in cmdline:
                return True
    except Exception:
        return False
    return False


def _start_tray() -> Dict[str, Any]:
    if os.name != "nt":
        return {"ok": False, "status": "unsupported"}
    if _tray_running():
        return {"ok": True, "status": "already_running"}
    python_exe = Path(sys.executable)
    pythonw = python_exe.with_name("pythonw.exe")
    if not pythonw.exists():
        pythonw = python_exe
    creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    if hasattr(subprocess, "DETACHED_PROCESS"):
        creationflags |= subprocess.DETACHED_PROCESS
    if hasattr(subprocess, "CREATE_NO_WINDOW"):
        creationflags |= subprocess.CREATE_NO_WINDOW
    try:
        subprocess.Popen(
            [str(pythonw), "scripts/aas_tray.py"],
            cwd=str(PROJECT_ROOT),
            env={**os.environ, "PYTHONPATH": str(PROJECT_ROOT)},
            creationflags=creationflags,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
        )
        return {"ok": True, "status": "started"}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _start_merlin(web_host: str, web_port: int) -> Dict[str, Any]:
    url = f"http://{web_host}:{web_port}/merlin/start"
    response = _http_post_json(url)
    if response is None:
        return {"ok": False, "error": "merlin_start_failed"}
    return {"ok": True, "response": response}


def _start_local_agent() -> Dict[str, Any]:
    try:
        from core.local_agent_manager import LocalAgentManager

        roots = os.getenv("AAS_LOCAL_AGENT_ROOTS")
        token = os.getenv("AAS_LOCAL_AGENT_TOKEN")
        if not roots:
            return {"ok": False, "status": "skipped", "reason": "roots_missing"}
        manager = LocalAgentManager(workspace_root=PROJECT_ROOT)
        return manager.start(token=token)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _start_dashboard(web_host: str, web_port: int) -> Dict[str, Any]:
    mode = os.getenv("AAS_DASHBOARD_MODE", "auto").lower()
    base_url = os.getenv("AAS_DASHBOARD_URL") or f"http://{web_host}:{web_port}"

    if mode in {"desktop", "tauri"}:
        candidates = [
            os.getenv("AAS_DESKTOP_APP_PATH"),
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


def route_llm_env(env: Dict[str, str], log: bool = True) -> Dict[str, str]:
    if _parse_bool(env.get("AAS_ROUTE_LLM")) is False:
        if log:
            logger.info("LLM routing disabled via AAS_ROUTE_LLM")
        env["AAS_LLM_ROUTE_STATUS"] = "disabled"
        return env

    cpu_threshold = _parse_int(env.get("AAS_LLM_ROUTE_CPU_THRESHOLD"), 75)
    mem_threshold = _parse_int(env.get("AAS_LLM_ROUTE_MEMORY_THRESHOLD"), 85)
    gpu_threshold = _parse_int(env.get("AAS_LLM_ROUTE_GPU_THRESHOLD"), 75)
    gpu_mem_threshold = _parse_int(env.get("AAS_LLM_ROUTE_GPU_MEMORY_THRESHOLD"), 85)
    skip_gpu = _parse_bool(env.get("AAS_LLM_ROUTE_SKIP_GPU")) is True

    base_url = env.get("LM_STUDIO_URL", "http://127.0.0.1:1234").rstrip("/")
    openai_base = f"{base_url}/v1"

    cpu_load = psutil.cpu_percent(interval=0.2)
    mem_load = psutil.virtual_memory().percent

    reasons: List[str] = []
    use_local = True
    if cpu_load >= cpu_threshold or mem_load >= mem_threshold:
        use_local = False
        reasons.append("cpu/memory")

    gpu_stats = None
    if not skip_gpu:
        gpu_stats = _get_gpu_metrics()
        if gpu_stats:
            if (
                gpu_stats["util"] >= gpu_threshold
                or gpu_stats["memory"] >= gpu_mem_threshold
            ):
                use_local = False
                reasons.append("gpu")

    gpu_message = "GPU n/a"
    if gpu_stats:
        gpu_message = f"GPU {gpu_stats['util']}%/{gpu_stats['memory']}%"

    if use_local:
        env["OPENAI_BASE_URL"] = openai_base
        env["LM_STUDIO_URL"] = base_url
        env["AAS_LLM_ROUTE_STATUS"] = "local"
        env["AAS_LLM_ROUTE_REASON"] = "ok"
        env["AAS_LLM_ROUTE_CPU"] = f"{cpu_load:.1f}"
        env["AAS_LLM_ROUTE_MEMORY"] = f"{mem_load:.1f}"
        if gpu_stats:
            env["AAS_LLM_ROUTE_GPU"] = f"{gpu_stats['util']:.1f}"
            env["AAS_LLM_ROUTE_GPU_MEMORY"] = f"{gpu_stats['memory']:.1f}"
        if log:
            logger.info(
                f"LLM routing -> local (CPU {cpu_load:.1f}%, Memory {mem_load:.1f}%, {gpu_message})"
            )
        return env

    env.pop("OPENAI_BASE_URL", None)
    env.pop("LM_STUDIO_URL", None)

    fallback = env.get("OPENAI_FALLBACK_MODEL")
    if fallback:
        env["OPENAI_MODEL"] = fallback
    else:
        current = env.get("OPENAI_MODEL")
        if _looks_like_local_model(current):
            env.pop("OPENAI_MODEL", None)
            if log:
                logger.warning(
                    "OPENAI_MODEL cleared for cloud routing; set OPENAI_FALLBACK_MODEL"
                )

    reason_label = " & ".join(reasons) if reasons else "threshold"
    env["AAS_LLM_ROUTE_STATUS"] = "cloud"
    env["AAS_LLM_ROUTE_REASON"] = reason_label
    env["AAS_LLM_ROUTE_CPU"] = f"{cpu_load:.1f}"
    env["AAS_LLM_ROUTE_MEMORY"] = f"{mem_load:.1f}"
    if gpu_stats:
        env["AAS_LLM_ROUTE_GPU"] = f"{gpu_stats['util']:.1f}"
        env["AAS_LLM_ROUTE_GPU_MEMORY"] = f"{gpu_stats['memory']:.1f}"
    if log:
        logger.info(
            f"LLM routing -> cloud ({reason_label} high) (CPU {cpu_load:.1f}%, Memory {mem_load:.1f}%, {gpu_message})"
        )
    return env


def check_lm_studio() -> Dict[str, Any]:
    base_url = os.getenv("LM_STUDIO_URL", "http://127.0.0.1:1234")
    if base_url == "http://127.0.0.1:1234":
        try:
            from core.config import find_workspace_env
            from dotenv import dotenv_values

            env_path = find_workspace_env(PROJECT_ROOT)
            if env_path:
                lm_url = dotenv_values(env_path).get("LM_STUDIO_URL")
                if lm_url:
                    base_url = str(lm_url)
        except Exception:
            pass
    endpoint = base_url.rstrip("/") + "/v1/models"
    result = {
        "name": "lm_studio",
        "status": "missing",
        "detail": f"LM Studio not detected at {endpoint}",
        "action": "LM Studio not detected. If you'd like, say: let me start those for you.",
    }
    data = _http_json(endpoint)
    if data is not None:
        result["status"] = "ok"
        result["detail"] = f"LM Studio reachable at {endpoint}"
        result["action"] = ""
    return result


def check_docker() -> Dict[str, Any]:
    result = {
        "name": "docker",
        "status": "missing",
        "detail": "Docker not detected",
        "action": "Docker not detected. If you'd like, say: let me start those for you.",
    }
    if not shutil.which("docker"):
        return result
    try:
        proc = subprocess.run(
            ["docker", "info"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=3,
            check=False,
        )
        if proc.returncode == 0:
            result["status"] = "ok"
            result["detail"] = "Docker daemon responding"
            result["action"] = ""
        else:
            result["status"] = "error"
            result["detail"] = "Docker command available but daemon is not responding"
    except Exception:
        result["status"] = "error"
        result["detail"] = "Docker command failed to respond"
    return result


def check_network() -> Dict[str, Any]:
    result = {
        "name": "network",
        "status": "ok",
        "detail": "Network reachable",
        "action": "",
    }
    dns_ok = True
    http_ok = True
    try:
        socket.gethostbyname("www.google.com")
    except Exception:
        dns_ok = False
    try:
        req = urllib.request.Request("https://www.google.com", method="HEAD")
        with urllib.request.urlopen(req, timeout=2):
            pass
    except Exception:
        http_ok = False
    if not dns_ok and not http_ok:
        result["status"] = "error"
        result["detail"] = "DNS and HTTP checks failed"
    elif not dns_ok:
        result["status"] = "warn"
        result["detail"] = "DNS check failed"
    elif not http_ok:
        result["status"] = "warn"
        result["detail"] = "HTTP check failed"
    return result


def check_systemd_hub() -> Optional[Dict[str, Any]]:
    if not os.getenv("WSL_DISTRO_NAME"):
        return None
    try:
        proc = subprocess.run(
            ["systemctl", "--user", "is-active", "aas-hub.service"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2,
        )
        status = proc.stdout.strip()
        if status in {"active", "activating"}:
            return {
                "name": "systemd_hub",
                "status": "warn",
                "detail": "systemd hub service is active",
                "action": "systemd hub is active; consider stopping it for single-instance runs.",
            }
    except Exception:
        return None
    return None


def write_report(report: Dict[str, Any]) -> None:
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    BOOTSTRAP_REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")


def wait_for_runtime(timeout: float = 20.0) -> Optional[dict]:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if RUNTIME_FILE.exists():
            try:
                return json.loads(RUNTIME_FILE.read_text(encoding="utf-8"))
            except Exception:
                pass
        time.sleep(0.5)
    return None


def port_is_open(host: str, port: int, timeout: float = 0.3) -> bool:
    if host == "0.0.0.0":
        host = "127.0.0.1"
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except Exception:
        return False


def wait_for_hub_ready(host: str, port: int, timeout: float = 15.0) -> bool:
    if host == "0.0.0.0":
        host = "127.0.0.1"
    deadline = time.time() + timeout
    runtime_url = f"http://{host}:{port}/.well-known/aas-runtime"
    health_url = f"http://{host}:{port}/health"
    while time.time() < deadline:
        if port_is_open(host, port):
            if _http_json(runtime_url) or _http_json(health_url):
                return True
        time.sleep(0.5)
    return False


def update_runtime_registry(instance_id: str, runtime: dict) -> None:
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    runtime = dict(runtime)
    runtime["instance_id"] = instance_id
    runtime["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    pid_file = runtime.get("pid_file")
    if pid_file and Path(pid_file).exists():
        try:
            runtime["pid"] = int(Path(pid_file).read_text(encoding="utf-8").strip())
        except Exception:
            pass
    instance_path = RUNTIME_DIR / f"{instance_id}.json"
    instance_path.write_text(json.dumps(runtime, indent=2), encoding="utf-8")

    instances = []
    for path in sorted(RUNTIME_DIR.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        host = data.get("web_host") or "127.0.0.1"
        port = int(data.get("web_port") or 0)
        data["active"] = bool(port and port_is_open(host, port))
        instances.append(data)

    active_instance = None
    for inst in instances:
        if inst.get("instance_id") == "primary" and inst.get("active"):
            active_instance = inst
            break
    if not active_instance:
        for inst in sorted(
            instances,
            key=lambda x: x.get("updated_at", ""),
            reverse=True,
        ):
            if inst.get("active"):
                active_instance = inst
                break

    registry = {
        "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "instances": instances,
        "active_instance": active_instance,
    }
    REGISTRY_FILE.write_text(json.dumps(registry, indent=2), encoding="utf-8")
    if active_instance:
        ACTIVE_FILE.write_text(json.dumps(active_instance, indent=2), encoding="utf-8")


def launch_hub(
    instance_id: str,
    web_host: str,
    web_port: int,
    ipc_port: int,
    wait: bool,
    no_kill_zombies: bool,
    launcher_args: Optional[List[str]] = None,
) -> int:
    env = os.environ.copy()
    env["AAS_INSTANCE_ID"] = instance_id
    env["AAS_WEB_HOST"] = web_host
    env["AAS_WEB_PORT"] = str(web_port)
    env["AAS_IPC_PORT"] = str(ipc_port)

    env = route_llm_env(env)

    args = ["launch"]
    if wait:
        args.append("--wait")
        args.extend(["--web-port", str(web_port)])
    if no_kill_zombies:
        args.append("--no-kill-zombies")
    if launcher_args:
        args.extend(launcher_args)

    cmd = [sys.executable, "scripts/aas_launcher.py", *args]
    logger.info(f"Launching hub via: {' '.join(cmd)}")
    subprocess.check_call(cmd, cwd=str(PROJECT_ROOT), env=env)
    pid = 0
    pid_file = ARTIFACTS_DIR / "hub.pid"
    if pid_file.exists():
        try:
            pid = int(pid_file.read_text(encoding="utf-8").strip())
        except Exception:
            pid = 0
    return pid


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="AAS Orchestrator")
    sub = parser.add_subparsers(dest="command", required=True)
    launch = sub.add_parser("launch", help="Pre-stage and launch the Hub")
    launch.add_argument("--instance", default=os.getenv("AAS_INSTANCE_ID", "primary"))
    launch.add_argument("--web-host", default=os.getenv("AAS_WEB_HOST", "127.0.0.1"))
    launch.add_argument(
        "--web-port", type=int, default=int(os.getenv("AAS_WEB_PORT", "8000"))
    )
    launch.add_argument(
        "--ipc-port", type=int, default=int(os.getenv("AAS_IPC_PORT", "50051"))
    )
    launch.add_argument("--report-only", action="store_true")
    launch.add_argument("--attach", action="store_true")
    launch.add_argument("--single-instance", action="store_true")
    launch.add_argument("--no-clean-temp", action="store_true")
    launch.add_argument("--no-kill-zombies", action="store_true")
    launch.add_argument("--no-wait", action="store_true")
    launch.add_argument(
        "--wait-timeout", type=float, default=20.0, help="Seconds to wait when --wait"
    )
    launch.add_argument(
        "--wait-retries",
        type=int,
        default=6,
        help="Number of readiness retry attempts",
    )
    launch.add_argument(
        "--wait-interval", type=float, default=2.0, help="Seconds between retries"
    )
    launch.add_argument(
        "--log-max-mb",
        type=int,
        default=100,
        help="Rotate hub.log above this size",
    )
    launch.add_argument("--inline-tray", action="store_true")
    launch.add_argument(
        "--startup-profile",
        choices=["full", "hub-only", "headless"],
        default=None,
        help="Startup profile for extra runtimes",
    )
    launch.add_argument("--no-merlin", action="store_true")
    launch.add_argument("--no-tray", action="store_true")
    launch.add_argument("--no-dashboard", action="store_true")
    launch.add_argument("--no-local-agent", action="store_true")
    launch.add_argument("--skip-deps", action="store_true")
    launch.add_argument("--force-deps", action="store_true")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    load_workspace_env()
    parser = build_parser()
    args = parser.parse_args(argv)

    startup_config = load_startup_config()
    if args.startup_profile is None:
        args.startup_profile = (
            os.getenv("AAS_STARTUP_PROFILE")
            or startup_config.get("startup_profile")
            or "full"
        )

    if startup_config.get("no_merlin") and not args.no_merlin:
        args.no_merlin = True
    if startup_config.get("no_tray") and not args.no_tray:
        args.no_tray = True
    if startup_config.get("no_dashboard") and not args.no_dashboard:
        args.no_dashboard = True
    if startup_config.get("no_local_agent") and not args.no_local_agent:
        args.no_local_agent = True

    dep_result: Dict[str, Any]
    if not args.skip_deps:
        try:
            from core.dependency_runtime import ensure_dependencies

            auto_install = os.getenv(
                "AAS_DEPENDENCY_AUTO_INSTALL", "true"
            ).lower() not in {
                "0",
                "false",
                "no",
                "off",
            }
            dep_result_obj = ensure_dependencies(
                PROJECT_ROOT,
                python_exe=sys.executable,
                auto_install=auto_install,
                force=args.force_deps,
            )
            dep_result = dep_result_obj.to_dict()
        except Exception as exc:
            dep_result = {
                "ok": False,
                "status": "dependency_runtime_failed",
                "detail": str(exc),
            }
    else:
        dep_result = {
            "ok": True,
            "status": "skipped",
            "detail": "Dependency runtime skipped",
        }

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

    routing_env = route_llm_env(os.environ.copy(), log=False)
    routing_report = None
    if routing_env.get("AAS_LLM_ROUTE_STATUS"):
        routing_report = {
            "status": routing_env.get("AAS_LLM_ROUTE_STATUS"),
            "reason": routing_env.get("AAS_LLM_ROUTE_REASON", ""),
            "cpu": routing_env.get("AAS_LLM_ROUTE_CPU"),
            "memory": routing_env.get("AAS_LLM_ROUTE_MEMORY"),
            "gpu": routing_env.get("AAS_LLM_ROUTE_GPU"),
            "gpu_memory": routing_env.get("AAS_LLM_ROUTE_GPU_MEMORY"),
        }

    checks: List[Dict[str, Any]] = [
        check_lm_studio(),
        check_docker(),
        check_network(),
    ]
    systemd_check = check_systemd_hub()
    if systemd_check:
        checks.append(systemd_check)

    boot_report = None
    if BOOT_REPORT.exists():
        try:
            boot_report = json.loads(BOOT_REPORT.read_text(encoding="utf-8"))
        except Exception:
            boot_report = None

    startup_profile = None
    if STARTUP_PROFILE_FILE.exists():
        try:
            startup_profile = json.loads(
                STARTUP_PROFILE_FILE.read_text(encoding="utf-8")
            )
        except Exception:
            startup_profile = None

    report = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "instance": {
            "id": args.instance,
            "web_host": args.web_host,
            "web_port": args.web_port,
            "ipc_port": args.ipc_port,
        },
        "checks": checks,
        "dependency_runtime": dep_result,
        "boot_report": boot_report,
        "startup_profile": startup_profile,
    }
    if routing_report:
        report["llm_routing"] = routing_report
    write_report(report)

    if args.report_only:
        logger.info(f"Wrote bootstrap report to {BOOTSTRAP_REPORT}")
        return 0

    if args.single_instance and ACTIVE_FILE.exists():
        logger.info("Single-instance mode active; using runtime_active.json")
        return 0

    if args.attach and ACTIVE_FILE.exists():
        logger.info("Attach requested; using runtime_active.json")
        return 0

    pid = launch_hub(
        instance_id=args.instance,
        web_host=args.web_host,
        web_port=args.web_port,
        ipc_port=args.ipc_port,
        wait=not args.no_wait,
        no_kill_zombies=args.no_kill_zombies,
        launcher_args=[
            arg
            for arg in [
                "--no-clean-temp" if args.no_clean_temp else None,
                "--wait-timeout",
                str(args.wait_timeout),
                "--wait-retries",
                str(args.wait_retries),
                "--wait-interval",
                str(args.wait_interval),
                "--log-max-mb",
                str(args.log_max_mb),
                "--inline-tray" if args.inline_tray else None,
            ]
            if arg
        ],
    )
    runtime = wait_for_runtime()
    if runtime:
        update_runtime_registry(args.instance, runtime)
    if pid:
        logger.info(f"Hub running with PID {pid}")

    if args.startup_profile != "hub-only":
        ready = wait_for_hub_ready(args.web_host, args.web_port, timeout=15.0)
        if not ready:
            logger.warning("Hub did not confirm readiness before starting extras")
        start_merlin = not args.no_merlin
        start_tray = not args.no_tray
        start_dashboard = not args.no_dashboard
        start_local_agent = not args.no_local_agent

        if args.startup_profile == "headless":
            start_tray = False
            start_dashboard = False

        if start_tray:
            tray_result = _start_tray()
            logger.info(f"Tray startup: {tray_result}")

        if start_dashboard:
            dashboard_result = _start_dashboard(args.web_host, args.web_port)
            logger.info(f"Mission Control: {dashboard_result}")

        if start_merlin:
            merlin_result = _start_merlin(args.web_host, args.web_port)
            logger.info(f"Merlin startup: {merlin_result}")

        if start_local_agent:
            local_agent_result = _start_local_agent()
            logger.info(f"Local agent startup: {local_agent_result}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
