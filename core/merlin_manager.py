from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional

from loguru import logger
from core.process_utils import build_subprocess_kwargs


class MerlinManager:
    """Manage Merlin lifecycle for local development and hub orchestration."""

    def __init__(self, workspace_root: Path | str = "."):
        self.workspace_root = Path(workspace_root)
        merlin_root = os.getenv("MERLIN_ROOT")
        launcher_path = os.getenv("MERLIN_LAUNCHER")
        self.merlin_root = (
            Path(merlin_root) if merlin_root else self.workspace_root / "Merlin"
        )
        self.launcher = (
            Path(launcher_path)
            if launcher_path
            else self.merlin_root / "merlin_launcher.py"
        )
        self.pid_file = Path("artifacts/merlin.pid")
        self.runtime_file = Path("artifacts/merlin_runtime.json")
        self.log_file = Path("artifacts/merlin.log")

    def _pid_alive(self, pid: int) -> bool:
        try:
            if os.name == "nt":
                import ctypes

                PROCESS_QUERY_INFORMATION = 0x0400
                PROCESS_VM_READ = 0x0010
                handle = ctypes.windll.kernel32.OpenProcess(
                    PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid
                )
                if handle == 0:
                    return False
                ctypes.windll.kernel32.CloseHandle(handle)
                return True
            os.kill(pid, 0)
            return True
        except Exception:
            return False

    def _read_pid(self) -> Optional[int]:
        if not self.pid_file.exists():
            return None
        try:
            raw = self.pid_file.read_text(encoding="utf-8").strip()
            return int(raw)
        except Exception:
            return None

    def status(self) -> Dict[str, Any]:
        pid = self._read_pid()
        running = bool(pid and self._pid_alive(pid))
        return {
            "available": self.launcher.exists(),
            "running": running,
            "pid": pid,
            "pid_file": str(self.pid_file),
            "log_file": str(self.log_file),
            "launcher": str(self.launcher),
            "merlin_root": str(self.merlin_root),
            "stale_pid": bool(pid and not running),
        }

    def start(self) -> Dict[str, Any]:
        status = self.status()
        if not status["available"]:
            return {"ok": False, "error": "launcher_missing", "status": status}
        if status["running"]:
            return {"ok": True, "status": "already_running", "pid": status["pid"]}

        self.log_file.parent.mkdir(parents=True, exist_ok=True)
        self.runtime_file.parent.mkdir(parents=True, exist_ok=True)

        stdout_handle = self.log_file.open("a", encoding="utf-8")
        subprocess_kwargs = build_subprocess_kwargs(detached=True)

        try:
            process = subprocess.Popen(
                [sys.executable, str(self.launcher)],
                cwd=str(self.merlin_root),
                stdout=stdout_handle,
                stderr=subprocess.STDOUT,
                creationflags=subprocess_kwargs["creationflags"],
                start_new_session=subprocess_kwargs["start_new_session"],
            )
        except Exception as exc:
            logger.error(f"Merlin start failed: {exc}")
            return {"ok": False, "error": str(exc)}

        pid = process.pid
        self.pid_file.write_text(str(pid), encoding="utf-8")
        self.runtime_file.write_text(
            json.dumps(
                {
                    "pid": pid,
                    "started_at": time.time(),
                    "launcher": str(self.launcher),
                    "cwd": str(self.merlin_root),
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        return {"ok": True, "status": "started", "pid": pid}

    def stop(self, force: bool = False, timeout: int = 5) -> Dict[str, Any]:
        pid = self._read_pid()
        if not pid:
            return {"ok": False, "status": "not_running"}
        if not self._pid_alive(pid):
            self._cleanup_pid()
            return {"ok": False, "status": "stale_pid"}

        try:
            if os.name == "nt":
                cmd = ["taskkill", "/PID", str(pid), "/T"]
                if force:
                    cmd.append("/")
                subprocess.run(cmd, check=False, capture_output=True, text=True)
            else:
                os.kill(pid, signal.SIGTERM)
        except Exception as exc:
            logger.error(f"Merlin stop failed: {exc}")
            return {"ok": False, "error": str(exc)}

        waited = 0
        while waited < timeout and self._pid_alive(pid):
            time.sleep(0.5)
            waited += 0.5

        if self._pid_alive(pid) and force:
            try:
                if os.name == "nt":
                    subprocess.run(
                        ["taskkill", "/PID", str(pid), "/T", "/"],
                        check=False,
                        capture_output=True,
                        text=True,
                    )
                else:
                    os.kill(pid, signal.SIGKILL)
            except Exception as exc:
                logger.error(f"Merlin force stop failed: {exc}")
                return {"ok": False, "error": str(exc)}

        self._cleanup_pid()
        return {"ok": True, "status": "stopped", "pid": pid}

    def restart(self) -> Dict[str, Any]:
        self.stop(force=False)
        return self.start()

    def _cleanup_pid(self) -> None:
        try:
            if self.pid_file.exists():
                self.pid_file.unlink()
        except Exception:
            pass
