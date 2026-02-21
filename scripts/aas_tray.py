"""
AAS Hub System Tray Application
Provides a taskbar icon for monitoring and controlling the AAS Hub.
"""

import subprocess
import sys
import os
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from PIL import Image, ImageDraw
import pystray
from pystray import MenuItem as item
import threading
import time
import webbrowser
import pyperclip
import requests
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
import traceback
import shutil
from urllib.parse import urlparse, parse_qsl, urlencode, urlunparse

# Paths
# When running as PyInstaller exe, __file__ points to temp dir
# Use the exe's parent directory as ROOT_DIR when frozen
if getattr(sys, "frozen", False):
    # Running as compiled exe in dist/ - go up one level to project root
    ROOT_DIR = Path(sys.executable).parent.parent
else:
    # Running as script in scripts/ - go up one level to project root
    ROOT_DIR = Path(__file__).parent.parent
SCRIPTS_DIR = ROOT_DIR / "scripts"
PID_FILE = ROOT_DIR / "artifacts" / "hub.pid"
ENV_FILE = ROOT_DIR / ".env"
PYTHON_EXE = ROOT_DIR / ".venv" / "Scripts" / "pythonw.exe"
if not PYTHON_EXE.exists():
    PYTHON_EXE = ROOT_DIR / ".venv" / "Scripts" / "python.exe"
if not PYTHON_EXE.exists():
    # Fallback for non-Windows or different venv structure
    PYTHON_EXE = ROOT_DIR / ".venv" / "bin" / "python"
if not PYTHON_EXE.exists():
    PYTHON_EXE = ROOT_DIR / ".venv_wsl" / "bin" / "python"
DB_FILE = ROOT_DIR / "artifacts" / "aas_hub.db"
LOG_FILE = ROOT_DIR / "artifacts" / "hub.log"
HUB_CONSOLE_LOG = ROOT_DIR / "artifacts" / "hub_console.log"
ICON_FILE = ROOT_DIR / "artifacts" / "aas_hub.ico"
STATE_FILE = ROOT_DIR / "artifacts" / "tray_state.json"
STARTUP_CONFIG = Path(
    os.getenv("AAS_STARTUP_CONFIG", ROOT_DIR / "artifacts" / "startup_profile.json")
)
DEV_DASHBOARD_PID_FILE = ROOT_DIR / "artifacts" / "dashboard_dev.pid"
DEV_DASHBOARD_LOG = ROOT_DIR / "artifacts" / "dashboard_dev.log"

# Simple crash/error logging
TRAY_LOG = ROOT_DIR / "artifacts" / "tray.log"
TRAY_LOG.parent.mkdir(parents=True, exist_ok=True)

# Shared tray state (DND + status snapshot)
STATE_LOCK = threading.Lock()
DEFAULT_STATE = {
    "dnd": False,
    "status": {
        "hub": "unknown",
        "merlin": "unknown",
        "home_gateway": "unknown",
        "latency_ms": {},
    },
    "last_checked": None,
}

DEFAULT_STARTUP_CONFIG = {
    "startup_profile": "full",
    "no_merlin": False,
    "no_tray": False,
    "no_dashboard": False,
    "no_local_agent": False,
    "prompted": False,
}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def log_exception(prefix: str, exc: BaseException):
    """Append exceptions to tray log for diagnostics."""
    try:
        with TRAY_LOG.open("a", encoding="utf-8") as f:
            f.write(f"[{utc_now_iso()}] {prefix}: {exc}\n")
            f.write(traceback.format_exc())
            f.write("\n")
    except Exception:
        pass


def _run_sync(coro):
    import asyncio

    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop and loop.is_running():
        return asyncio.run_coroutine_threadsafe(coro, loop).result()
    return asyncio.run(coro)


def _wsl_enabled() -> bool:
    return os.getenv("AAS_HUB_WSL", "").lower() in {"1", "true", "yes"}


def _run_wsl(command: str) -> subprocess.CompletedProcess:
    creation_flags = 0
    if hasattr(subprocess, "CREATE_NO_WINDOW"):
        creation_flags |= subprocess.CREATE_NO_WINDOW
    try:
        return subprocess.run(
            ["wsl.exe", "-e", "bash", "-lc", command],
            capture_output=True,
            text=True,
            creationflags=creation_flags,
        )
    except FileNotFoundError as exc:
        return subprocess.CompletedProcess(
            args=["wsl.exe"], returncode=127, stdout="", stderr=str(exc)
        )


# Prefer compiled Hub executable when present (fallback to Python)
HUB_EXE_CANDIDATES = [
    ROOT_DIR / "AAS Hub.exe",
    ROOT_DIR / "dist" / "AAS Hub.exe",
]
if os.getenv("AAS_FORCE_PYTHON"):
    HUB_EXE = None
else:
    HUB_EXE = next((p for p in HUB_EXE_CANDIDATES if p.exists()), None)

# Dashboard URL settings
DASHBOARD_URL = os.getenv("DASHBOARD_URL", "http://localhost:8000")
HUB_API_BASE = os.getenv("AAS_HUB_API_BASE", "http://127.0.0.1:8000")
DEV_DASHBOARD_URL = os.getenv("AAS_DASHBOARD_DEV_URL", "")
DEV_DASHBOARD_CANDIDATES = [
    url
    for url in [
        DEV_DASHBOARD_URL,
        "http://localhost:5173",
        "http://localhost:5174",
    ]
    if url
]
AAS_DASHBOARD_MODE = os.getenv("AAS_DASHBOARD_MODE", "auto").lower()
DEV_DASHBOARD_HOST = os.getenv("AAS_DASHBOARD_DEV_HOST", "0.0.0.0")
DEV_DASHBOARD_PORT = os.getenv("AAS_DASHBOARD_DEV_PORT", "5173")
DEV_DASHBOARD_API_BASE = os.getenv("AAS_DASHBOARD_API_BASE", "http://localhost:8000")
NPM_CMD_OVERRIDE = os.getenv("AAS_NPM_CMD")
MERLIN_UI_URL = os.getenv("AAS_MERLIN_UI_URL") or os.getenv("MERLIN_UI_URL")
FORTRESS_URL = os.getenv("AAS_FORTRESS_URL")
HIVE_URL = os.getenv("AAS_HIVE_URL")
SWARM_URL = os.getenv("AAS_SWARM_URL")
PLUGIN_UI_URL = os.getenv("AAS_PLUGIN_UI_URL")
DESKTOP_APP_PATH = os.getenv("AAS_DESKTOP_APP_PATH", "")
DESKTOP_APP_CANDIDATES = [
    Path(DESKTOP_APP_PATH) if DESKTOP_APP_PATH else None,
    ROOT_DIR
    / "dashboard"
    / "src-tauri"
    / "target"
    / "release"
    / "aas-mission-control.exe",
    ROOT_DIR
    / "dashboard"
    / "src-tauri"
    / "target"
    / "release"
    / "aas_mission_control.exe",
    ROOT_DIR
    / "dashboard"
    / "src-tauri"
    / "target"
    / "release"
    / "AAS Mission Control.exe",
]

