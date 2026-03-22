from __future__ import annotations

import contextlib
import json
import os
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, Optional

from loguru import logger
from core.process_utils import build_subprocess_kwargs
from core.manager_health_protocol import (
    LifecycleStateMixin,
    LifecycleState,
    StatusPayloadBuilder,
    HealthStatus,
    HealthCheckResult,
)
from core.protocol_manager import ManagerProtocol


class MerlinManager(ManagerProtocol, LifecycleStateMixin):
    """Manage Merlin lifecycle for local development and hub orchestration."""

    def __init__(self, workspace_root: Path | str = "."):
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        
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
        api_url = (
            os.getenv("MERLIN_API_URL", "http://127.0.0.1:8000").rstrip("/")
        )
        self.health_url = os.getenv("MERLIN_API_HEALTH_URL", f"{api_url}/health")
        self.pid_file = Path("artifacts/merlin.pid")
        self.runtime_file = Path("artifacts/merlin_runtime.json")
        self.log_file = Path("artifacts/merlin.log")
        
        self._transition_state(LifecycleState.RUNNING)

    def get_status(self) -> Dict[str, Any]:
        """Get manager status with health protocol compliance."""
        pid = self._read_pid()
        process_alive = self._pid_alive(pid) if pid else False
        health_ok, health_status_code, _ = self._health_check()
        launcher_exists = self.launcher.exists()
        
        # Calculate health status
        if not launcher_exists:
            health_status = HealthStatus.UNHEALTHY
        elif process_alive and health_ok:
            health_status = HealthStatus.HEALTHY
        elif process_alive and not health_ok:
            health_status = HealthStatus.DEGRADED
        else:
            health_status = HealthStatus.DEGRADED
        
        # Build protocol payload
        payload = (
            StatusPayloadBuilder("MerlinManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(health_status)
            .with_metric("process_alive", process_alive)
            .with_metric("health_endpoint_ok", health_ok)
            .with_metric("launcher_exists", launcher_exists)
            .with_metric("pid", pid)
            .build()
        )
        
        # Preserve legacy keys for backward compatibility
        payload.update({
            "type": "MerlinManager",
            "version": "2.0",
            "merlin_root": str(self.merlin_root),
            "launcher": str(self.launcher),
            "health_url": self.health_url,
            "process_alive": process_alive,
            "health_endpoint_ok": health_ok,
        })
        
        return payload
    
    def health_check(self) -> HealthCheckResult:
        """Perform health check on MerlinManager."""
        pid = self._read_pid()
        process_alive = self._pid_alive(pid) if pid else False
        health_ok, health_status_code, _ = self._health_check()
        launcher_exists = self.launcher.exists()
        
        # Determine health status
        if not launcher_exists:
            status = HealthStatus.UNHEALTHY
            is_healthy = False
        elif process_alive and health_ok:
            status = HealthStatus.HEALTHY
            is_healthy = True
        else:
            status = HealthStatus.DEGRADED
            is_healthy = False
        
        return (
            HealthCheckResult(
                status=status,
                is_healthy=is_healthy,
                message=f"Process: {process_alive}, Health: {health_ok}, Launcher: {launcher_exists}"
            )
            .add_check("process_alive", process_alive)
            .add_check("health_endpoint_ok", health_ok)
            .add_check("launcher_exists", launcher_exists)
        )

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

    def _health_check(self, timeout_s: float = 1.5) -> tuple[bool, Optional[int], Optional[str]]:
        request = urllib.request.Request(
            self.health_url,
            method="GET",
            headers={"Accept": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout_s) as response:
                status_code = int(getattr(response, "status", 0))
                return status_code == 200, status_code, None
        except urllib.error.HTTPError as exc:
            return False, int(exc.code), str(exc)
        except Exception as exc:
            return False, None, str(exc)

    def status(self) -> Dict[str, Any]:
        pid = self._read_pid()
        pid_running = bool(pid and self._pid_alive(pid))
        health_ok, health_status, health_error = self._health_check()
        running = bool(pid_running or health_ok)
        if pid_running:
            runtime_source = "pid"
        elif health_ok:
            runtime_source = "health"
        else:
            runtime_source = "none"
        return {
            "available": self.launcher.exists(),
            "running": running,
            "pid": pid,
            "pid_running": pid_running,
            "pid_file": str(self.pid_file),
            "log_file": str(self.log_file),
            "launcher": str(self.launcher),
            "merlin_root": str(self.merlin_root),
            "health_url": self.health_url,
            "health_ok": health_ok,
            "health_status": health_status,
            "health_error": health_error,
            "runtime_source": runtime_source,
            "stale_pid": bool(pid and not pid_running),
        }

    def start(self) -> Dict[str, Any]:
        status = self.status()
        if not status["available"]:
            return {"ok": False, "error": "launcher_missing", "status": status}
        if status["running"]:
            return {
                "ok": True,
                "status": "already_running",
                "pid": status.get("pid"),
                "runtime_source": status.get("runtime_source"),
                "health_url": status.get("health_url"),
            }

        self.log_file.parent.mkdir(parents=True, exist_ok=True)
        self.runtime_file.parent.mkdir(parents=True, exist_ok=True)

        stdout_handle = self.log_file.open("a", encoding="utf-8")
        subprocess_kwargs = build_subprocess_kwargs(detached=True, window_mode="hidden")

        env = os.environ.copy()
        current_pythonpath = env.get("PYTHONPATH", "")
        root_path = str(self.workspace_root.resolve())
        core_path = str((self.workspace_root / "core").resolve())
        merlin_path = str(self.merlin_root.resolve())
        
        paths = [root_path, core_path, merlin_path]
        if current_pythonpath:
            env["PYTHONPATH"] = f"{os.pathsep.join(paths)}{os.pathsep}{current_pythonpath}"
        else:
            env["PYTHONPATH"] = os.pathsep.join(paths)

        logger.info(f"DEBUG: Starting Merlin with PYTHONPATH={env.get('PYTHONPATH')}")
        try:
            process = subprocess.Popen(
                [sys.executable, str(self.launcher)],
                cwd=str(self.merlin_root),
                stdout=stdout_handle,
                stderr=subprocess.STDOUT,
                env=env,
                creationflags=subprocess_kwargs["creationflags"],
                start_new_session=subprocess_kwargs["start_new_session"],
            )
        except Exception as exc:
            logger.error(f"Merlin start failed: {exc}")
            return {"ok": False, "error": str(exc)}
        finally:
            with contextlib.suppress(Exception):
                stdout_handle.close()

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

        # If the launcher exits immediately, treat a healthy API as externally running.
        time.sleep(0.3)
        if process.poll() is not None:
            health_ok, health_status, health_error = self._health_check()
            self._cleanup_pid()
            if health_ok:
                return {
                    "ok": True,
                    "status": "already_running_external",
                    "pid": None,
                    "runtime_source": "health",
                    "health_url": self.health_url,
                    "health_status": health_status,
                }
            return {
                "ok": False,
                "error": "launcher_exited_early",
                "pid": pid,
                "health_url": self.health_url,
                "health_status": health_status,
                "health_error": health_error,
            }

        return {"ok": True, "status": "started", "pid": pid, "health_url": self.health_url}

    def stop(self, force: bool = False, timeout: int = 5) -> Dict[str, Any]:
        pid = self._read_pid()
        if not pid:
            health_ok, health_status, _ = self._health_check()
            if health_ok:
                return {
                    "ok": False,
                    "status": "external_running_unmanaged",
                    "health_url": self.health_url,
                    "health_status": health_status,
                }
            return {"ok": False, "status": "not_running"}
        if not self._pid_alive(pid):
            self._cleanup_pid()
            health_ok, health_status, _ = self._health_check()
            if health_ok:
                return {
                    "ok": False,
                    "status": "external_running_unmanaged",
                    "health_url": self.health_url,
                    "health_status": health_status,
                }
            return {"ok": False, "status": "stale_pid"}

        try:
            if os.name == "nt":
                cmd = ["taskkill", "/PID", str(pid), "/T"]
                if force:
                    cmd.append("/")
                subprocess.run(cmd, check=False, capture_output=True, text=True)
            else:
                try:
                    os.killpg(pid, signal.SIGTERM)
                except Exception:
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
                    try:
                        os.killpg(pid, signal.SIGKILL)
                    except Exception:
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
