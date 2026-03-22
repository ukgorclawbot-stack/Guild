"""
Tray Application Support — extracted from hub.py.

Contains Mission Control launcher helpers and the InlineAutomationTrayModel
that caches CP5/CP6 + scheduler posture for inline tray menus.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from loguru import logger


# ---------------------------------------------------------------------------
# Mission Control helpers
# ---------------------------------------------------------------------------


def _resolve_mission_control_exe() -> Optional[Path]:
    override = os.getenv("AAS_MISSION_CONTROL_EXE")
    if override:
        path = Path(override).expanduser()
        if path.exists():
            return path

    root = Path(__file__).resolve().parent.parent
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
        candidates.append(
            base_path / "AAS Mission Control" / "AAS Mission Control.exe"
        )
        candidates.append(
            base_path / "AAS Mission Control" / "aas-mission-control.exe"
        )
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


# ---------------------------------------------------------------------------
# Inline automation tray model
# ---------------------------------------------------------------------------


class InlineAutomationTrayModel:
    """Caches CP5/CP6 + scheduler posture for inline tray menus."""

    REFRESH_SECONDS = 12
    PRESET_TASKS = (
        "AAS_CP56_SteadyMatrix_15m",
        "AAS_CP56_ObserveLoop_5m",
        "AAS_CP56_DispatchOnly_20m",
    )

    def __init__(self, repo_root: Path):
        self.repo_root = repo_root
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
