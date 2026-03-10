from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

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


class LocalAgentManager(ManagerProtocol, LifecycleStateMixin):
    """Manage the Local Agent Host lifecycle and tunnel control."""

    def __init__(self, hub: Optional[Any] = None, workspace_root: Path | str = "."):
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.hub = hub
        self.workspace_root = Path(workspace_root)
        self.pid_file = Path(
            os.getenv("AAS_LOCAL_AGENT_PID_FILE", "artifacts/local_agent.pid")
        )
        self.runtime_file = Path(
            os.getenv(
                "AAS_LOCAL_AGENT_RUNTIME_FILE", "artifacts/local_agent_runtime.json"
            )
        )
        self.log_file = Path(
            os.getenv("AAS_LOCAL_AGENT_LOG_FILE", "logs/local_agent_host.log")
        )
        self.audit_log_file = Path(
            os.getenv("AAS_LOCAL_AGENT_AUDIT_LOG", "artifacts/local_agent_audit.jsonl")
        )
        self.last_tunnel_status: Optional[Dict[str, Any]] = None
        self._transition_state(LifecycleState.RUNNING)

    def get_status(self) -> Dict[str, Any]:
        """Get protocol-compliant status payload with legacy keys retained."""
        current = self.status(check_http=False)
        process_running = bool(current.get("process_running"))
        available = bool(current.get("available"))

        if not available:
            health_status = HealthStatus.UNHEALTHY
        elif process_running:
            health_status = HealthStatus.HEALTHY
        else:
            health_status = HealthStatus.DEGRADED

        payload = (
            StatusPayloadBuilder("LocalAgentManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(health_status)
            .with_metric("process_running", process_running)
            .with_metric("available", available)
            .with_metric("pid", current.get("pid"))
            .build()
        )

        payload.update(
            {
                "type": "LocalAgentManager",
                "version": "2.0",
                "host": current.get("host"),
                "port": current.get("port"),
                "process_running": process_running,
                "available": available,
                "pid": current.get("pid"),
            }
        )
        return payload

    def health_check(self) -> HealthCheckResult:
        """Return standardized health check result."""
        current = self.status(check_http=True)
        process_running = bool(current.get("process_running"))
        available = bool(current.get("available"))
        reachable = current.get("reachable")

        if not available:
            status = HealthStatus.UNHEALTHY
            is_healthy = False
        elif process_running and reachable is True:
            status = HealthStatus.HEALTHY
            is_healthy = True
        elif process_running:
            status = HealthStatus.DEGRADED
            is_healthy = False
        else:
            status = HealthStatus.DEGRADED
            is_healthy = False

        return (
            HealthCheckResult(
                status=status,
                is_healthy=is_healthy,
                message=(
                    f"available={available}, process_running={process_running}, reachable={reachable}"
                ),
            )
            .add_check("available", available)
            .add_check("process_running", process_running)
            .add_check("reachable", reachable is True)
        )

    def capability_available(self) -> bool:
        plugin_dir = self.workspace_root / "plugins" / "local_agent_host"
        return plugin_dir.exists()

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

    def _cleanup_pid(self) -> None:
        try:
            if self.pid_file.exists():
                self.pid_file.unlink()
        except Exception:
            pass

    @staticmethod
    def _resolve_host(host: Optional[str]) -> str:
        return host or os.getenv("AAS_LOCAL_AGENT_HOST", "127.0.0.1")

    @staticmethod
    def _resolve_port(port: Optional[int]) -> int:
        raw = port or os.getenv("AAS_LOCAL_AGENT_PORT", "8031")
        return int(raw)

    @staticmethod
    def _resolve_token(token: Optional[str]) -> Optional[str]:
        if token:
            return token
        return os.getenv("AAS_LOCAL_AGENT_TOKEN") or None

    @staticmethod
    def _auth_headers(token: Optional[str]) -> Dict[str, str]:
        if not token:
            return {}
        return {"Authorization": f"Bearer {token}"}

    @staticmethod
    def _extract_tunnel_url(payload: Any) -> Optional[str]:
        if not isinstance(payload, dict):
            return None
        return payload.get("url") or payload.get("public_url")

    @staticmethod
    def _resolve_roots(roots: Optional[str]) -> Optional[str]:
        if roots:
            return roots
        return os.getenv("AAS_LOCAL_AGENT_ROOTS") or None

    def _base_url(self, host: Optional[str], port: Optional[int]) -> str:
        return f"http://{self._resolve_host(host)}:{self._resolve_port(port)}"

    def _request_json(
        self,
        method: str,
        url: str,
        payload: Optional[Dict[str, Any]] = None,
        token: Optional[str] = None,
        timeout: float = 2.0,
    ) -> Tuple[bool, Dict[str, Any]]:
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers: Dict[str, str] = {"Accept": "application/json"}
        if payload is not None:
            headers["Content-Type"] = "application/json"
        headers.update(self._auth_headers(token))
        request = Request(url, data=data, headers=headers, method=method)
        try:
            with urlopen(request, timeout=timeout) as resp:
                body = resp.read()
            if not body:
                return True, {}
            return True, json.loads(body.decode("utf-8"))
        except HTTPError as exc:
            try:
                detail = exc.read().decode("utf-8")
            except Exception:
                detail = str(exc)
            return False, {"error": f"HTTP {exc.code}", "detail": detail}
        except URLError as exc:
            return False, {"error": str(getattr(exc, "reason", exc))}
        except Exception as exc:
            return False, {"error": str(exc)}

    def _audit(self, event: str, payload: Dict[str, Any]) -> None:
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event": event,
            "payload": payload,
        }
        try:
            self.audit_log_file.parent.mkdir(parents=True, exist_ok=True)
            with self.audit_log_file.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record) + "\n")
        except Exception as exc:
            logger.warning(f"Failed to write local agent audit log: {exc}")

    def validate_tunnel_security(
        self, token: Optional[str] = None, roots: Optional[str] = None
    ) -> Tuple[bool, str]:
        resolved_token = self._resolve_token(token)
        resolved_roots = self._resolve_roots(roots)
        if not resolved_token:
            return False, "missing_token"
        if not resolved_roots:
            return False, "missing_roots"
        return True, "ok"

    def record_tunnel_status(
        self, provider: Optional[str], status: str, url: Optional[str] = None
    ) -> Dict[str, Any]:
        payload = {"provider": provider or "unknown", "status": status, "url": url}
        self.last_tunnel_status = payload
        self._audit("tunnel_status", payload)
        return payload

    def _wait_for_ready(
        self,
        host: Optional[str],
        port: Optional[int],
        timeout: float,
        token: Optional[str] = None,
    ) -> bool:
        deadline = time.time() + timeout
        url = f"{self._base_url(host, port)}/health"
        while time.time() < deadline:
            ok, _ = self._request_json("GET", url, token=token, timeout=1.0)
            if ok:
                return True
            time.sleep(0.4)
        return False

    def status(
        self,
        host: Optional[str] = None,
        port: Optional[int] = None,
        token: Optional[str] = None,
        check_http: bool = True,
    ) -> Dict[str, Any]:
        pid = self._read_pid()
        running = bool(pid and self._pid_alive(pid))
        reachable = None
        if check_http:
            url = f"{self._base_url(host, port)}/health"
            ok, _ = self._request_json("GET", url, token=token, timeout=1.0)
            reachable = ok
        result = {
            "host": self._resolve_host(host),
            "port": self._resolve_port(port),
            "pid": pid,
            "process_running": running,
            "reachable": reachable,
            "pid_file": str(self.pid_file),
            "runtime_file": str(self.runtime_file),
            "log_file": str(self.log_file),
            "stale_pid": bool(pid and not running),
            "available": self.capability_available(),
            "last_tunnel_status": self.last_tunnel_status,
        }
        result["status"] = "running" if running else "stopped"
        return result

    def start(
        self,
        host: Optional[str] = None,
        port: Optional[int] = None,
        token: Optional[str] = None,
        python_exe: Optional[str] = None,
        log_file: Optional[str | Path] = None,
        detached: bool = True,
        wait: bool = False,
        wait_timeout: float = 10.0,
        env_overrides: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        status = self.status(host=host, port=port, token=token, check_http=False)
        if not status.get("available"):
            result = {"ok": False, "status": "unavailable", "reason": "plugin_missing"}
            self._audit("start_failed", result)
            return result
        if status["process_running"]:
            result = {"ok": True, "status": "already_running", "pid": status["pid"]}
            self._audit("start", result)
            return result

        host_value = status["host"]
        port_value = status["port"]
        python_exe = python_exe or os.getenv("AAS_LOCAL_AGENT_PYTHON") or sys.executable

        target_log = Path(log_file) if log_file else self.log_file
        target_log.parent.mkdir(parents=True, exist_ok=True)
        self.pid_file.parent.mkdir(parents=True, exist_ok=True)
        self.runtime_file.parent.mkdir(parents=True, exist_ok=True)

        env = os.environ.copy()
        env["AAS_LOCAL_AGENT_HOST"] = host_value
        env["AAS_LOCAL_AGENT_PORT"] = str(port_value)
        resolved_token = self._resolve_token(token)
        if resolved_token:
            env["AAS_LOCAL_AGENT_TOKEN"] = resolved_token
        if env_overrides:
            for key, value in env_overrides.items():
                if value is None:
                    continue
                env[key] = str(value)

        cmd = [
            python_exe,
            "-m",
            "plugins.local_agent_host.cli",
            "serve",
            "--host",
            host_value,
            "--port",
            str(port_value),
        ]

        subprocess_kwargs = build_subprocess_kwargs(detached=detached)

        try:
            with target_log.open("a", encoding="utf-8") as log_handle:
                process = subprocess.Popen(
                    cmd,
                    cwd=str(self.workspace_root),
                    env=env,
                    stdout=log_handle,
                    stderr=subprocess.STDOUT,
                    creationflags=subprocess_kwargs["creationflags"],
                    start_new_session=subprocess_kwargs["start_new_session"],
                )
        except Exception as exc:
            logger.error(f"Local agent start failed: {exc}")
            result = {"ok": False, "error": str(exc)}
            self._audit("start_failed", result)
            return result

        pid = process.pid
        self.pid_file.write_text(str(pid), encoding="utf-8")
        self.runtime_file.write_text(
            json.dumps(
                {
                    "pid": pid,
                    "started_at": time.time(),
                    "python": python_exe,
                    "host": host_value,
                    "port": port_value,
                    "cwd": str(self.workspace_root),
                },
                indent=2,
            ),
            encoding="utf-8",
        )

        ready = True
        if wait:
            ready = self._wait_for_ready(
                host_value, port_value, wait_timeout, token=token
            )

        result = {
            "ok": True,
            "status": "started",
            "pid": pid,
            "host": host_value,
            "port": port_value,
            "ready": ready,
            "log_file": str(target_log),
        }
        self._audit("start", result)
        return result

    def stop(self, force: bool = False, timeout: float = 5.0) -> Dict[str, Any]:
        pid = self._read_pid()
        if not pid:
            result = {"ok": False, "status": "not_running"}
            self._audit("stop", result)
            return result
        if not self._pid_alive(pid):
            self._cleanup_pid()
            result = {"ok": False, "status": "stale_pid", "pid": pid}
            self._audit("stop", result)
            return result

        try:
            if os.name == "nt":
                cmd = ["taskkill", "/PID", str(pid), "/T"]
                if force:
                    cmd.append("/F")
                subprocess.run(cmd, check=False, capture_output=True, text=True)
            else:
                os.kill(pid, signal.SIGTERM)
        except Exception as exc:
            logger.error(f"Local agent stop failed: {exc}")
            result = {"ok": False, "error": str(exc)}
            self._audit("stop_failed", result)
            return result

        waited = 0.0
        while waited < timeout and self._pid_alive(pid):
            time.sleep(0.5)
            waited += 0.5

        if self._pid_alive(pid) and force:
            try:
                if os.name == "nt":
                    subprocess.run(
                        ["taskkill", "/PID", str(pid), "/T", "/F"],
                        check=False,
                        capture_output=True,
                        text=True,
                    )
                else:
                    os.kill(pid, signal.SIGKILL)
            except Exception as exc:
                logger.error(f"Local agent force stop failed: {exc}")
                return {"ok": False, "error": str(exc)}

        self._cleanup_pid()
        result = {"ok": True, "status": "stopped", "pid": pid}
        self._audit("stop", result)
        return result

    def restart(
        self,
        host: Optional[str] = None,
        port: Optional[int] = None,
        token: Optional[str] = None,
        python_exe: Optional[str] = None,
        log_file: Optional[str | Path] = None,
        detached: bool = True,
        wait: bool = False,
        wait_timeout: float = 10.0,
        env_overrides: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        self.stop(force=False)
        result = self.start(
            host=host,
            port=port,
            token=token,
            python_exe=python_exe,
            log_file=log_file,
            detached=detached,
            wait=wait,
            wait_timeout=wait_timeout,
            env_overrides=env_overrides,
        )
        self._audit("restart", result)
        return result

    def info(
        self,
        host: Optional[str] = None,
        port: Optional[int] = None,
        token: Optional[str] = None,
    ) -> Dict[str, Any]:
        url = f"{self._base_url(host, port)}/system/info"
        ok, payload = self._request_json("GET", url, token=self._resolve_token(token))
        if ok:
            return payload
        return {"ok": False, **payload}

    def tunnel_start(
        self,
        provider: Optional[str] = None,
        funnel: Optional[bool] = None,
        host: Optional[str] = None,
        port: Optional[int] = None,
        token: Optional[str] = None,
        roots: Optional[str] = None,
        require_security: bool = True,
    ) -> Dict[str, Any]:
        if not self.capability_available():
            result = {"ok": False, "status": "unavailable", "reason": "plugin_missing"}
            self._audit("tunnel_start_failed", result)
            return result
        if require_security:
            secure, reason = self.validate_tunnel_security(token=token, roots=roots)
            if not secure:
                result = {"ok": False, "status": "security_required", "reason": reason}
                self._audit("tunnel_start_denied", result)
                return result
        status = self.status(host=host, port=port, token=token, check_http=True)
        if status.get("reachable") is False:
            result = {"ok": False, "status": "unavailable", "reason": "host_down"}
            self._audit("tunnel_start_failed", result)
            return result
        payload: Dict[str, Any] = {"provider": provider}
        if funnel is not None:
            payload["funnel"] = funnel
        url = f"{self._base_url(host, port)}/tunnel/start"
        ok, data = self._request_json(
            "POST", url, payload=payload, token=self._resolve_token(token)
        )
        if ok:
            result = (
                {"ok": True, **data}
                if isinstance(data, dict)
                else {"ok": True, "data": data}
            )
            self.record_tunnel_status(
                provider, "active", self._extract_tunnel_url(result)
            )
            return result
        result = {"ok": False, **data}
        self._audit("tunnel_start_failed", result)
        return result

    def tunnel_stop(
        self,
        host: Optional[str] = None,
        port: Optional[int] = None,
        token: Optional[str] = None,
    ) -> Dict[str, Any]:
        url = f"{self._base_url(host, port)}/tunnel/stop"
        ok, data = self._request_json(
            "POST", url, payload={}, token=self._resolve_token(token)
        )
        if ok:
            result = (
                {"ok": True, **data}
                if isinstance(data, dict)
                else {"ok": True, "data": data}
            )
            self.record_tunnel_status(None, "stopped", self._extract_tunnel_url(result))
            return result
        result = {"ok": False, **data}
        self._audit("tunnel_stop_failed", result)
        return result

    def tunnel_status(
        self,
        host: Optional[str] = None,
        port: Optional[int] = None,
        token: Optional[str] = None,
    ) -> Dict[str, Any]:
        url = f"{self._base_url(host, port)}/tunnel/status"
        ok, data = self._request_json("GET", url, token=self._resolve_token(token))
        if ok:
            result = (
                {"ok": True, **data}
                if isinstance(data, dict)
                else {"ok": True, "data": data}
            )
            self.record_tunnel_status(
                data.get("provider") if isinstance(data, dict) else None,
                "active",
                self._extract_tunnel_url(data),
            )
            return result
        result = {"ok": False, **data}
        self._audit("tunnel_status_failed", result)
        return result

    def health_summary(
        self, host: Optional[str] = None, port: Optional[int] = None
    ) -> Dict[str, Any]:
        status = self.status(host=host, port=port, check_http=True)
        reachable = status.get("reachable")
        if reachable is True:
            health = "healthy"
        elif reachable is False:
            health = "down"
        else:
            health = "unknown"
        return {
            "status": health,
            "host": status.get("host"),
            "port": status.get("port"),
            "reachable": reachable,
            "process_running": status.get("process_running"),
            "pid": status.get("pid"),
        }