# Guild Paths
GUILD_TO_DIR = ROOT_DIR / "artifacts" / "guild" / "to_codex"
GUILD_FROM_DIR = ROOT_DIR / "artifacts" / "guild" / "from_codex"
REPORTS_DIR = ROOT_DIR / "artifacts" / "guild" / "reports"

# Ensure guild directories exist
GUILD_TO_DIR.mkdir(parents=True, exist_ok=True)
GUILD_FROM_DIR.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

RUNTIME_SERVICE_LABELS = {
    "batch_auto_monitor": "Batch Auto Monitor",
    "github_loop": "GitHub Poll/Analyze Loop",
    "ws_broadcaster": "WebSocket Broadcaster",
    "maintenance_loop": "Workspace Maintenance Loop",
}


def load_tray_state():
    """Load tray state (DND/status) with sane defaults."""
    with STATE_LOCK:
        try:
            if not STATE_FILE.exists():
                return DEFAULT_STATE.copy()
            data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            merged = DEFAULT_STATE.copy()
            merged.update({k: v for k, v in data.items() if k in DEFAULT_STATE})
            # Merge nested status fields
            status = DEFAULT_STATE["status"].copy()
            status.update(data.get("status", {}))
            merged["status"] = status
            return merged
        except Exception:
            return DEFAULT_STATE.copy()


def save_tray_state(state: dict):
    """Persist tray state safely."""
    with STATE_LOCK:
        try:
            STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
            STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")
        except Exception as exc:
            log_exception("save_tray_state", exc)


def load_startup_config() -> dict:
    try:
        if not STARTUP_CONFIG.exists():
            return DEFAULT_STARTUP_CONFIG.copy()
        raw = STARTUP_CONFIG.read_text(encoding="utf-8")
        data = json.loads(raw) if raw else {}
        merged = DEFAULT_STARTUP_CONFIG.copy()
        if isinstance(data, dict):
            merged.update({k: v for k, v in data.items() if k in merged})
        return merged
    except Exception:
        return DEFAULT_STARTUP_CONFIG.copy()


def save_startup_config(config: dict):
    try:
        STARTUP_CONFIG.parent.mkdir(parents=True, exist_ok=True)
        STARTUP_CONFIG.write_text(json.dumps(config, indent=2), encoding="utf-8")
    except Exception as exc:
        log_exception("save_startup_config", exc)


def maybe_prompt_startup_profile(icon):
    config = load_startup_config()
    if config.get("prompted"):
        return

    try:
        import tkinter as tk
        from tkinter import ttk
    except Exception:
        send_notification(
            icon,
            "Startup Profile",
            "Edit artifacts/startup_profile.json to set startup profile",
        )
        config["prompted"] = True
        save_startup_config(config)
        return

    try:
        root = tk.Tk()
        root.title("AAS Startup Profile")
        root.geometry("420x360")
        root.attributes("-topmost", True)
        root.resizable(False, False)

        profile_var = tk.StringVar(value=config.get("startup_profile", "full"))
        no_merlin_var = tk.BooleanVar(value=bool(config.get("no_merlin")))
        no_tray_var = tk.BooleanVar(value=bool(config.get("no_tray")))
        no_dashboard_var = tk.BooleanVar(value=bool(config.get("no_dashboard")))
        no_local_agent_var = tk.BooleanVar(value=bool(config.get("no_local_agent")))

        ttk.Label(
            root,
            text="Select startup profile for AAS",
            font=("Segoe UI", 11, "bold"),
        ).pack(pady=10)

        options_frame = ttk.Frame(root)
        options_frame.pack(fill="x", padx=20, pady=5)

        for label, value in [
            ("Full (Hub + Merlin + Mission Control + Tray + Local Agent)", "full"),
            ("Hub only", "hub-only"),
            ("Headless (Hub + Merlin + Local Agent)", "headless"),
        ]:
            ttk.Radiobutton(
                options_frame,
                text=label,
                value=value,
                variable=profile_var,
            ).pack(anchor="w", pady=2)

        ttk.Label(
            root,
            text="Optional overrides",
            font=("Segoe UI", 10, "bold"),
        ).pack(pady=(10, 4))

        overrides = ttk.Frame(root)
        overrides.pack(fill="x", padx=20)

        ttk.Checkbutton(overrides, text="Skip Merlin", variable=no_merlin_var).pack(
            anchor="w"
        )
        ttk.Checkbutton(overrides, text="Skip Tray", variable=no_tray_var).pack(
            anchor="w"
        )
        ttk.Checkbutton(
            overrides, text="Skip Mission Control", variable=no_dashboard_var
        ).pack(anchor="w")
        ttk.Checkbutton(
            overrides, text="Skip Local Agent", variable=no_local_agent_var
        ).pack(anchor="w")

        button_frame = ttk.Frame(root)
        button_frame.pack(fill="x", padx=20, pady=16)

        def on_save():
            config["startup_profile"] = profile_var.get()
            config["no_merlin"] = bool(no_merlin_var.get())
            config["no_tray"] = bool(no_tray_var.get())
            config["no_dashboard"] = bool(no_dashboard_var.get())
            config["no_local_agent"] = bool(no_local_agent_var.get())
            config["prompted"] = True
            config["updated_at"] = utc_now_iso()
            save_startup_config(config)
            root.destroy()
            send_notification(icon, "Startup Profile", "Saved preferences")

        def on_cancel():
            config["prompted"] = True
            save_startup_config(config)
            root.destroy()
            send_notification(
                icon,
                "Startup Profile",
                "Defaults saved; edit artifacts/startup_profile.json anytime",
            )

        ttk.Button(button_frame, text="Save", command=on_save).pack(side="left", padx=5)
        ttk.Button(button_frame, text="Skip", command=on_cancel).pack(
            side="left", padx=5
        )

        root.mainloop()
    except Exception as exc:
        log_exception("startup_profile_prompt", exc)
        config["prompted"] = True
        save_startup_config(config)


def set_dnd(enabled: bool) -> dict:
    state = load_tray_state()
    state["dnd"] = bool(enabled)
    save_tray_state(state)
    return state


def send_notification(icon, title: str, message: str, *, bypass_dnd: bool = False):
    """Centralized notification handler honoring DND."""
    try:
        state = load_tray_state()
        if state.get("dnd") and not bypass_dnd:
            # Quietly log instead of popping a notification.
            with TRAY_LOG.open("a", encoding="utf-8") as log_file:
                log_file.write(
                    f"[{utc_now_iso()}] DND active; suppressed notification: {title} - {message}\n"
                )
            return

        # pystray.notify expects (message, title) order.
        icon.notify(message, title=title)
    except Exception as exc:
        log_exception("notify", exc)


def toggle_dnd(icon):
    state = load_tray_state()
    updated = set_dnd(not state.get("dnd", False))
    status = "enabled" if updated["dnd"] else "disabled"
    send_notification(icon, "Do Not Disturb", f"DND {status}.")


