import asyncio
import os
import threading
import webbrowser
import shutil
import subprocess
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Any, Dict, List, Tuple, Callable

from loguru import logger

# External dependencies for the tray icon (if available)
try:
    from PIL import Image, ImageDraw
    import pystray
except Exception:
    Image = None
    ImageDraw = None
    pystray = None


def _safe_text(value: Optional[str]) -> str:
    if value is None:
        return ""
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    try:
        value.encode(encoding)
        return value
    except Exception:
        return value.encode(encoding, errors="replace").decode(
            encoding, errors="replace"
        )


def _resolve_mission_control_exe() -> Optional[Path]:
    override = os.getenv("AAS_MISSION_CONTROL_EXE")
    if override:
        path = Path(override).expanduser()
        if path.exists():
            return path

    root = Path(__file__).resolve().parent.parent.parent # core/runtime -> core -> project_root
    candidates = [
        root
        / "dashboard"
        / "src-tauri"
        / "target"
        / "release"
        / "aas-mission-control.exe",
        root
        / "dashboard"
        / "src-tauri"
        / "target"
        / "debug"
        / "aas-mission-control.exe",
    ]
    for env_key in ("LOCALAPPDATA", "PROGRAMFILES", "PROGRAMFILES(X86)"):
        base = os.getenv(env_key)
        if not base:
            continue
        base_path = Path(base)
        candidates.append(base_path / "AAS Mission Control" / "AAS Mission Control.exe")
        candidates.append(base_path / "AAS Mission Control" / "aas-mission-control.exe")
    for path in candidates:
        if path.exists():
            return path
    return None


def _launch_mission_control() -> bool:
    path = _resolve_mission_control_exe()
    if not path:
        return False
    try:
        creation_flags = 0
        if os.name == "nt":
            creation_flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(
                subprocess, "CREATE_NEW_PROCESS_GROUP", 0
            )
        subprocess.Popen(
            [str(path)],
            cwd=str(path.parent),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=creation_flags,
        )
        return True
    except Exception as exc:
        logger.warning(f"Failed to launch Mission Control: {exc}")
        return False


