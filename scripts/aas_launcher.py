"""
AAS Launcher - legacy wrapper for preflight, workspace prep, and Hub start/stop.

Prefer `scripts/aas_orchestrator.py` for pre-staging dependencies and runtime registry.

Usage examples:
  python scripts/aas_launcher.py launch           # prep + preflight + start
  python scripts/aas_launcher.py launch --no-clean-temp --no-kill-zombies
  python scripts/aas_launcher.py status
  python scripts/aas_launcher.py stop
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
from datetime import datetime
from pathlib import Path
from typing import Iterable, List, Optional, Tuple

import psutil
from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent.resolve()
ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
HUB_LOG = ARTIFACTS_DIR / "hub.log"
PID_FILE = ARTIFACTS_DIR / "hub.pid"

# Ensure workspace modules are importable even when launched from elsewhere.
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def ensure_artifact_dirs() -> None:
    """Create required artifact directories."""
    targets = [
        ARTIFACTS_DIR,
        ARTIFACTS_DIR / "guild",
        ARTIFACTS_DIR / "batch",
    ]
    for path in targets:
        path.mkdir(parents=True, exist_ok=True)


def rotate_log(max_mb: int = 100) -> Optional[Path]:
    """
    Rotate hub.log if it exceeds max_mb. Returns archive path when rotated.
    """
    if not HUB_LOG.exists():
        return None
    size_mb = HUB_LOG.stat().st_size / (1024 * 1024)
    if size_mb <= max_mb:
        return None
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    archive = ARTIFACTS_DIR / f"hub_{timestamp}.log"
    HUB_LOG.replace(archive)
    return archive


def stale_pid_cleanup() -> Optional[int]:
    """
    Remove stale PID file and return PID if it was stale.
    """
    if not PID_FILE.exists():
        return None
    try:
        pid = int(PID_FILE.read_text(encoding="utf-8").strip())
    except Exception:
        PID_FILE.unlink(missing_ok=True)
        return None
    if psutil.pid_exists(pid):
        return None
    PID_FILE.unlink(missing_ok=True)
    return pid


def find_listener_pids(ports: Iterable[int]) -> List[int]:
    """Return process IDs listening on any of the given ports."""
    pids = set()
    for conn in psutil.net_connections(kind="inet"):
        if (
            conn.laddr
            and conn.status == psutil.CONN_LISTEN
            and conn.laddr.port in ports
        ):
            if conn.pid:
                pids.add(conn.pid)
    return sorted(pids)


def kill_pids(pids: Iterable[int]) -> List[int]:
    """Kill the provided PIDs, returning the ones terminated."""
    killed = []
    for pid in pids:
        try:
            proc = psutil.Process(pid)
            proc.kill()
            killed.append(pid)
        except Exception as e:
            logger.warning(f"Failed to kill PID {pid}: {e}")
    return killed


def _dedupe(seq: Iterable[int]) -> List[int]:
    seen = set()
    result = []
    for item in seq:
        if item in seen:
            continue
        seen.add(item)
        result.append(item)
    return result


def _load_workspace_env(root: Path) -> None:
    try:
        from core.config import find_workspace_env
        from dotenv import load_dotenv

        env_path = find_workspace_env(root)
        if env_path:
            load_dotenv(dotenv_path=env_path, override=False)
    except Exception:
        return


def _parse_env_ports(name: str) -> List[int]:
    raw = os.getenv(name, "")
    if not raw:
        return []
    ports = []
    for value in raw.split(","):
        value = value.strip()
        if not value:
            continue
        try:
            ports.append(int(value))
        except ValueError:
            logger.warning(f"Ignoring invalid {name} value: {value}")
    return ports


def _find_listeners_by_port(ports: Iterable[int]) -> dict[int, List[int]]:
    port_set = set(ports)
    mapping: dict[int, List[int]] = {p: [] for p in port_set}
    for conn in psutil.net_connections(kind="inet"):
        if (
            conn.laddr
            and conn.status == psutil.CONN_LISTEN
            and conn.laddr.port in port_set
            and conn.pid
        ):
            mapping[conn.laddr.port].append(conn.pid)
    return {port: sorted(set(pids)) for port, pids in mapping.items() if pids}


def clean_hub_listeners(ports: Iterable[int]) -> None:
    """Terminate hub.py listeners on the target ports to avoid auto-shift."""
    listeners = _find_listeners_by_port(ports)
    if not listeners:
        return
    killed: List[int] = []
    blocked: List[str] = []
    for port, pids in listeners.items():
        for pid in pids:
            try:
                proc = psutil.Process(pid)
                cmdline = " ".join(proc.cmdline())
                if "hub.py" in cmdline:
                    proc.kill()
                    killed.append(pid)
                else:
                    blocked.append(f"{port}:pid={pid}")
            except Exception as e:
                logger.warning(f"Failed to inspect PID {pid} on port {port}: {e}")
    if killed:
        logger.info(
            f"Port-clean killed hub listeners on {', '.join(str(p) for p in ports)}: {sorted(set(killed))}"
        )
    if blocked:
        logger.warning(
            "Port-clean skipped non-hub listeners on ports: " + ", ".join(blocked)
        )


def _is_healthy_hub(port: int, timeout_s: float = 1.2) -> bool:
    try:
        import urllib.request

        with urllib.request.urlopen(
            f"http://127.0.0.1:{port}/health", timeout=timeout_s
        ) as resp:
            if resp.status != 200:
                return False
            payload = resp.read().decode("utf-8")
        data = json.loads(payload)
        status = str(data.get("status") or "").lower()
        overall = str(data.get("overall_status") or "").lower()
        return bool(
            status in {"healthy", "ok"}
            or overall in {"healthy", "ok"}
            or data.get("components")
        )
    except Exception:
        return False


def _find_listening_pid(port: int) -> Optional[int]:
    try:
        for conn in psutil.net_connections(kind="tcp"):
            laddr = conn.laddr
            if not laddr:
                continue
            if getattr(laddr, "port", None) != port:
                continue
            if conn.status != psutil.CONN_LISTEN:
                continue
            if conn.pid:
                return conn.pid
    except Exception:
        return None
    return None


def find_other_hubs(project_root: Path) -> List[Tuple[int, str]]:
    """Detect running hub.py processes outside the current project root."""
    others: List[Tuple[int, str]] = []
    root = project_root.resolve()
    for proc in psutil.process_iter(attrs=["pid", "cmdline", "cwd"]):
        try:
            cmdline = proc.info.get("cmdline") or []
            if not cmdline:
                continue
            hub_arg = next(
                (arg for arg in cmdline if os.path.basename(arg) == "hub.py"), None
            )
            if not hub_arg:
                continue
            cwd = proc.info.get("cwd") or ""
            hub_path = Path(hub_arg)
            if not hub_path.is_absolute() and cwd:
                hub_path = Path(cwd) / hub_path
            try:
                hub_path = hub_path.resolve()
            except Exception:
                pass
            if root in hub_path.parents or hub_path == root / "hub.py":
                continue
            others.append((proc.info["pid"], str(hub_path)))
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return others


def clean_temp_files(delete: bool = True) -> int:
    """
    Remove simple temp files (pattern-based) to avoid heavy scans.
    Returns count removed.
    """
    patterns = ("temp_", "tmp_", ".tmp", "~", ".bak", ".write_test")
    removed = 0
    for root, dirs, files in os.walk(PROJECT_ROOT):
        dirs[:] = [
            d
            for d in dirs
            if d
            not in {".git", ".venv", "node_modules", "__pycache__", ".pytest_cache"}
        ]
        for name in files:
            if any(pat in name for pat in patterns):
                path = Path(root) / name
                try:
                    if delete:
                        path.unlink()
                    removed += 1
                except Exception:
                    continue
    return removed


def pick_python_executable() -> Path:
    """
    Prefer workspace venv Python. Fall back to current interpreter.
    """
    if sys.platform.startswith("win"):
        candidates = [
            PROJECT_ROOT / ".venv" / "Scripts" / "python.exe",
            Path(sys.executable),
        ]
    else:
        candidates = [
            PROJECT_ROOT / ".venv" / "bin" / "python",
            PROJECT_ROOT / ".venv_wsl" / "bin" / "python",
            Path(sys.executable),
            PROJECT_ROOT
            / ".venv"
            / "Scripts"
            / "python.exe",  # last resort on WSL if bin missing
        ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return Path(sys.executable)


def run_preflight(web_host: str = "0.0.0.0", web_port: int = 8000):
    """
    Run the existing preflight and return the result object.
    """
    from core.config import load_config
    from core.preflight import run_preflight

    config = load_config()
    result = run_preflight(
        config=config, workspace_root=PROJECT_ROOT, web_host=web_host, web_port=web_port
    )
    result.log()
    if result.issues:
        raise SystemExit("Preflight failed; see issues above.")
    return result


def start_hub(
    python_exe: Path,
    inline_tray: bool = False,
    web_port: Optional[int] = None,
    ipc_port: Optional[int] = None,
) -> int:
    """
    Start hub.py detached and return the child PID.
    """
    env = os.environ.copy()
    env.setdefault("AAS_PREFLIGHT_REEXEC", "1")
    if inline_tray:
        env["AAS_INLINE_TRAY"] = "1"
    else:
        env.setdefault("AAS_DISABLE_TRAY", "1")
    if web_port:
        env["AAS_WEB_PORT"] = str(web_port)
    if ipc_port:
        env["AAS_IPC_PORT"] = str(ipc_port)

    stdout = subprocess.DEVNULL
    stderr = subprocess.DEVNULL
    log_handle = None
    try:
        log_path = ARTIFACTS_DIR / "hub_boot_diagnostic.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_handle = open(log_path, "a", encoding="utf-8")
        stdout = log_handle
        stderr = log_handle
    except Exception as e:
        logger.warning(f"Failed to open hub_boot_diagnostic.log: {e}")

    creation_flags = 0
    if os.name == "nt":
        for flag_name in (
            "DETACHED_PROCESS",
            "CREATE_NEW_PROCESS_GROUP",
            "CREATE_BREAKAWAY_FROM_JOB",
            "CREATE_NO_WINDOW",
        ):
            creation_flags |= getattr(subprocess, flag_name, 0)

    log_path_out = ARTIFACTS_DIR / "hub_boot_stdout.log"
    log_path_err = ARTIFACTS_DIR / "hub_boot_stderr.log"
    log_path_out.parent.mkdir(parents=True, exist_ok=True)
    out_handle = open(log_path_out, "w", encoding="utf-8")
    err_handle = open(log_path_err, "w", encoding="utf-8")

    proc = subprocess.Popen(
        [str(python_exe), "hub.py"],
        cwd=str(PROJECT_ROOT),
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=out_handle,
        stderr=err_handle,
        start_new_session=True,
        creationflags=creation_flags,
    )
    
    # Do not close handles immediately; let them be inherited correctly
    pid = proc.pid
    if os.name == "nt":
        time.sleep(0.8)
        if not psutil.pid_exists(pid):
            fallback = _start_hub_powershell(python_exe, HUB_LOG, PROJECT_ROOT)
            if fallback:
                return fallback
    return pid


def _ps_escape(value: str) -> str:
    return value.replace("'", "''")


def _start_hub_powershell(
    python_exe: Path, log_path: Path, workdir: Path
) -> Optional[int]:
    if os.name != "nt":
        return None
    try:
        python_str = _ps_escape(str(python_exe))
        workdir_str = _ps_escape(str(workdir))
        log_str = _ps_escape(str(log_path))
        cmd = (
            f"$p = Start-Process -FilePath '{python_str}' "
            f"-ArgumentList 'hub.py' "
            f"-WorkingDirectory '{workdir_str}' "
            f"-WindowStyle Hidden "
            f"-RedirectStandardOutput '{log_str}' "
            f"-RedirectStandardError '{log_str}' "
            f"-PassThru; $p.Id"
        )
        output = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", cmd],
            text=True,
            timeout=10,
        )
        lines = [line.strip() for line in output.splitlines() if line.strip()]
        if not lines:
            return None
        return int(lines[-1])
    except Exception as exc:
        logger.warning(f"PowerShell hub launch failed: {exc}")
        return None


def wait_for_port(port: int, host: str = "127.0.0.1", timeout: float = 15.0) -> bool:
    """Wait for a TCP port to start listening."""
    if host == "0.0.0.0":
        host = "127.0.0.1"
    deadline = time.time() + timeout
    while time.time() < deadline:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.5)
            if sock.connect_ex((host, port)) == 0:
                return True
        time.sleep(0.5)
    return False


def do_launch(args: argparse.Namespace) -> None:
    ensure_artifact_dirs()

    archive = rotate_log(max_mb=args.log_max_mb)
    if archive:
        logger.info(f"Rotated hub.log to {archive.name}")

    stale = stale_pid_cleanup()
    if stale:
        logger.info(f"Removed stale PID file (pid {stale})")

    if _is_healthy_hub(args.web_port):
        pid = _find_listening_pid(args.web_port)
        if pid:
            PID_FILE.write_text(str(pid), encoding="utf-8")
        logger.info(f"Hub already running on port {args.web_port}; skipping launch.")
        return

    _load_workspace_env(PROJECT_ROOT)
    other_hubs = find_other_hubs(PROJECT_ROOT)
    if other_hubs:
        summary = ", ".join([f"pid={pid} ({path})" for pid, path in other_hubs])
        logger.warning(
            "Another hub instance appears to be running outside this repo: "
            f"{summary}. Consider stopping it to avoid port conflicts."
        )

    if args.clean_temp:
        removed = clean_temp_files(delete=True)
        logger.info(f"Removed {removed} temp files (pattern-based)")

    if args.kill_zombies:
        ipc_ports = (
            _parse_env_ports("AAS_IPC_PORTS")
            + _parse_env_ports("AAS_IPC_PORT")
            + _parse_env_ports("IPC_PORT")
        )
        if not ipc_ports:
            ipc_ports = [50051]
        kill_ports = _dedupe([args.web_port] + ipc_ports)
        clean_hub_listeners(kill_ports)

    preflight_result = run_preflight(web_port=args.web_port)
    ipc_port = preflight_result.ipc_port
    web_port = preflight_result.web_port
    preferred_python = preflight_result.preferred_python
    warnings = preflight_result.warnings
    actions = preflight_result.actions
    if warnings:
        for w in warnings:
            logger.warning(w)
    if actions:
        for a in actions:
            logger.info(a)

    python_exe = preferred_python or pick_python_executable()
    pid = start_hub(
        python_exe,
        inline_tray=args.inline_tray,
        web_port=web_port,
        ipc_port=ipc_port,
    )
    PID_FILE.write_text(str(pid), encoding="utf-8")
    logger.success(f"AAS Hub launching with PID {pid} using {python_exe}")

    if args.wait:
        attempts = max(1, args.wait_retries)
        web_ready = ipc_ready = False
        for attempt in range(1, attempts + 1):
            web_ready = wait_for_port(
                web_port, host="127.0.0.1", timeout=args.wait_timeout
            )
            ipc_ready = wait_for_port(
                ipc_port, host="127.0.0.1", timeout=args.wait_timeout
            )
            if web_ready and ipc_ready:
                break
            if attempt < attempts:
                time.sleep(args.wait_interval)
        if web_ready and ipc_ready:
            logger.info(f"Web server responding on port {web_port}; IPC on {ipc_port}")
        else:
            logger.error(
                f"Readiness timed out after {attempts} attempts (web_ready={web_ready}, ipc_ready={ipc_ready}); check artifacts/hub.log"
            )
            raise SystemExit(1)


def do_status() -> None:
    if PID_FILE.exists():
        pid = PID_FILE.read_text(encoding="utf-8").strip()
        running = psutil.pid_exists(int(pid))
        status = "running" if running else "stopped"
        print(f"Hub {status} (pid {pid})")
    else:
        print("Hub not running (no PID file)")


def do_stop() -> None:
    if not PID_FILE.exists():
        print("No PID file found; nothing to stop.")
        return
    pid = int(PID_FILE.read_text(encoding="utf-8").strip())
    if psutil.pid_exists(pid):
        try:
            psutil.Process(pid).terminate()
            print(f"Sent terminate to PID {pid}")
        except Exception as e:
            print(f"Failed to stop PID {pid}: {e}")
    PID_FILE.unlink(missing_ok=True)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="AAS Launcher (prep + preflight + hub start)"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    launch = sub.add_parser(
        "launch", help="Prep workspace, run preflight, and start the Hub"
    )
    launch.add_argument(
        "--no-clean-temp", action="store_true", help="Skip temp file cleanup"
    )
    launch.add_argument(
        "--no-kill-zombies",
        action="store_true",
        help="Skip killing listeners on 50051/8000",
    )
    launch.add_argument(
        "--inline-tray", action="store_true", help="Start tray inline if available"
    )
    launch.add_argument(
        "--wait", action="store_true", help="Wait for web server to come up"
    )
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
        "--wait-interval",
        type=float,
        default=2.0,
        help="Seconds between readiness retries",
    )
    launch.add_argument(
        "--log-max-mb", type=int, default=100, help="Rotate hub.log above this size"
    )
    try:
        env_web_port = int(os.getenv("AAS_WEB_PORT", "8000"))
    except ValueError:
        env_web_port = 8000
    launch.add_argument(
        "--web-port",
        type=int,
        default=env_web_port,
        help="Port to probe when waiting for readiness",
    )

    sub.add_parser("status", help="Show Hub status via PID file")
    sub.add_parser("stop", help="Stop Hub using PID file")
    return parser


def main(argv: Optional[List[str]] = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "launch":
        args.clean_temp = not args.no_clean_temp
        args.kill_zombies = not args.no_kill_zombies
        do_launch(args)
    elif args.command == "status":
        do_status()
    elif args.command == "stop":
        do_stop()


if __name__ == "__main__":
    main()