def ping_url(url: str, timeout: float = 3.0):
    """Return tuple (is_up, latency_ms or None)."""
    try:
        start = time.perf_counter()
        resp = requests.get(url, timeout=timeout)
        elapsed_ms = round((time.perf_counter() - start) * 1000, 1)
        if resp.status_code == 200:
            return True, elapsed_ms
        return False, None
    except Exception:
        return False, None


def update_status_snapshot():
    """Poll hub/home-gateway endpoints and store snapshot."""
    state = load_tray_state()
    statuses = {}
    latencies = {}

    hub_url = os.getenv("AAS_HEALTH_URL", "http://localhost:8000/health")
    hub_ok, hub_latency = ping_url(hub_url)
    statuses["hub"] = "online" if hub_ok else "offline"
    if hub_latency:
        latencies["hub"] = hub_latency

    try:
        from core.presets import merlin_bundle

        merlin_ctx = merlin_bundle.create_context()
        merlin_health = merlin_bundle.health(merlin_ctx)
        merlin_ok = bool(merlin_health.get("success"))
    except Exception:
        merlin_url = os.getenv("MERLIN_HEALTH_URL", "http://localhost:8001/health")
        merlin_ok, merlin_latency = ping_url(merlin_url)
    else:
        merlin_latency = None

    statuses["merlin"] = "online" if merlin_ok else "offline"
    if merlin_latency:
        latencies["merlin"] = merlin_latency

    try:
        from core.presets import home_automation_bundle

        ha_context = home_automation_bundle.create_context()
        health = home_automation_bundle.get_health(ha_context)
        hg_ok = bool(health.get("success"))
    except Exception:
        hg_base = os.getenv("HOMEGATEWAY_URL", "http://127.0.0.1:8100").rstrip("/")
        hg_ok, _hg_latency = ping_url(f"{hg_base}/health")
        hg_latency = _hg_latency
    else:
        hg_latency = None

    statuses["home_gateway"] = "online" if hg_ok else "offline"
    if hg_latency:
        latencies["home_gateway"] = hg_latency

    state["status"] = {**state.get("status", {}), **statuses, "latency_ms": latencies}
    state["last_checked"] = utc_now_iso()
    save_tray_state(state)
    return state


def create_icon():
    """Create letter A icon for the system tray matching desktop icon."""
    # Try to load high-quality icon first
    if ICON_FILE.exists():
        try:
            return Image.open(ICON_FILE)
        except Exception:
            pass

    size = 64  # Tray icon size
    img = Image.new("RGBA", (size, size), color=(0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Solid indigo background circle
    draw.ellipse([0, 0, size - 1, size - 1], fill=(67, 56, 202))

    # Draw a bold letter "A"
    margin = int(size * 0.15)
    letter_width = size - (2 * margin)
    letter_height = int(size * 0.7)
    top = int(size * 0.15)
    left = margin

    # Letter A as a triangle outline
    peak_x = size // 2
    peak_y = top
    left_bottom = (left, top + letter_height)
    right_bottom = (left + letter_width, top + letter_height)

    # Outer triangle
    draw.polygon([(peak_x, peak_y), left_bottom, right_bottom], fill="white")

    # Inner triangle (cut out to make it hollow)
    inner_offset = int(size * 0.12)
    draw.polygon(
        [
            (peak_x, peak_y + inner_offset * 1.5),
            (left_bottom[0] + inner_offset, left_bottom[1] - inner_offset),
            (right_bottom[0] - inner_offset, right_bottom[1] - inner_offset),
        ],
        fill=(67, 56, 202),
    )

    # Cross bar for A
    bar_y = top + int(letter_height * 0.6)
    bar_thickness = int(size * 0.08)
    bar_left = left + int(letter_width * 0.25)
    bar_right = left + int(letter_width * 0.75)
    draw.rectangle([bar_left, bar_y, bar_right, bar_y + bar_thickness], fill="white")

    return img


def check_prerequisites():
    """Check if environment is ready to start Hub."""
    issues = []

    # Check virtual environment
    if not PYTHON_EXE.exists():
        issues.append("Virtual environment not found at .venv\\")

    # Check .env file
    if not ENV_FILE.exists():
        issues.append(".env file not found")

    # Check/create artifacts directory
    artifacts_dir = ROOT_DIR / "artifacts"
    if not artifacts_dir.exists():
        try:
            artifacts_dir.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            issues.append(f"Cannot create artifacts directory: {e}")

    # Rotate large log files
    if LOG_FILE.exists():
        try:
            log_size_mb = LOG_FILE.stat().st_size / (1024 * 1024)
            if log_size_mb > 100:
                timestamp = time.strftime("%Y%m%d_%H%M%S")
                archive_log = ROOT_DIR / "artifacts" / f"hub_{timestamp}.log"
                LOG_FILE.rename(archive_log)
        except Exception:
            pass

    return issues


def clear_zombie_processes():
    """Kill any zombie processes holding Hub ports."""
    killed = []

    try:
        # Check port 50051 (gRPC)
        result = subprocess.run(
            ["netstat", "-ano"],
            capture_output=True,
            text=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )

        for line in result.stdout.split("\n"):
            if ":50051" in line and "LISTENING" in line:
                parts = line.split()
                if parts:
                    pid = int(parts[-1])
                    # Check if it's a Python process
                    proc_check = subprocess.run(
                        [
                            "powershell",
                            "-NoProfile",
                            "-Command",
                            f"(Get-Process -Id {pid} -ErrorAction SilentlyContinue).ProcessName",
                        ],
                        capture_output=True,
                        text=True,
                        creationflags=subprocess.CREATE_NO_WINDOW,
                    )
                    if "python" in proc_check.stdout.lower():
                        subprocess.run(
                            ["taskkill", "/F", "/PID", str(pid)],
                            capture_output=True,
                            creationflags=subprocess.CREATE_NO_WINDOW,
                        )
                        killed.append(f"port 50051 (PID {pid})")
                        time.sleep(0.5)

            elif ":8000" in line and "LISTENING" in line:
                parts = line.split()
                if parts:
                    pid = int(parts[-1])
                    proc_check = subprocess.run(
                        [
                            "powershell",
                            "-NoProfile",
                            "-Command",
                            f"(Get-Process -Id {pid} -ErrorAction SilentlyContinue).ProcessName",
                        ],
                        capture_output=True,
                        text=True,
                        creationflags=subprocess.CREATE_NO_WINDOW,
                    )
                    if "python" in proc_check.stdout.lower():
                        subprocess.run(
                            ["taskkill", "/F", "/PID", str(pid)],
                            capture_output=True,
                            creationflags=subprocess.CREATE_NO_WINDOW,
                        )
                        killed.append(f"port 8000 (PID {pid})")
                        time.sleep(0.5)
    except Exception:
        pass

    # Clean stale PID file
    if PID_FILE.exists():
        pid = get_pid()
        if pid:
            result = subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    f"Get-Process -Id {pid} -ErrorAction SilentlyContinue",
                ],
                capture_output=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            if result.returncode != 0:
                try:
                    PID_FILE.unlink()
                    killed.append("stale PID file")
                except Exception:
                    pass

    return killed


def get_pid():
    """Robustly read PID from file, handling various encodings."""
    try:
        if not PID_FILE.exists():
            return None

        # Read PID file as bytes to handle potential encoding issues from PowerShell's Out-File
        content = PID_FILE.read_bytes()

        # Try to decode as UTF-16 (common for PowerShell Out-File) or UTF-8
        try:
            if content.startswith(b"\xff\xfe") or content.startswith(b"\xfe\xff"):
                pid_text = content.decode("utf-16").strip()
            else:
                pid_text = content.decode("utf-8").strip()
        except UnicodeDecodeError:
            pid_text = content.decode("latin-1").strip()

        # Extract only digits
        pid_text = "".join(filter(str.isdigit, pid_text))
        if not pid_text:
            return None

        return int(pid_text)
    except Exception:
        return None


def _get_dev_pid() -> int | None:
    try:
        if not DEV_DASHBOARD_PID_FILE.exists():
            return None
        content = DEV_DASHBOARD_PID_FILE.read_bytes()
        try:
            if content.startswith(b"\xff\xfe") or content.startswith(b"\xfe\xff"):
                pid_text = content.decode("utf-16").strip()
            else:
                pid_text = content.decode("utf-8").strip()
        except UnicodeDecodeError:
            pid_text = content.decode("latin-1").strip()
        pid_text = "".join(filter(str.isdigit, pid_text))
        if not pid_text:
            return None
        return int(pid_text)
    except Exception:
        return None


def _process_exists(pid: int) -> bool:
    result = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            f"Get-Process -Id {pid} -ErrorAction SilentlyContinue",
        ],
        capture_output=True,
        text=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    return result.returncode == 0