class InlineAutomationTrayModel:
    """Caches CP5/CP6 + scheduler posture for inline tray menus."""

    REFRESH_SECONDS = 12
    PRESET_TASKS = (
        "AAS_CP56_SteadyMatrix_15m",
        "AAS_CP56_ObserveLoop_5m",
        "AAS_CP56_DispatchOnly_20m",
    )

    def __init__(self, repo_root: Path, runtime_service_context: Dict[str, Any]):
        self.repo_root = repo_root
        self.runtime_service_context = runtime_service_context
        self._lock = threading.Lock()
        self._last_refresh = 0.0
        self._state: dict[str, Any] = {
            "can_control": False,
            "has_scheduler": False,
            "powershell": None,
            "cp5": "?/ ?/ ?",
            "cp6": "?/ ?/ ?",
            "strict": "unknown",
            "last_nonzero": "none",
            "tasks": {},
        }

    def get_state(self, force: bool = False) -> dict[str, Any]:
        self._refresh(force=force)
        with self._lock:
            return {
                "can_control": self._state.get("can_control", False),
                "has_scheduler": self._state.get("has_scheduler", False),
                "powershell": self._state.get("powershell"),
                "cp5": self._state.get("cp5", "?/ ?/ ?"),
                "cp6": self._state.get("cp6", "?/ ?/ ?"),
                "strict": self._state.get("strict", "unknown"),
                "last_nonzero": self._state.get("last_nonzero", "none"),
                "tasks": dict(self._state.get("tasks", {})),
            }

    def _refresh(self, force: bool = False) -> None:
        now = time.time()
        with self._lock:
            if not force and now - self._last_refresh < self.REFRESH_SECONDS:
                return

        ps_host = self._resolve_powershell_host()
        scripts = {
            "scheduled_run": self.repo_root
            / "scripts"
            / "governance"
            / "cp56_flex_scheduled_run.ps1",
            "install_scheduler": self.repo_root
            / "scripts"
            / "governance"
            / "install_cp56_flex_scheduler.ps1",
            "install_presets": self.repo_root
            / "scripts"
            / "governance"
            / "install_cp56_flex_presets.ps1",
        }
        has_scripts = all(path.exists() for path in scripts.values())

        cp5 = self._read_recommendation_triplet(
            self.repo_root
            / "artifacts"
            / "diagnostics"
            / "composition_maelstrom_cp5_collector_status.json",
            ("cp5_execute", "cp5_close", "cp5_removal_window"),
        )
        cp6 = self._read_recommendation_triplet(
            self.repo_root
            / "artifacts"
            / "diagnostics"
            / "composition_maelstrom_cp6_collector_status.json",
            ("cp6_execute", "cp6_close", "cp6_removal_window"),
        )
        strict = self._read_strict_status(
            self.repo_root
            / "artifacts"
            / "diagnostics"
            / "governance_guardrails_status.json"
        )
        last_nonzero = self._read_latest_nonzero_status(
            self.repo_root
            / "artifacts"
            / "automation"
            / "cp56_flex_scheduler_latest_nonzero.json"
        )

        task_states = self._read_scheduler_states()
        can_control = bool(ps_host and has_scripts and os.name == "nt")

        with self._lock:
            self._state = {
                "can_control": can_control,
                "has_scheduler": os.name == "nt"
                and shutil.which("schtasks") is not None,
                "powershell": ps_host,
                "cp5": cp5,
                "cp6": cp6,
                "strict": strict,
                "last_nonzero": last_nonzero,
                "tasks": task_states,
            }
            self._last_refresh = now

    def _resolve_powershell_host(self) -> Optional[str]:
        for candidate in ("pwsh", "powershell"):
            found = shutil.which(candidate)
            if found:
                return found
        if os.name == "nt":
            fallback = (
                Path(os.getenv("WINDIR", r"C:\Windows"))
                / "System32"
                / "WindowsPowerShell"
                / "v1.0"
                / "powershell.exe"
            )
            if fallback.exists():
                return str(fallback)
        return None

    def _read_recommendation_triplet(
        self, json_path: Path, keys: tuple[str, str, str]
    ) -> str:
        payload = self._read_json(json_path)
        if not payload:
            return "?/ ?/ ?"
        rec = payload.get("recommendations") or {}
        values = [str(rec.get(k, "?")).upper() for k in keys]
        return "/".join(values)

    def _read_strict_status(self, json_path: Path) -> str:
        payload = self._read_json(json_path)
        if not payload:
            return "unknown"
        checks = payload.get("checks") or {}
        settings = payload.get("settings") or {}
        strict_enabled = bool(settings.get("enforce_single_writer"))
        strict_ok = bool(checks.get("single_writer_capability"))
        if strict_enabled and strict_ok:
            return "ready"
        if strict_ok:
            return "advisory"
        return "degraded"

    def _read_latest_nonzero_status(self, json_path: Path) -> str:
        payload = self._read_json(json_path)
        if not payload:
            return "none"

        mode = str(payload.get("mode") or "?")
        exit_code = payload.get("exitCode")
        if isinstance(exit_code, int):
            exit_label = f"e{exit_code}"
        elif isinstance(exit_code, str) and exit_code.strip().lstrip("-").isdigit():
            exit_label = f"e{int(exit_code)}"
        else:
            exit_label = "e?"

        age = self._compact_age(str(payload.get("generatedUtc") or ""))
        if age:
            return f"{exit_label} {mode} {age}"
        return f"{exit_label} {mode}"

    @staticmethod
    def _compact_age(utc_stamp: str) -> str:
        if not utc_stamp:
            return ""
        try:
            stamp = datetime.fromisoformat(utc_stamp.replace("Z", "+00:00"))
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=timezone.utc)
            delta_seconds = int(
                max(0.0, (datetime.now(timezone.utc) - stamp).total_seconds())
            )
        except Exception:
            return ""

        if delta_seconds < 60:
            return f"{delta_seconds}s"
        minutes = delta_seconds // 60
        if minutes < 60:
            return f"{minutes}m"
        hours = minutes // 60
        if hours < 48:
            return f"{hours}h"
        return f"{hours // 24}d"

    def _read_scheduler_states(self) -> dict[str, str]:
        states: dict[str, str] = {}
        if os.name != "nt" or shutil.which("schtasks") is None:
            return states
        for task_name in self.PRESET_TASKS:
            states[task_name] = self._query_task_state(task_name)
        return states

    def _query_task_state(self, task_name: str) -> str:
        try:
            proc = subprocess.run(
                ["schtasks", "/Query", "/TN", task_name, "/FO", "LIST", "/V"],
                capture_output=True,
                text=True,
                timeout=4,
                check=False,
            )
        except Exception:
            return "unknown"

        if proc.returncode != 0:
            return "missing"

        status_value = ""
        for line in proc.stdout.splitlines():
            if ":" not in line:
                continue
            key, value = line.split(":", 1)
            if key.strip().lower() == "status":
                status_value = value.strip()
                break

        if not status_value:
            return "present"
        return status_value

    @staticmethod
    def _read_json(path: Path) -> Optional[dict[str, Any]]:
        try:
            if not path.exists():
                return None
            return json.loads(path.read_text(encoding="utf-8-sig"))
        except Exception:
            return None

