from __future__ import annotations

import json
import os
import signal
import subprocess
import time
import base64
import re
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from loguru import logger

from core.process_utils import build_subprocess_kwargs


class OpencodeManager:
    """Manage a long-lived `opencode serve` process for AAS.

    AAS owns side effects (process lifecycle, patch apply, tests).
    OpenCode is treated as an advisor and is accessed over HTTP/SSE.
    """

    def __init__(self, workspace_root: Path | str = "."):
        self.workspace_root = Path(workspace_root)

        self.pid_file = Path(
            os.getenv("AAS_OPENCODE_PID_FILE", "artifacts/opencode.pid")
        )
        self.runtime_file = Path(
            os.getenv("AAS_OPENCODE_RUNTIME_FILE", "artifacts/opencode_runtime.json")
        )
        self.log_file = Path(os.getenv("AAS_OPENCODE_LOG_FILE", "logs/opencode.log"))

    @staticmethod
    def _resolve_host(host: Optional[str]) -> str:
        return host or os.getenv("AAS_OPENCODE_HOST", "127.0.0.1")

    @staticmethod
    def _resolve_port(port: Optional[int]) -> int:
        raw = port or os.getenv("AAS_OPENCODE_PORT", "4096")
        return int(raw)

    @staticmethod
    def _resolve_bin(bin_path: Optional[str]) -> str:
        return (bin_path or os.getenv("AAS_OPENCODE_BIN") or "opencode").strip()

    @staticmethod
    def _resolve_bin_exec(bin_path: Optional[str]) -> Optional[str]:
        import shutil

        resolved = OpencodeManager._resolve_bin(bin_path)
        found = shutil.which(resolved)
        if found:
            return OpencodeManager._prefer_native_opencode_exe(found)
        if Path(resolved).exists():
            return OpencodeManager._prefer_native_opencode_exe(str(Path(resolved)))
        return None

    @staticmethod
    def _prefer_native_opencode_exe(path_value: str) -> str:
        path = Path(path_value)
        if path.suffix.lower() != ".cmd":
            return str(path)

        base_dir = path.parent
        candidates = [
            base_dir
            / "node_modules"
            / "opencode-ai"
            / "node_modules"
            / "opencode-windows-x64"
            / "bin"
            / "opencode.exe",
            base_dir
            / "node_modules"
            / "opencode-ai"
            / "node_modules"
            / "opencode-windows-x64-baseline"
            / "bin"
            / "opencode.exe",
        ]
        for candidate in candidates:
            if candidate.exists():
                return str(candidate)
        return str(path)

    def _base_url(self, host: Optional[str], port: Optional[int]) -> str:
        return f"http://{self._resolve_host(host)}:{self._resolve_port(port)}"

    @staticmethod
    def _resolve_basic_auth() -> Optional[Tuple[str, str]]:
        password = (
            os.getenv("AAS_OPENCODE_SERVER_PASSWORD")
            or os.getenv("OPENCODE_SERVER_PASSWORD")
            or ""
        ).strip()
        if not password:
            return None
        username = (
            os.getenv("AAS_OPENCODE_SERVER_USERNAME")
            or os.getenv("OPENCODE_SERVER_USERNAME")
            or "opencode"
        ).strip() or "opencode"
        return username, password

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

    def _pid_from_port(self, host: Optional[str], port: Optional[int]) -> Optional[int]:
        host_value = self._resolve_host(host)
        port_value = self._resolve_port(port)
        try:
            proc = subprocess.run(
                ["netstat", "-ano"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="ignore",
                check=False,
            )
        except Exception:
            return None
        if proc.returncode != 0:
            return None

        patterns = [f":{port_value}"]
        if host_value in {"127.0.0.1", "localhost"}:
            patterns.extend([f"127.0.0.1:{port_value}", f"0.0.0.0:{port_value}"])

        for line in proc.stdout.splitlines():
            if "LISTENING" not in line.upper():
                continue
            if not any(token in line for token in patterns):
                continue
            fields = re.split(r"\s+", line.strip())
            if not fields:
                continue
            raw_pid = fields[-1]
            try:
                return int(raw_pid)
            except Exception:
                continue
        return None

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

    def _request_json(
        self,
        method: str,
        url: str,
        payload: Optional[Dict[str, Any]] = None,
        timeout: float = 1.0,
        directory: Optional[str] = None,
    ) -> Tuple[bool, Dict[str, Any]]:
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {"Accept": "application/json"}
        if payload is not None:
            headers["Content-Type"] = "application/json"
        auth = self._resolve_basic_auth()
        if auth:
            token = base64.b64encode(f"{auth[0]}:{auth[1]}".encode("utf-8")).decode(
                "ascii"
            )
            headers["Authorization"] = f"Basic {token}"
        # Mirror SDK behavior: directory is conveyed via header.
        if directory:
            headers["x-opencode-directory"] = directory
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

    def capability_available(self, bin_path: Optional[str] = None) -> bool:
        return bool(self._resolve_bin_exec(bin_path))

    def status(
        self,
        host: Optional[str] = None,
        port: Optional[int] = None,
        check_http: bool = True,
        directory: Optional[str] = None,
    ) -> Dict[str, Any]:
        recorded_pid = self._read_pid()
        pid = recorded_pid
        running = bool(pid and self._pid_alive(pid))
        url = f"{self._base_url(host, port)}/global/health"

        reachable = None
        health: Optional[Dict[str, Any]] = None
        if check_http:
            ok, payload = self._request_json(
                "GET", url, timeout=0.8, directory=directory
            )
            reachable = ok
            health = payload if ok else None

        if not running and reachable is True:
            listener_pid = self._pid_from_port(host, port)
            if listener_pid:
                pid = listener_pid
                running = self._pid_alive(listener_pid)
                if running and listener_pid != recorded_pid:
                    try:
                        self.pid_file.parent.mkdir(parents=True, exist_ok=True)
                        self.pid_file.write_text(str(listener_pid), encoding="utf-8")
                    except Exception:
                        pass

        result: Dict[str, Any] = {
            "host": self._resolve_host(host),
            "port": self._resolve_port(port),
            "base_url": self._base_url(host, port),
            "pid": pid,
            "process_running": running,
            "reachable": reachable,
            "health": health,
            "pid_file": str(self.pid_file),
            "runtime_file": str(self.runtime_file),
            "log_file": str(self.log_file),
            "stale_pid": bool(recorded_pid and not self._pid_alive(recorded_pid)),
            "available": self.capability_available(),
        }
        result["status"] = "running" if running else "stopped"
        return result

    def _wait_for_ready(
        self,
        host: str,
        port: int,
        timeout: float,
        directory: Optional[str] = None,
    ) -> bool:
        deadline = time.time() + timeout
        url = f"{self._base_url(host, port)}/global/health"
        while time.time() < deadline:
            ok, _ = self._request_json("GET", url, timeout=0.8, directory=directory)
            if ok:
                return True
            time.sleep(0.4)
        return False

    def start(
        self,
        host: Optional[str] = None,
        port: Optional[int] = None,
        opencode_bin: Optional[str] = None,
        detached: bool = True,
        wait: bool = False,
        wait_timeout: float = 10.0,
        env_overrides: Optional[Dict[str, str]] = None,
        directory: Optional[str] = None,
    ) -> Dict[str, Any]:
        bin_exec = self._resolve_bin_exec(opencode_bin)
        if not bin_exec:
            return {"ok": False, "status": "unavailable", "reason": "binary_missing"}

        status = self.status(host=host, port=port, check_http=False)
        if status.get("process_running"):
            return {"ok": True, "status": "already_running", "pid": status.get("pid")}

        host_value = status["host"]
        port_value = status["port"]
        self.pid_file.parent.mkdir(parents=True, exist_ok=True)
        self.runtime_file.parent.mkdir(parents=True, exist_ok=True)
        self.log_file.parent.mkdir(parents=True, exist_ok=True)

        env = os.environ.copy()
        log_level = os.getenv("AAS_OPENCODE_LOG_LEVEL")
        if log_level:
            env["OPENCODE_LOG_LEVEL"] = str(log_level)
        if env_overrides:
            for key, value in env_overrides.items():
                if value is None:
                    continue
                env[key] = str(value)

        cmd = [
            bin_exec,
            "serve",
            "--hostname",
            host_value,
            "--port",
            str(port_value),
        ]

        subprocess_kwargs = build_subprocess_kwargs(detached=detached)
        try:
            with self.log_file.open("a", encoding="utf-8") as log_handle:
                process = subprocess.Popen(
                    cmd,
                    cwd=str(self.workspace_root),
                    env=env,
                    stdout=log_handle,
                    stderr=subprocess.STDOUT,
                    creationflags=int(subprocess_kwargs["creationflags"]),
                    start_new_session=bool(subprocess_kwargs["start_new_session"]),
                )
        except Exception as exc:
            logger.error(f"OpenCode start failed: {exc}")
            return {"ok": False, "error": str(exc)}

        pid = process.pid
        self.pid_file.write_text(str(pid), encoding="utf-8")
        self.runtime_file.write_text(
            json.dumps(
                {
                    "pid": pid,
                    "started_at": time.time(),
                    "bin": bin_exec,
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
                host_value, port_value, wait_timeout, directory=directory
            )
            if ready:
                listener_pid = self._pid_from_port(host_value, port_value)
                if listener_pid and self._pid_alive(listener_pid):
                    pid = listener_pid
                    try:
                        self.pid_file.write_text(str(pid), encoding="utf-8")
                    except Exception:
                        pass

        return {
            "ok": True,
            "status": "started",
            "pid": pid,
            "host": host_value,
            "port": port_value,
            "ready": ready,
            "log_file": str(self.log_file),
        }

    def stop(self, force: bool = False, timeout: float = 5.0) -> Dict[str, Any]:
        pid = self._read_pid()
        if not pid:
            pid = self._pid_from_port(None, None)
            if not pid:
                return {"ok": False, "status": "not_running"}
        if not self._pid_alive(pid):
            listener_pid = self._pid_from_port(None, None)
            if listener_pid and self._pid_alive(listener_pid):
                pid = listener_pid
            else:
                self._cleanup_pid()
                return {"ok": False, "status": "stale_pid", "pid": pid}

        try:
            if os.name == "nt":
                cmd = ["taskkill", "/PID", str(pid), "/T"]
                if force:
                    cmd.append("/F")
                subprocess.run(cmd, check=False, capture_output=True, text=True)
            else:
                os.kill(pid, signal.SIGTERM)
        except Exception as exc:
            logger.error(f"OpenCode stop failed: {exc}")
            return {"ok": False, "error": str(exc)}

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
                logger.error(f"OpenCode force stop failed: {exc}")
                return {"ok": False, "error": str(exc)}

        if self._pid_alive(pid):
            return {"ok": False, "status": "stop_timeout", "pid": pid}

        self._cleanup_pid()
        return {"ok": True, "status": "stopped", "pid": pid}

    def restart(
        self,
        host: Optional[str] = None,
        port: Optional[int] = None,
        opencode_bin: Optional[str] = None,
        detached: bool = True,
        wait: bool = False,
        wait_timeout: float = 10.0,
        env_overrides: Optional[Dict[str, str]] = None,
        directory: Optional[str] = None,
    ) -> Dict[str, Any]:
        self.stop(force=False)
        return self.start(
            host=host,
            port=port,
            opencode_bin=opencode_bin,
            detached=detached,
            wait=wait,
            wait_timeout=wait_timeout,
            env_overrides=env_overrides,
            directory=directory,
        )