def is_hub_running():
    """Check if Hub is running by reading PID file and checking process."""
    try:
        if _wsl_enabled():
            result = _run_wsl("systemctl --user is-active aas-hub")
            return result.returncode == 0 and result.stdout.strip() == "active"

        pid = get_pid()
        if not pid:
            return False

        # Check if process exists (Windows)
        result = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                f"Get-Process -Id {pid} -ErrorAction SilentlyContinue",
            ],
            capture_output=True,
            text=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )

        # If process doesn't exist, clean up stale PID file
        if result.returncode != 0:
            try:
                PID_FILE.unlink(missing_ok=True)
            except Exception:
                pass
            return False

        return True
    except Exception:
        return False


def start_hub(icon):
    """Start the AAS Hub with validation and cleanup."""
    try:
        if _wsl_enabled():
            result = _run_wsl("systemctl --user start aas-hub")
            if result.returncode != 0:
                message = result.stderr.strip() or "WSL hub start failed"
                send_notification(icon, "Cannot Start Hub", message[:160])
            return

        # Check prerequisites
        issues = check_prerequisites()
        if issues:
            send_notification(icon, "Cannot Start Hub", "\n".join(issues[:3]))
            return

        # Clear zombie processes
        killed = clear_zombie_processes()
        if killed:
            send_notification(icon, "Cleaned up zombies", "\n".join(killed[:3]))
            time.sleep(1)

        # Start Hub directly; capture early startup errors without opening a console.
        log_handle = None
        try:
            log_handle = open(HUB_CONSOLE_LOG, "ab", buffering=0)
        except Exception:
            log_handle = None

        stdout_target = log_handle if log_handle else subprocess.DEVNULL
        stderr_target = log_handle if log_handle else subprocess.DEVNULL

        if HUB_EXE and HUB_EXE.exists():
            cmd = [str(HUB_EXE)]
        else:
            cmd = [str(PYTHON_EXE), "-u", "scripts/aas_boot_all.py"]

        creation_flags = 0
        if hasattr(subprocess, "CREATE_NO_WINDOW"):
            creation_flags |= subprocess.CREATE_NO_WINDOW
        if hasattr(subprocess, "DETACHED_PROCESS"):
            creation_flags |= subprocess.DETACHED_PROCESS

        process = subprocess.Popen(
            cmd,
            cwd=str(ROOT_DIR),
            env={
                **os.environ,
                "PYTHONPATH": str(ROOT_DIR),
                # Flag so Hub only runs when launched by the tray controller
                "AAS_LAUNCHED_VIA_TRAY": "1",
            },
            stdout=stdout_target,
            stderr=stderr_target,
            stdin=subprocess.DEVNULL,
            creationflags=creation_flags,
        )
        if log_handle:
            log_handle.close()

        # Save PID
        PID_FILE.write_text(str(process.pid))

        # Wait and verify startup
        time.sleep(3)

        if is_hub_running():
            send_notification(
                icon,
                "AAS Hub Started",
                f"PID: {process.pid}\nWeb: http://localhost:8000\ngRPC: localhost:50051",
            )
        else:
            send_notification(
                icon,
                "Hub Startup Issue",
                f"Process started but may have crashed.\nCheck: {LOG_FILE}",
            )

    except Exception as e:
        log_exception("start_hub", e)
        send_notification(icon, "Failed to start Hub", str(e))


def stop_hub(icon):
    """Stop the AAS Hub."""
    try:
        if _wsl_enabled():
            result = _run_wsl("systemctl --user stop aas-hub")
            if result.returncode != 0:
                message = result.stderr.strip() or "WSL hub stop failed"
                send_notification(icon, "Cannot Stop Hub", message[:160])
            return

        pid = get_pid()
        if not pid:
            send_notification(icon, "Hub Not Running", "No PID file found")
            return

        # Check if process exists
        subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                f"Stop-Process -Id {pid} -Force -ErrorAction SilentlyContinue",
            ],
            capture_output=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )

        time.sleep(1)

        # Clean up PID file
        try:
            PID_FILE.unlink(missing_ok=True)
        except Exception:
            pass

        send_notification(icon, "AAS Hub Stopped", f"Hub shut down (was PID {pid})")
    except Exception as e:
        send_notification(icon, "Failed to stop Hub", str(e))


def restart_hub(icon):
    """Restart the AAS Hub."""
    try:
        if _wsl_enabled():
            result = _run_wsl("systemctl --user restart aas-hub")
            if result.returncode != 0:
                message = result.stderr.strip() or "WSL hub restart failed"
                send_notification(icon, "Cannot Restart Hub", message[:160])
            return

        pid = get_pid()
        if pid:
            send_notification(icon, "Restarting Hub", "Stopping current instance...")
            stop_hub(icon)
            time.sleep(2)

        start_hub(icon)
    except Exception as e:
        send_notification(icon, "Failed to restart Hub", str(e))


def start_hub_and_dev_dashboard(icon):
    """Start Hub and dev dashboard together."""
    try:
        start_hub(icon)
        time.sleep(1)
        start_dev_dashboard(icon)
    except Exception as e:
        send_notification(icon, "Start All Failed", str(e))