def create_inline_tray_icon():
    """Create a lightweight tray icon for inline mode."""
    if Image is None or ImageDraw is None:
        return None
    size = 64
    img = Image.new("RGBA", (size, size), color=(0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse([0, 0, size - 1, size - 1], fill=(67, 56, 202))
    margin = int(size * 0.15)
    letter_width = size - (2 * margin)
    letter_height = int(size * 0.7)
    top = int(size * 0.15)
    left = margin
    peak_x = size // 2
    left_bottom = (left, top + letter_height)
    right_bottom = (left + letter_width, top + letter_height)
    draw.polygon([(peak_x, top), left_bottom, right_bottom], fill="white")
    inner_offset = int(size * 0.12)
    draw.polygon(
        [
            (peak_x, top + int(inner_offset * 1.5)),
            (left_bottom[0] + inner_offset, left_bottom[1] - inner_offset),
            (right_bottom[0] - inner_offset, right_bottom[1] - inner_offset),
        ],
        fill=(67, 56, 202),
    )
    bar_y = top + int(letter_height * 0.6)
    bar_thickness = int(size * 0.08)
    bar_left = left + int(letter_width * 0.25)
    bar_right = left + int(letter_width * 0.75)
    draw.rectangle(
        [bar_left, bar_y, bar_right, bar_y + bar_thickness], fill="white"
    )
    return img

def start_inline_tray(loop: asyncio.AbstractEventLoop, repo_root: Path, runtime_service_context: Dict[str, Any], tray_state: Dict[str, Any]):
    """Start tray UI in a background thread within the same process."""
    if pystray is None:
        logger.warning(
            "Tray UI unavailable (missing pystray/Pillow); continuing without tray UI."
        )
        return None
    if os.getenv("WSL_DISTRO_NAME"):
        logger.info(
            "Tray skipped: WSL environment detected (no native system tray)."
        )
        return None
    if os.name != "nt":
        if not os.getenv("DISPLAY"):
            logger.info("Tray skipped: no system tray detected (DISPLAY unset).")
            return None

    icon_img = create_inline_tray_icon()
    if not icon_img:
        logger.warning("Inline tray icon could not be created; skipping tray UI.")
        return None

    automation_model = InlineAutomationTrayModel(repo_root, runtime_service_context)

    def _flex_state(force: bool = False) -> dict[str, Any]:
        return automation_model.get_state(force=force)

    def _notify(title: str, text: str, timeout_ms: int = 2200) -> None:
        try:
            icon = tray_state.get("icon")
            if icon is not None:
                icon.BalloonTipTitle = title
                icon.BalloonTipText = text
                icon.ShowBalloonTip(timeout_ms)
        except Exception:
            pass

    def _format_task_state(raw: str) -> str:
        normalized = (raw or "").strip().lower()
        if not normalized:
            return "?"
        if normalized == "ready":
            return "Rdy"
        if normalized == "running":
            return "Run"
        if normalized == "disabled":
            return "Off"
        if normalized == "queued":
            return "Q"
        if normalized == "missing":
            return "-"
        if normalized == "present":
            return "P"
        return raw[:6]

    def _task_summary(state: dict[str, Any]) -> str:
        tasks = state.get("tasks") or {}
        if not tasks:
            return "n/a"
        steady = _format_task_state(tasks.get("AAS_CP56_SteadyMatrix_15m", ""))
        observe = _format_task_state(tasks.get("AAS_CP56_ObserveLoop_5m", ""))
        dispatch = _format_task_state(tasks.get("AAS_CP56_DispatchOnly_20m", ""))
        return f"S:{steady} O:{observe} D:{dispatch}"

    def _automation_status_line_1(_item=None) -> str:
        state = _flex_state()
        return f"CP5 {state.get('cp5', '?/?/?')} | CP6 {state.get('cp6', '?/?/?')}"

    def _automation_status_line_2(_item=None) -> str:
        state = _flex_state()
        strict = state.get("strict", "unknown")
        tasks = _task_summary(state)
        return f"Strict {strict} | Tasks {tasks}"

    def _automation_status_line_3(_item=None) -> str:
        state = _flex_state()
        return f"Last non-zero {state.get('last_nonzero', 'none')}"

    def _automation_available(_item=None) -> bool:
        return bool(_flex_state().get("can_control"))

    def _service_toggles_available(_item=None) -> bool:
        return runtime_service_context.get("toggles") is not None

    def _service_enabled(service_id: str, default: bool = True) -> bool:
        toggles = runtime_service_context.get("toggles")
        if toggles is None:
            return default
        try:
            return bool(toggles.is_enabled(service_id))
        except Exception:
            return default

    def _service_badge(enabled: bool) -> str:
        return "On" if enabled else "Off"

    def _service_savings(service_id: str) -> tuple[float, float]:
        estimator = runtime_service_context.get("estimator")
        toggles = runtime_service_context.get("toggles")
        if estimator is None or toggles is None:
            return 0.0, 0.0
        try:
            enabled_map = toggles.snapshot()
            savings = estimator.estimate_savings(enabled_map)
            row = savings.get(service_id) or {}
            return (
                float(row.get("estimated_cpu_pct", 0.0)),
                float(row.get("estimated_ram_mb", 0.0)),
            )
        except Exception:
            return 0.0, 0.0

    def _service_item_label(service_id: str, base_label: str) -> str:
        if not _service_enabled(service_id, True):
            return f"{base_label} (paused)"
        cpu_pct, ram_mb = _service_savings(service_id)
        if cpu_pct <= 0.0 and ram_mb <= 0.0:
            return f"{base_label} (est n/a)"
        return f"{base_label} (~{cpu_pct:.1f}% CPU / {ram_mb:.1f} MB)"

    def _service_status_line(_item=None) -> str:
        batch = _service_badge(_service_enabled("batch_auto_monitor", True))
        github = _service_badge(_service_enabled("github_loop", True))
        wsb = _service_badge(_service_enabled("ws_broadcaster", True))
        maint = _service_badge(_service_enabled("maintenance_loop", True))
        return f"Services Batch:{batch} GitHub:{github} WS:{wsb} Maint:{maint}"

    def _resource_saver_line(_item=None) -> str:
        ids = (
            "batch_auto_monitor",
            "github_loop",
            "ws_broadcaster",
            "maintenance_loop",
        )
        enabled_count = sum(
            1 for service_id in ids if _service_enabled(service_id, True)
        )
        if enabled_count == 0:
            return "Resource Saver: ON"
        return "Resource Saver: OFF"

    def _persist_batch_toggle(hub_obj: Any, enabled: bool) -> None:
        if hub_obj is None:
            return
        hub_obj.config.batch_auto_monitor = enabled
        try:
            from core.db_repositories import ConfigRepository

            with hub_obj.db.get_session() as session:
                ConfigRepository.set(
                    session,
                    "batch_auto_monitor",
                    enabled,
                    value_type="bool",
                )
        except Exception as exc:
            logger.warning(f"Failed to persist batch monitor toggle: {exc}")

    def _set_service_enabled(
        service_id: str,
        label: str,
        enabled: bool,
        *,
        hub_obj: Any,
        persist_batch: bool = False,
        notify: bool = True,
    ) -> bool:
        toggles = hub_obj.runtime_service_toggles # Access toggles via hub_obj
        if toggles is None:
            if notify:
                _notify("AAS Hub", "Background service toggles not ready yet.")
            return False
        try:
            toggles.set_enabled(service_id, bool(enabled))
            if persist_batch and service_id == "batch_auto_monitor":
                _persist_batch_toggle(hub_obj, bool(enabled))
            if notify:
                state_word = "enabled" if enabled else "paused"
                _notify("AAS Hub", f"{label} {state_word}.")
            logger.info(f"Tray toggle: {service_id} -> {enabled}")
            return True
        except Exception as exc:
            logger.warning(f"Failed to set {service_id}: {exc}")
            if notify:
                _notify("AAS Hub", f"Failed to toggle {label}.")
            return False

    def _toggle_service(service_id: str, label: str, hub_obj: Any, persist_batch: bool = False):
        current = _service_enabled(service_id, True, hub_obj.runtime_service_toggles) # Pass toggles explicitly
        _set_service_enabled(
            service_id,
            label,
            not current,
            hub_obj=hub_obj,
            persist_batch=persist_batch,
            notify=True,
        )

    def _pause_background_services(hub_obj: Any, _icon=None, _item=None) -> None:
        _set_service_enabled(
            "batch_auto_monitor",
            "Batch auto monitor",
            False,
            hub_obj=hub_obj,
            persist_batch=True,
            notify=False,
        )
        _set_service_enabled(
            "github_loop",
            "GitHub loop",
            False,
            hub_obj=hub_obj,
            notify=False,
        )
        _set_service_enabled(
            "ws_broadcaster",
            "WebSocket broadcaster",
            False,
            hub_obj=hub_obj,
            notify=False,
        )
        _set_service_enabled(
            "maintenance_loop",
            "Maintenance loop",
            False,
            hub_obj=hub_obj,
            notify=False,
        )
        _notify("AAS Hub", "Resource Saver enabled. Background services paused.")

    def _resume_background_services(hub_obj: Any, _icon=None, _item=None) -> None:
        defaults = hub_obj.runtime_service_toggles.defaults # Access defaults via hub_obj
        _set_service_enabled(
            "batch_auto_monitor",
            "Batch auto monitor",
            bool(defaults.get("batch_auto_monitor", True)),
            hub_obj=hub_obj,
            persist_batch=True,
            notify=False,
        )
        _set_service_enabled(
            "github_loop",
            "GitHub loop",
            bool(defaults.get("github_loop", True)),
            hub_obj=hub_obj,
            notify=False,
        )
        _set_service_enabled(
            "ws_broadcaster",
            "WebSocket broadcaster",
            bool(defaults.get("ws_broadcaster", True)),
            hub_obj=hub_obj,
            notify=False,
        )
        _set_service_enabled(
            "maintenance_loop",
            "Maintenance loop",
            bool(defaults.get("maintenance_loop", True)),
            hub_obj=hub_obj,
            notify=False,
        )
        _notify("AAS Hub", "Background services restored to defaults.")

    def _toggle_batch_service(_icon=None, _item=None) -> None:
        hub_obj = tray_state.get("hub") # Get hub_obj from tray_state
        _toggle_service(
            "batch_auto_monitor", "Batch auto monitor", hub_obj, persist_batch=True
        )

    def _toggle_github_service(_icon=None, _item=None) -> None:
        hub_obj = tray_state.get("hub") # Get hub_obj from tray_state
        _toggle_service("github_loop", "GitHub loop", hub_obj)

    def _toggle_ws_service(_icon=None, _item=None) -> None:
        hub_obj = tray_state.get("hub") # Get hub_obj from tray_state
        _toggle_service("ws_broadcaster", "WebSocket broadcaster", hub_obj)

    def _toggle_maintenance_service(_icon=None, _item=None) -> None:
        hub_obj = tray_state.get("hub") # Get hub_obj from tray_state
        _toggle_service("maintenance_loop", "Maintenance loop", hub_obj)

    def _mission_control_available(hub_obj: Any, _item=None) -> bool:
        return _resolve_mission_control_exe() is not None # No hub_obj needed here

    def _open_automation_logs(repo_root: Path, _icon=None, _item=None) -> None:
        logs_dir = repo_root / "artifacts" / "automation"
        logs_dir.mkdir(parents=True, exist_ok=True)
        try:
            if os.name == "nt":
                os.startfile(str(logs_dir))  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(logs_dir)])
            else:
                subprocess.Popen(["xdg-open", str(logs_dir)])
        except Exception as exc:
            logger.warning(f"Failed to open automation logs folder: {exc}")

    def _launch_powershell(repo_root: Path, script_name: str, args: list[str], label: str) -> None:
        state = InlineAutomationTrayModel(repo_root, runtime_service_context).get_state(force=True) # Re-initialize for state
        ps_host = state.get("powershell")
        if not ps_host:
            _notify("AAS Hub", "PowerShell not available for automation control.")
            return

        script_path = repo_root / "scripts" / "governance" / script_name
        if not script_path.exists():
            _notify("AAS Hub", f"Missing script: {script_name}")
            return

        command = [
            str(ps_host),
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(script_path),
            *args,
        ]
        creation_flags = 0
        if os.name == "nt":
            creation_flags = (
                getattr(subprocess, "CREATE_NO_WINDOW", 0)
                | getattr(subprocess, "DETACHED_PROCESS", 0)
                | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            )

        try:
            subprocess.Popen(
                command,
                cwd=str(repo_root),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=creation_flags,
            )
            _notify("AAS Hub", f"{label} started.")
        except Exception as exc:
            logger.warning(f"Failed to start automation command ({label}): {exc}")
            _notify("AAS Hub", f"Failed to start: {label}")

    def _run_matrix_once(repo_root: Path, _icon=None, _item=None) -> None:
        _launch_powershell(
            repo_root,
            "cp56_flex_scheduled_run.ps1",
            ["-Mode", "matrix"],
            "CP56 matrix run",
        )

    def _run_observe_once(repo_root: Path, _icon=None, _item=None) -> None:
        _launch_powershell(
            repo_root,
            "cp56_flex_scheduled_run.ps1",
            ["-Mode", "loop", "-Profile", "observe"],
            "CP56 observe run",
        )

    def _run_dispatch_once(repo_root: Path, _icon=None, _item=None) -> None:
        _launch_powershell(
            repo_root,
            "cp56_flex_scheduled_run.ps1",
            [
                "-Mode",
                "loop",
                "-Profile",
                "dispatch-only",
                "-SkipStrictBaseline",
                "-SkipPostVerify",
            ],
            "CP56 dispatch-only run",
        )

    def _install_presets(repo_root: Path, _icon=None, _item=None) -> None:
        _launch_powershell(
            repo_root,
            "install_cp56_flex_presets.ps1",
            [],
            "CP56 preset install",
        )

    def _install_presets_logon(repo_root: Path, _icon=None, _item=None) -> None:
        _launch_powershell(
            repo_root,
            "install_cp56_flex_presets.ps1",
            ["-AtLogon"],
            "CP56 preset install (+logon)",
        )

    def _remove_presets(repo_root: Path, _icon=None, _item=None) -> None:
        _launch_powershell(
            repo_root,
            "install_cp56_flex_presets.ps1",
            ["-Remove"],
            "CP56 preset remove",
        )

    def _refresh_automation_now(repo_root: Path, _icon=None, _item=None) -> None:
        state = InlineAutomationTrayModel(repo_root, runtime_service_context).get_state(force=True)
        _notify(
            "AAS Hub",
            f"Refreshed: CP6 {state.get('cp6', '?/?/?')} | Strict {state.get('strict', 'unknown')}",
            timeout_ms=1800,
        )

    def open_dashboard(hub_obj: Any, _icon=None, _item=None):
        try:
            webbrowser.open(f"http://localhost:{hub_obj.config.web_port}")
        except Exception as e:
            logger.warning(f"Failed to open dashboard: {e}")

    def open_mission_control(hub_obj: Any, _icon=None, _item=None):
        if not _launch_mission_control():
            logger.warning(
                "Mission Control executable not found. Set AAS_MISSION_CONTROL_EXE to override."
            )

    def restart_tray(loop: asyncio.AbstractEventLoop, repo_root: Path, runtime_service_context: Dict[str, Any], tray_state: Dict[str, Any], _icon=None, _item=None):
        current = tray_state.get("icon")
        if current is not None:
            try:
                current.stop()
            except Exception as exc:
                logger.warning(f"Failed to stop tray icon: {exc}")
        try:
            start_inline_tray(loop, repo_root, runtime_service_context, tray_state)
        except Exception as exc:
            logger.warning(f"Failed to restart tray: {exc}")

    def quit_hub(_icon=None, _item=None):
        logger.info("Inline tray quit requested; terminating Hub.")
        os._exit(0)

