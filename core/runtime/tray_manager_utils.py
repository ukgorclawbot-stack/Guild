import os
import sys
import subprocess
import webbrowser
from pathlib import Path
from typing import Optional, Any
from loguru import logger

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

    root = Path(__file__).resolve().parent.parent.parent # core/runtime/tray_manager_utils -> core/runtime -> core -> project_root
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