def show_status(icon):
    """Show Hub status."""
    try:
        pid = get_pid()
        if pid and is_hub_running():
            send_notification(
                icon,
                "AAS Hub Status",
                f"Running (PID: {pid})\nWeb: http://localhost:8000\ngRPC: localhost:50051",
            )
        else:
            send_notification(icon, "AAS Hub Status", "Not Running")
    except Exception as e:
        send_notification(icon, "Status Check Failed", str(e))


def refresh_status(icon):
    """Force a status poll and show a summary."""
    snapshot = update_status_snapshot()
    status = snapshot.get("status", {})
    latency = status.get("latency_ms", {})
    hub = status.get("hub", "unknown")
    hg = status.get("home_gateway", "unknown")
    hub_ms = latency.get("hub")
    hg_ms = latency.get("home_gateway")
    parts = [
        f"Hub: {hub}" + (f" ({hub_ms} ms)" if hub_ms else ""),
        f"MyFortress: {hg}" + (f" ({hg_ms} ms)" if hg_ms else ""),
    ]
    last_checked = snapshot.get("last_checked") or "never"
    summary = " | ".join(parts) + f"\nChecked: {last_checked}"
    send_notification(icon, "Status Refreshed", summary)


def _fetch_runtime_service_states() -> dict:
    try:
        resp = requests.get(
            f"{HUB_API_BASE.rstrip('/')}/bot/api/automations", timeout=1.5
        )
        if resp.status_code >= 400:
            return {}
        payload = resp.json() if resp.content else {}
        automations = payload.get("automations") if isinstance(payload, dict) else []
        if not isinstance(automations, list):
            return {}
        states = {}
        for entry in automations:
            if not isinstance(entry, dict):
                continue
            automation_id = str(entry.get("id") or "")
            if automation_id not in RUNTIME_SERVICE_LABELS:
                continue
            states[automation_id] = {
                "enabled": bool(entry.get("enabled")),
                "estimated_cpu_pct": float(entry.get("estimated_cpu_pct") or 0.0),
                "estimated_ram_mb": float(entry.get("estimated_ram_mb") or 0.0),
            }
        return states
    except Exception:
        return {}


def toggle_runtime_service(icon, service_id: str):
    if service_id not in RUNTIME_SERVICE_LABELS:
        send_notification(icon, "Service Toggle", f"Unknown service: {service_id}")
        return
    if not is_hub_running():
        send_notification(icon, "Service Toggle", "Hub is not running")
        return

    states = _fetch_runtime_service_states()
    current = bool((states.get(service_id) or {}).get("enabled", True))
    target = not current
    _set_runtime_service_enabled(icon, service_id, target, notify=True)


def _set_runtime_service_enabled(
    icon,
    service_id: str,
    enabled: bool,
    *,
    notify: bool = False,
) -> bool:
    if service_id not in RUNTIME_SERVICE_LABELS:
        if notify:
            send_notification(icon, "Service Toggle", f"Unknown service: {service_id}")
        return False

    try:
        resp = requests.put(
            f"{HUB_API_BASE.rstrip('/')}/bot/api/automations/{service_id}",
            json={"enabled": bool(enabled)},
            timeout=1.5,
        )
        if resp.status_code >= 400:
            if notify:
                send_notification(
                    icon,
                    "Service Toggle Failed",
                    f"{RUNTIME_SERVICE_LABELS[service_id]} ({resp.status_code})",
                )
            return False
        if notify:
            state_word = "enabled" if enabled else "paused"
            send_notification(
                icon,
                "Service Toggled",
                f"{RUNTIME_SERVICE_LABELS[service_id]} {state_word}",
            )
        return True
    except Exception as exc:
        if notify:
            send_notification(icon, "Service Toggle Failed", str(exc)[:180])
        return False


def set_runtime_service_profile(icon, mode: str):
    if not is_hub_running():
        send_notification(icon, "Background Services", "Hub is not running")
        return

    if mode == "saver":
        target = {
            "batch_auto_monitor": False,
            "github_loop": False,
            "ws_broadcaster": False,
            "maintenance_loop": False,
        }
        label = "Resource Saver enabled"
    elif mode == "normal":
        target = {
            "batch_auto_monitor": True,
            "github_loop": True,
            "ws_broadcaster": True,
            "maintenance_loop": True,
        }
        label = "Background services restored"
    else:
        send_notification(icon, "Background Services", f"Unknown mode: {mode}")
        return

    changed = 0
    for service_id, enabled in target.items():
        ok = _set_runtime_service_enabled(icon, service_id, enabled, notify=False)
        if ok:
            changed += 1

    if changed == len(target):
        send_notification(icon, "Background Services", label)
    else:
        send_notification(icon, "Background Services", "Some service toggles failed")


def _service_menu_label(service_id: str, runtime_services: dict) -> str:
    base = RUNTIME_SERVICE_LABELS.get(service_id, service_id)
    info = runtime_services.get(service_id) or {}
    enabled = bool(info.get("enabled", True))
    if not enabled:
        return f"{base} (paused)"
    cpu_pct = float(info.get("estimated_cpu_pct") or 0.0)
    ram_mb = float(info.get("estimated_ram_mb") or 0.0)
    if cpu_pct <= 0.0 and ram_mb <= 0.0:
        return f"{base} (est n/a)"
    return f"{base} (~{cpu_pct:.1f}% CPU / {ram_mb:.1f} MB)"


def _is_url_ok(url: str, path: str = "/", timeout: float = 0.6) -> bool:
    try:
        resp = requests.get(f"{url.rstrip('/')}{path}", timeout=timeout)
        return resp.status_code < 500
    except Exception:
        return False


def _is_vite_dev_server(url: str) -> bool:
    return _is_url_ok(url, path="/@vite/client", timeout=0.4)


def _resolve_dashboard_url(mode: str = "auto") -> str:
    mode = (mode or "auto").lower()
    if mode in {"dev", "development"}:
        for candidate in DEV_DASHBOARD_CANDIDATES:
            if _is_vite_dev_server(candidate):
                return candidate
        return DASHBOARD_URL

    if mode in {"prod", "production", "stable"}:
        return DASHBOARD_URL

    for candidate in DEV_DASHBOARD_CANDIDATES:
        if _is_vite_dev_server(candidate):
            return candidate
    if _is_url_ok(DASHBOARD_URL):
        return DASHBOARD_URL
    return "http://localhost:8000"


def _append_dashboard_tab(url: str, tab: str) -> str:
    try:
        parsed = urlparse(url)
        query = dict(parse_qsl(parsed.query))
        query["tab"] = tab
        new_query = urlencode(query)
        return urlunparse(parsed._replace(query=new_query))
    except Exception:
        separator = "&" if "?" in url else "?"
        return f"{url}{separator}tab={tab}"