def create_tray_menu(hub_obj: Any, loop: asyncio.AbstractEventLoop, repo_root: Path, runtime_service_context: Dict[str, Any], tray_state: Dict[str, Any]):
    """Creates the pystray menu dynamically."""

    # Helper functions need to be defined within this scope or passed in
    # as they rely on hub_obj or runtime_service_context.
    # For the menu items, we pass partial functions to bind arguments.

    automation_menu = pystray.MenuItem(
        "Automation Center",
        pystray.Menu(
            pystray.MenuItem(lambda _item: _automation_status_line_1(automation_model.get_state()), None, enabled=False),
            pystray.MenuItem(lambda _item: _automation_status_line_2(automation_model.get_state()), None, enabled=False),
            pystray.MenuItem(lambda _item: _automation_status_line_3(automation_model.get_state()), None, enabled=False),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                "Run Matrix Once (steady,observe,cp6-pulse)",
                lambda _item: _run_matrix_once(repo_root),
                visible=lambda _item: _automation_available(automation_model.get_state()),
            ),
            pystray.MenuItem(
                "Run Observe Once",
                lambda _item: _run_observe_once(repo_root),
                visible=lambda _item: _automation_available(automation_model.get_state()),
            ),
            pystray.MenuItem(
                "Run Dispatch-Only Once",
                lambda _item: _run_dispatch_once(repo_root),
                visible=lambda _item: _automation_available(automation_model.get_state()),
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                "Install Preset Schedulers",
                lambda _item: _install_presets(repo_root),
                visible=lambda _item: _automation_available(automation_model.get_state()),
            ),
            pystray.MenuItem(
                "Install Presets (+AtLogon)",
                lambda _item: _install_presets_logon(repo_root),
                visible=lambda _item: _automation_available(automation_model.get_state()),
            ),
            pystray.MenuItem(
                "Remove Preset Schedulers",
                lambda _item: _remove_presets(repo_root),
                visible=lambda _item: _automation_available(automation_model.get_state()),
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Open Automation Logs", lambda _item: _open_automation_logs(repo_root)),
            pystray.MenuItem("Refresh Smart Status", lambda _item: _refresh_automation_now(repo_root)),
        ),
    )

    background_services_menu = pystray.MenuItem(
        "Background Services",
        pystray.Menu(
            pystray.MenuItem(lambda _item: _service_status_line(hub_obj), None, enabled=False),
            pystray.MenuItem(lambda _item: _resource_saver_line(hub_obj), None, enabled=False),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                "Enable Resource Saver (Pause All)",
                lambda _item: _pause_background_services(hub_obj),
                enabled=lambda _item: _service_toggles_available(hub_obj),
            ),
            pystray.MenuItem(
                "Restore Service Defaults",
                lambda _item: _resume_background_services(hub_obj),
                enabled=lambda _item: _service_toggles_available(hub_obj),
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                lambda _item: _service_item_label(
                    "batch_auto_monitor", "Batch Auto Monitor", hub_obj
                ),
                lambda _item: _toggle_batch_service(hub_obj, _item),
                enabled=lambda _item: _service_toggles_available(hub_obj),
                checked=lambda _item: _service_enabled("batch_auto_monitor", True, hub_obj),
            ),
            pystray.MenuItem(
                lambda _item: _service_item_label(
                    "github_loop", "GitHub Poll/Analyze Loop", hub_obj
                ),
                lambda _item: _toggle_github_service(hub_obj, _item),
                enabled=lambda _item: _service_toggles_available(hub_obj),
                checked=lambda _item: _service_enabled("github_loop", True, hub_obj),
            ),
            pystray.MenuItem(
                lambda _item: _service_item_label(
                    "ws_broadcaster", "WebSocket Broadcaster", hub_obj
                ),
                lambda _item: _toggle_ws_service(hub_obj, _item),
                enabled=lambda _item: _service_toggles_available(hub_obj),
                checked=lambda _item: _service_enabled("ws_broadcaster", True, hub_obj),
            ),
            pystray.MenuItem(
                lambda _item: _service_item_label(
                    "maintenance_loop", "Workspace Maintenance Loop", hub_obj
                ),
                lambda _item: _toggle_maintenance_service(hub_obj, _item),
                enabled=lambda _item: _service_toggles_available(hub_obj),
                checked=lambda _item: _service_enabled("maintenance_loop", True, hub_obj),
            ),
        ),
    )

    menu = pystray.Menu(
        pystray.MenuItem("Open Dashboard", lambda _item: open_dashboard(hub_obj)),
        pystray.MenuItem(
            "Open Mission Control",
            lambda _item: open_mission_control(hub_obj),
            visible=lambda _item: _mission_control_available(hub_obj),
        ),
        automation_menu,
        background_services_menu,
        pystray.MenuItem("Restart Tray", lambda _item: restart_tray(loop, repo_root, runtime_service_context, tray_state)),
        pystray.MenuItem("Quit Hub", quit_hub),
    )

    return menu