def _resolve_npm_cmd() -> str | None:
    if NPM_CMD_OVERRIDE and Path(NPM_CMD_OVERRIDE).exists():
        return NPM_CMD_OVERRIDE
    for candidate in ("npm.cmd", "npm"):
        found = shutil.which(candidate)
        if found:
            return found
    candidates = [
        r"C:\Program Files\nodejs\npm.cmd",
        r"C:\Program Files (x86)\nodejs\npm.cmd",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return candidate
    return None


def _resolve_desktop_app_path() -> Path | None:
    for candidate in DESKTOP_APP_CANDIDATES:
        if not candidate:
            continue
        try:
            if Path(candidate).exists():
                return Path(candidate)
        except Exception:
            continue
    return None


def open_desktop_app(icon):
    """Launch the native Mission Control desktop app if available."""
    app_path = _resolve_desktop_app_path()
    if not app_path:
        send_notification(
            icon,
            "Desktop App",
            "Desktop app not found. Set AAS_DESKTOP_APP_PATH or build the Tauri app.",
        )
        return

    try:
        creation_flags = 0
        if hasattr(subprocess, "CREATE_NO_WINDOW"):
            creation_flags |= subprocess.CREATE_NO_WINDOW
        if hasattr(subprocess, "DETACHED_PROCESS"):
            creation_flags |= subprocess.DETACHED_PROCESS
        subprocess.Popen(
            [str(app_path)],
            cwd=str(app_path.parent),
            env={**os.environ, "AAS_DISABLE_TRAY": "1"},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=creation_flags,
        )
        send_notification(icon, "Desktop App", f"Launched {app_path.name}")
    except Exception as e:
        send_notification(icon, "Desktop App", f"Launch failed: {e}")


def is_dev_dashboard_running() -> bool:
    for candidate in DEV_DASHBOARD_CANDIDATES:
        if _is_vite_dev_server(candidate):
            return True
    pid = _get_dev_pid()
    if pid and _process_exists(pid):
        return True
    if pid:
        try:
            DEV_DASHBOARD_PID_FILE.unlink(missing_ok=True)
        except Exception:
            pass
    return False


def start_dev_dashboard(icon):
    """Start the dev Mission Control dashboard via npm."""
    if is_dev_dashboard_running():
        send_notification(icon, "Dev Dashboard", "Already running")
        return

    npm_cmd = _resolve_npm_cmd()
    if not npm_cmd:
        send_notification(
            icon, "Dev Dashboard", "npm not found. Install Node or set AAS_NPM_CMD."
        )
        return

    log_handle = None
    try:
        log_handle = open(DEV_DASHBOARD_LOG, "ab", buffering=0)
    except Exception:
        log_handle = None

    creation_flags = 0
    if hasattr(subprocess, "CREATE_NO_WINDOW"):
        creation_flags |= subprocess.CREATE_NO_WINDOW
    if hasattr(subprocess, "DETACHED_PROCESS"):
        creation_flags |= subprocess.DETACHED_PROCESS

    cmd = [
        "cmd.exe",
        "/c",
        npm_cmd,
        "run",
        "dev",
        "--",
        "--host",
        DEV_DASHBOARD_HOST,
        "--port",
        str(DEV_DASHBOARD_PORT),
    ]

    process = subprocess.Popen(
        cmd,
        cwd=str(ROOT_DIR / "dashboard"),
        env={
            **os.environ,
            "VITE_API_BASE_URL": DEV_DASHBOARD_API_BASE,
            "BROWSER": "none",
        },
        stdout=log_handle if log_handle else subprocess.DEVNULL,
        stderr=log_handle if log_handle else subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
        creationflags=creation_flags,
    )
    if log_handle:
        log_handle.close()

    DEV_DASHBOARD_PID_FILE.write_text(str(process.pid))
    time.sleep(1.5)

    if is_dev_dashboard_running():
        send_notification(
            icon,
            "Dev Dashboard Started",
            f"PID: {process.pid}\nURL: http://localhost:{DEV_DASHBOARD_PORT}",
        )
    else:
        send_notification(icon, "Dev Dashboard", "Started but not reachable yet.")


def stop_dev_dashboard(icon):
    """Stop the dev Mission Control dashboard."""
    pid = _get_dev_pid()
    if not pid:
        if is_dev_dashboard_running():
            send_notification(
                icon,
                "Dev Dashboard",
                "Running but PID not tracked (started manually).",
            )
        else:
            send_notification(icon, "Dev Dashboard", "Not running.")
        return

    if not _process_exists(pid):
        DEV_DASHBOARD_PID_FILE.unlink(missing_ok=True)
        send_notification(icon, "Dev Dashboard", "Process not found.")
        return

    subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-Command",
            f"Stop-Process -Id {pid} -Force -ErrorAction SilentlyContinue",
        ],
        capture_output=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    time.sleep(0.5)
    DEV_DASHBOARD_PID_FILE.unlink(missing_ok=True)
    send_notification(icon, "Dev Dashboard Stopped", f"Stopped PID {pid}")


def restart_dev_dashboard(icon):
    """Restart the dev Mission Control dashboard."""
    stop_dev_dashboard(icon)
    time.sleep(1.0)
    start_dev_dashboard(icon)


def open_dashboard(icon):
    """Open the Mission Control dashboard in default browser."""
    try:
        webbrowser.open(_resolve_dashboard_url(mode=AAS_DASHBOARD_MODE))
    except Exception as e:
        send_notification(icon, "Failed to open dashboard", str(e))


def open_dashboard_tab(icon, tab: str, mode: str | None = None):
    """Open a specific Mission Control tab."""
    try:
        base_url = _resolve_dashboard_url(mode=mode or AAS_DASHBOARD_MODE)
        target_url = _append_dashboard_tab(base_url, tab.strip())
        webbrowser.open(target_url)
    except Exception as e:
        send_notification(icon, f"Failed to open {tab}", str(e))


def open_dashboard_dev(icon):
    """Open the dev Mission Control dashboard if available."""
    try:
        url = _resolve_dashboard_url(mode="dev")
        webbrowser.open(url)
    except Exception as e:
        send_notification(icon, "Failed to open dev dashboard", str(e))


def open_dashboard_stable(icon):
    """Open the stable Mission Control dashboard."""
    try:
        webbrowser.open(DASHBOARD_URL)
    except Exception as e:
        send_notification(icon, "Failed to open dashboard", str(e))


def _open_url(icon, url: str | None, label: str) -> None:
    if not url:
        send_notification(icon, label, "URL not configured")
        return
    try:
        webbrowser.open(url)
    except Exception as exc:
        send_notification(icon, f"Failed to open {label}", str(exc))


def open_merlin(icon):
    url = MERLIN_UI_URL or f"{DASHBOARD_URL.rstrip('/')}/merlin"
    _open_url(icon, url, "Merlin")


def open_fortress(icon):
    url = FORTRESS_URL or f"{DASHBOARD_URL.rstrip('/')}/fortress"
    _open_url(icon, url, "Fortress")


def open_hive(icon):
    url = HIVE_URL or f"{DASHBOARD_URL.rstrip('/')}/hive"
    _open_url(icon, url, "Hive")


def open_swarm(icon):
    url = SWARM_URL or f"{DASHBOARD_URL.rstrip('/')}/swarm"
    _open_url(icon, url, "Swarm")


def open_plugins_ui(icon):
    url = PLUGIN_UI_URL or f"{DASHBOARD_URL.rstrip('/')}/plugins"
    _open_url(icon, url, "Plugins")


def open_logs(icon):
    """Open the Hub log file."""
    log_file = ROOT_DIR / "artifacts" / "hub.log"
    try:
        if log_file.exists():
            os.startfile(log_file)
        else:
            send_notification(icon, "No logs found", "Log file does not exist yet")
    except Exception as e:
        send_notification(icon, "Failed to open logs", str(e))


def open_project_folder(icon):
    """Open the project root folder in explorer."""
    try:
        os.startfile(ROOT_DIR)
    except Exception as e:
        send_notification(icon, "Error", f"Failed to open folder: {e}")


def edit_env(icon):
    """Open .env file for editing."""
    try:
        if ENV_FILE.exists():
            os.startfile(ENV_FILE)
        else:
            send_notification(icon, "Error", ".env file not found")
    except Exception as e:
        send_notification(icon, "Error", f"Failed to open .env: {e}")


# --- Guild Integration ---


class GuildHandler(FileSystemEventHandler):
    def __init__(self, icon, message):
        self.icon = icon
        self.message = message

    def on_created(self, event):
        if not event.is_directory:
            send_notification(self.icon, "Guild Detected", self.message)


def get_latest_file(directory):
    files = list(directory.glob("*"))
    if not files:
        return None
    return max(files, key=lambda f: f.stat().st_mtime)


def copy_latest_prompt(icon):
    latest = get_latest_file(GUILD_TO_DIR)
    if not latest:
        send_notification(icon, "Guild", "No prompt found in to_codex.")
        return

    try:
        text = latest.read_text(encoding="utf-8")
        pyperclip.copy(text)
        send_notification(icon, "Guild", "Copied latest prompt to clipboard.")
    except Exception as e:
        send_notification(icon, "Guild Error", f"Failed to copy: {e}")