def init_tray(loop: asyncio.AbstractEventLoop, repo_root: Path, runtime_service_context: Dict[str, Any], hub_obj: Any, tray_state: Dict[str, Any]) -> Optional[Any]:
    """Initializes and starts the system tray icon."""
    if pystray is None:
        logger.warning("Tray UI unavailable (missing pystray/Pillow); continuing without tray UI.")
        return None
    if os.getenv("WSL_DISTRO_NAME"):
        logger.info("Tray skipped: WSL environment detected (no native system tray).")
        return None
    if os.name != "nt":
        if not os.getenv("DISPLAY"):
            logger.info("Tray skipped: no system tray detected (DISPLAY unset).")
            return None

    icon_img = create_inline_tray_icon()
    if not icon_img:
        logger.warning("Inline tray icon could not be created; skipping tray UI.")
        return None

    automation_model = InlineAutomationTrayModel(repo_root, runtime_service_context)
    tray_state["hub"] = hub_obj # Inject hub_obj into tray_state for menu items

    menu = create_tray_menu(hub_obj, loop, repo_root, runtime_service_context, tray_state)

    tray_icon = pystray.Icon("AAS Hub", icon_img, "AAS Hub", menu)
    tray_state["icon"] = tray_icon

    def run_icon():
        try:
            tray_icon.run()
        except Exception as e:
            logger.warning(f"Inline tray terminated: {e}")

    thread = threading.Thread(target=run_icon, daemon=True)
    thread.start()
    logger.info("Inline tray started (single-process mode).")
    return tray_icon