def run_import(icon):
    def do_import():
        try:
            # Using dotnet toolkit as in original GuildTray
            process = subprocess.Popen(
                [
                    "dotnet",
                    "run",
                    "--project",
                    "MaelstromToolkit/MaelstromToolkit.csproj",
                    "--",
                    "guild",
                    "import",
                    "--out",
                    "artifacts/guild/reports",
                ],
                cwd=str(ROOT_DIR),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            stdout, stderr = process.communicate()

            if process.returncode == 0:
                send_notification(
                    icon, "Guild", "Import completed. Check CODEX_REPORT.md in reports."
                )
            else:
                send_notification(
                    icon, "Guild Error", f"Import failed (exit {process.returncode})"
                )
        except Exception as e:
            send_notification(icon, "Guild Error", f"Import exception: {e}")

    threading.Thread(target=do_import, daemon=True).start()


def open_reports(icon):
    try:
        os.startfile(REPORTS_DIR)
    except Exception as e:
        send_notification(icon, "Error", f"Failed to open reports: {e}")


def send_latest_prompt_api(icon):
    latest = get_latest_file(GUILD_TO_DIR)
    if not latest:
        send_notification(icon, "Guild", "No prompt found in to_codex.")
        return

    try:
        content = latest.read_text(encoding="utf-8")
        # Extract fenced block
        matches = re.findall(r"```(.*?)```", content, re.DOTALL)
        if not matches:
            send_notification(icon, "Guild Error", "No fenced code block found.")
            return

        fenced = f"```{matches[0]}```"

        # Redact secrets
        secret_patterns = re.compile(
            r"(ghp_[A-Za-z0-9]+|github_pat_[A-Za-z0-9_]+|AIza[0-9A-Za-z\-_]{20,}|BEGIN RSA PRIVATE KEY|BEGIN PRIVATE KEY)",
            re.IGNORECASE,
        )
        redacted = secret_patterns.sub("[REDACTED]", fenced)
        if secret_patterns.search(fenced):
            redacted += "\n\n[Note: content redacted before send]"

        # Use notification instead of messagebox for non-blocking flow
        send_notification(icon, "Guild", "Sending latest block to OpenAI API...")

        def do_send():
            try:
                from core.presets import research_bundle as bundle
                from core.config import load_config

                config = load_config(use_db=False)
                ctx = bundle.create_context(config=config)

                response = _run_sync(
                    bundle.llm_complete(
                        ctx,
                        [{"role": "user", "content": redacted}],
                        model=ctx.model,
                    )
                )

                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                out_path = REPORTS_DIR / f"OPENAI_RESPONSE_{timestamp}.md"

                stamped = (
                    f"# OpenAI Response\nTimestamp (UTC): {datetime.now(timezone.utc).isoformat()}"
                    f"\nModel: {ctx.model}\n\n{response}\n"
                )
                out_path.write_text(stamped, encoding="utf-8")

                send_notification(icon, "Guild", f"Saved response to {out_path.name}")
            except Exception as e:
                send_notification(icon, "Guild Error", f"API send exception: {e}")

        threading.Thread(target=do_send, daemon=True).start()

    except Exception as e:
        send_notification(icon, "Guild Error", str(e))


# --- End Guild Integration ---


def setup(icon):
    """Setup callback when tray icon is ready."""
    icon.visible = True

    # Auto-start Hub when tray initializes so server always runs under controller
    if not is_hub_running():
        start_hub(icon)


def exit_app(icon):
    """Exit the tray application."""
    try:
        if is_hub_running():
            stop_hub(icon)
    except Exception:
        pass
    icon.visible = False
    icon.stop()


def create_menu(icon):
    """Create the context menu."""
    running = is_hub_running()
    state = load_tray_state()
    status = state.get("status", {})
    last_checked = state.get("last_checked") or "never"
    status_label = (
        f"Hub: {status.get('hub', 'unknown')} | "
        f"Merlin: {status.get('merlin', 'unknown')} | "
        f"MyFortress: {status.get('home_gateway', 'unknown')} | "
        f"Checked: {last_checked}"
    )

    dev_running = is_dev_dashboard_running()
    runtime_service_states = _fetch_runtime_service_states() if running else {}

    def _runtime_checked(service_id: str):
        return lambda _item: bool(
            (runtime_service_states.get(service_id) or {}).get("enabled", True)
        )

    return pystray.Menu(
        item("🚀 AAS Hub", lambda: None, enabled=False),
        pystray.Menu.SEPARATOR,
        item("▶️  Start Hub", lambda: start_hub(icon), enabled=not running),
        item("⏸️  Stop Hub", lambda: stop_hub(icon), enabled=running),
        item("🔄 Restart Hub", lambda: restart_hub(icon), enabled=running),
        item(
            "🚀 Start Hub + Dev Dashboard",
            lambda: start_hub_and_dev_dashboard(icon),
            enabled=not (running and dev_running),
        ),
        item(
            "🔕 Do Not Disturb",
            lambda: toggle_dnd(icon),
            checked=lambda _: load_tray_state().get("dnd", False),
        ),
        item(
            "⚙️ Background Services",
            pystray.Menu(
                item(
                    "💤 Enable Resource Saver (Pause All)",
                    lambda: set_runtime_service_profile(icon, "saver"),
                    enabled=running,
                ),
                item(
                    "⚡ Restore Full Services",
                    lambda: set_runtime_service_profile(icon, "normal"),
                    enabled=running,
                ),
                pystray.Menu.SEPARATOR,
                item(
                    lambda _item: _service_menu_label(
                        "batch_auto_monitor", runtime_service_states
                    ),
                    lambda: toggle_runtime_service(icon, "batch_auto_monitor"),
                    enabled=running,
                    checked=_runtime_checked("batch_auto_monitor"),
                ),
                item(
                    lambda _item: _service_menu_label(
                        "github_loop", runtime_service_states
                    ),
                    lambda: toggle_runtime_service(icon, "github_loop"),
                    enabled=running,
                    checked=_runtime_checked("github_loop"),
                ),
                item(
                    lambda _item: _service_menu_label(
                        "ws_broadcaster", runtime_service_states
                    ),
                    lambda: toggle_runtime_service(icon, "ws_broadcaster"),
                    enabled=running,
                    checked=_runtime_checked("ws_broadcaster"),
                ),
                item(
                    lambda _item: _service_menu_label(
                        "maintenance_loop", runtime_service_states
                    ),
                    lambda: toggle_runtime_service(icon, "maintenance_loop"),
                    enabled=running,
                    checked=_runtime_checked("maintenance_loop"),
                ),
            ),
        ),
        pystray.Menu.SEPARATOR,
        item(
            "📊 Mission Control",
            pystray.Menu(
                item("Auto (dev if running)", lambda: open_dashboard(icon)),
                item("Dev Dashboard", lambda: open_dashboard_dev(icon)),
                item("Stable Dashboard", lambda: open_dashboard_stable(icon)),
                pystray.Menu.SEPARATOR,
                item(
                    "Open Tab",
                    pystray.Menu(
                        item("Overview", lambda: open_dashboard_tab(icon, "overview")),
                        item(
                            "Control Center",
                            lambda: open_dashboard_tab(icon, "control-center"),
                        ),
                        item("Task Board", lambda: open_dashboard_tab(icon, "tasks")),
                        item(
                            "Fleet Health", lambda: open_dashboard_tab(icon, "health")
                        ),
                        item(
                            "Live Console", lambda: open_dashboard_tab(icon, "console")
                        ),
                        item(
                            "Batch Operations",
                            lambda: open_dashboard_tab(icon, "batch"),
                        ),
                        item(
                            "Optimization",
                            lambda: open_dashboard_tab(icon, "optimization"),
                        ),
                        item(
                            "Game Automation",
                            lambda: open_dashboard_tab(icon, "game-automation"),
                        ),
                        item("Systems", lambda: open_dashboard_tab(icon, "systems")),
                        item("GitHub Jobs", lambda: open_dashboard_tab(icon, "github")),
                        item("Security", lambda: open_dashboard_tab(icon, "security")),
                        item("Settings", lambda: open_dashboard_tab(icon, "settings")),
                    ),
                ),
                pystray.Menu.SEPARATOR,
                item(
                    "▶️  Start Dev Dashboard",
                    lambda: start_dev_dashboard(icon),
                    enabled=not dev_running,
                ),
                item(
                    "⏸️  Stop Dev Dashboard",
                    lambda: stop_dev_dashboard(icon),
                    enabled=dev_running,
                ),
                item(
                    "🔄 Restart Dev Dashboard",
                    lambda: restart_dev_dashboard(icon),
                    enabled=dev_running,
                ),
            ),
        ),
        item(
            "🧭 Subsystems",
            pystray.Menu(
                item("🧙 Merlin", lambda: open_merlin(icon)),
                item("🏠 Fortress", lambda: open_fortress(icon)),
                item("🐝 Hive", lambda: open_hive(icon)),
                item("🐜 Swarm", lambda: open_swarm(icon)),
                item("🧩 Plugins", lambda: open_plugins_ui(icon)),
            ),
        ),
        item("🖥️  Desktop App", lambda: open_desktop_app(icon)),
        item("📋 View Logs", lambda: open_logs(icon)),
        item("ℹ️  Status", lambda: show_status(icon)),
        item("📡 Refresh Status Snapshot", lambda: refresh_status(icon)),
        item(status_label, lambda: None, enabled=False),
        pystray.Menu.SEPARATOR,
        item("🧭 Startup Profile", lambda: maybe_prompt_startup_profile(icon)),
        pystray.Menu.SEPARATOR,
        item(
            "📝 Guild",
            pystray.Menu(
                item("📋 Copy Latest Prompt", lambda: copy_latest_prompt(icon)),
                item("🚀 Send Latest to API", lambda: send_latest_prompt_api(icon)),
                item("📥 Run Guild Import", lambda: run_import(icon)),
                item("📂 Open Reports", lambda: open_reports(icon)),
            ),
        ),
        pystray.Menu.SEPARATOR,
        item("📂 Open Project Folder", lambda: open_project_folder(icon)),
        item("⚙️  Edit .env", lambda: edit_env(icon)),
        pystray.Menu.SEPARATOR,
        item("❌ Exit", lambda: exit_app(icon)),
    )


def main():
    """Main entry point for the tray application."""
    sys.excepthook = lambda exc_type, exc, tb: log_exception("unhandled", exc)
    observer = None

    try:
        icon = pystray.Icon("aas_hub", create_icon(), "AAS Hub")

        # Set initial menu
        icon.menu = create_menu(icon)

        # Prompt for startup profile on first run
        maybe_prompt_startup_profile(icon)

        # Start Guild Watchers
        to_handler = GuildHandler(icon, "New GUILD_TO_CODEX detected.")
        from_handler = GuildHandler(icon, "New RESULT.md detected.")

        observer = Observer()
        observer.schedule(to_handler, str(GUILD_TO_DIR), recursive=False)
        observer.schedule(from_handler, str(GUILD_FROM_DIR), recursive=False)
        observer.start()

        # Background status poller
        def poll_status():
            try:
                while icon.visible:
                    update_status_snapshot()
                    time.sleep(15)
            except Exception as e:
                log_exception("poll_status", e)

        threading.Thread(target=poll_status, daemon=True).start()

        # Update menu dynamically every 5 seconds
        def update_menu():
            try:
                while icon.visible:
                    time.sleep(5)
                    if icon.visible:
                        icon.menu = create_menu(icon)
            except Exception as e:
                log_exception("update_menu", e)

        threading.Thread(target=update_menu, daemon=True).start()

        # Show initial status
        if is_hub_running():
            send_notification(icon, "AAS Hub Tray", "Hub is running")
        else:
            send_notification(
                icon, "AAS Hub Tray", "Hub is not running - click to start"
            )

        icon.run(setup=setup)
    except Exception as e:
        log_exception("main", e)
        raise
    finally:
        if observer:
            try:
                observer.stop()
                observer.join()
            except Exception:
                pass


if __name__ == "__main__":
    main()
