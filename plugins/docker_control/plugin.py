"""Docker control plugin with optional local agent execution."""

from __future__ import annotations

import json
import os
import shlex
import subprocess
from pathlib import Path
from typing import Any, Dict, Optional, List

import requests
from loguru import logger


class DockerControlPlugin:
    id = "docker_control"
    version = "0.1.0"
    capabilities = [
        "docker.status",
        "docker.ps",
        "docker.logs",
        "docker.images",
        "docker.inspect",
        "docker.exec",
        "docker.stats",
        "docker.compose.up",
        "docker.compose.down",
        "docker.compose.ps",
        "docker.compose.logs",
        "docker.compose.build",
        "docker.compose.pull",
    ]

    def __init__(self, hub: Optional[Any] = None) -> None:
        self.hub = hub
        self._root = Path(__file__).resolve().parents[2]
        self._docker_script = self._root / "scripts" / "docker.sh"

    def commands(self) -> Dict[str, Any]:
        return {
            "docker.status": self.status,
            "docker.ps": self.ps,
            "docker.logs": self.logs,
            "docker.images": self.images,
            "docker.inspect": self.inspect,
            "docker.exec": self.exec_command,
            "docker.stats": self.stats,
            "docker.compose.up": self.compose_up,
            "docker.compose.down": self.compose_down,
            "docker.compose.ps": self.compose_ps,
            "docker.compose.logs": self.compose_logs,
            "docker.compose.build": self.compose_build,
            "docker.compose.pull": self.compose_pull,
        }

    def status(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        payload = payload or {}
        result = self._run_docker(["version", "--format", "{{json .}}"], payload)
        self._attach_parsed_json(result)
        return {"ok": result["ok"], "result": result}

    def ps(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        payload = payload or {}
        args = ["ps", "--format", "{{json .}}"]
        if payload.get("all"):
            args.insert(1, "-a")
        result = self._run_docker(args, payload)
        self._attach_parsed_json_lines(result)
        return {"ok": result["ok"], "result": result}

    def logs(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        payload = payload or {}
        container = payload.get("container")
        if not container:
            return {"ok": False, "error": "container required"}
        tail = str(payload.get("tail", "200"))
        args = ["logs", "--tail", tail, container]
        since = payload.get("since")
        if since:
            args.insert(1, str(since))
            args.insert(1, "--since")
        if payload.get("timestamps"):
            args.insert(1, "--timestamps")
        if payload.get("follow"):
            args.insert(1, "-f")
        result = self._run_docker(args, payload, timeout=60)
        return {"ok": result["ok"], "result": result}

    def images(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        payload = payload or {}
        args = ["images", "--format", "{{json .}}"]
        if payload.get("all"):
            args.insert(1, "-a")
        result = self._run_docker(args, payload)
        self._attach_parsed_json_lines(result)
        return {"ok": result["ok"], "result": result}

    def inspect(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        payload = payload or {}
        targets = payload.get("targets") or payload.get("target")
        items: List[str] = []
        if isinstance(targets, list):
            items = [str(t) for t in targets if t]
        elif targets:
            items = [str(targets)]
        if not items:
            return {"ok": False, "error": "target required"}
        args = ["inspect", *items]
        result = self._run_docker(args, payload, timeout=60)
        self._attach_parsed_json(result)
        return {"ok": result["ok"], "result": result}

    def exec_command(
        self, payload: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        payload = payload or {}
        container = payload.get("container")
        if not container:
            return {"ok": False, "error": "container required"}
        cmd = payload.get("cmd") or payload.get("command")
        if not cmd:
            return {"ok": False, "error": "cmd required"}
        args = ["exec"]
        if payload.get("interactive"):
            args.append("-i")
        if payload.get("tty"):
            args.append("-t")
        user = payload.get("user")
        if user:
            args.extend(["-u", str(user)])
        workdir = payload.get("workdir")
        if workdir:
            args.extend(["-w", str(workdir)])
        env = payload.get("env")
        if isinstance(env, dict):
            for key, value in env.items():
                args.extend(["-e", f"{key}={value}"])
        elif isinstance(env, list):
            for entry in env:
                if entry:
                    args.extend(["-e", str(entry)])
        args.append(str(container))
        if isinstance(cmd, list):
            args.extend([str(item) for item in cmd if item])
        else:
            try:
                args.extend(shlex.split(str(cmd)))
            except ValueError as exc:
                return {"ok": False, "error": f"invalid cmd: {exc}"}
        result = self._run_docker(args, payload, timeout=60)
        return {"ok": result["ok"], "result": result}

    def stats(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        payload = payload or {}
        args = ["stats", "--no-stream", "--format", "{{json .}}"]
        if payload.get("all"):
            args.insert(1, "--all")
        result = self._run_docker(args, payload, timeout=30)
        self._attach_parsed_json_lines(result)
        return {"ok": result["ok"], "result": result}

    def compose_up(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        payload = payload or {}
        args = self._compose_args(payload)
        args.extend(["up"])
        if payload.get("detach", True):
            args.append("-d")
        args.extend(self._services(payload))
        result = self._run_docker(args, payload, timeout=120)
        return {"ok": result["ok"], "result": result}

    def compose_down(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        payload = payload or {}
        args = self._compose_args(payload)
        args.append("down")
        result = self._run_docker(args, payload, timeout=120)
        return {"ok": result["ok"], "result": result}

    def compose_ps(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        payload = payload or {}
        args = self._compose_args(payload)
        args.extend(["ps"])
        result = self._run_docker(args, payload)
        return {"ok": result["ok"], "result": result}

    def compose_logs(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        payload = payload or {}
        args = self._compose_args(payload)
        args.append("logs")
        if payload.get("follow"):
            args.append("-f")
        tail = payload.get("tail")
        if tail is not None:
            args.extend(["--tail", str(tail)])
        args.extend(self._services(payload))
        result = self._run_docker(args, payload, timeout=60)
        return {"ok": result["ok"], "result": result}

    def compose_build(
        self, payload: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        payload = payload or {}
        args = self._compose_args(payload)
        args.append("build")
        if payload.get("pull"):
            args.append("--pull")
        if payload.get("no_cache") or payload.get("no-cache"):
            args.append("--no-cache")
        progress = payload.get("progress")
        if progress:
            args.extend(["--progress", str(progress)])
        args.extend(self._services(payload))
        result = self._run_docker(args, payload, timeout=300)
        return {"ok": result["ok"], "result": result}

    def compose_pull(
        self, payload: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        payload = payload or {}
        args = self._compose_args(payload)
        args.append("pull")
        if payload.get("ignore_pull_failures"):
            args.append("--ignore-pull-failures")
        if payload.get("quiet"):
            args.append("--quiet")
        args.extend(self._services(payload))
        result = self._run_docker(args, payload, timeout=300)
        return {"ok": result["ok"], "result": result}

    def _compose_args(self, payload: Dict[str, Any]) -> List[str]:
        args = ["compose"]
        compose_file = payload.get("file")
        if compose_file:
            args.extend(["-f", str(compose_file)])
        project = payload.get("project")
        if project:
            args.extend(["-p", str(project)])
        return args

    @staticmethod
    def _services(payload: Dict[str, Any]) -> List[str]:
        services = payload.get("services")
        if isinstance(services, list):
            return [str(s) for s in services if s]
        return []

    def _run_docker(
        self,
        args: List[str],
        payload: Dict[str, Any],
        *,
        timeout: int = 30,
    ) -> Dict[str, Any]:
        mode = str(payload.get("via") or "auto").lower()
        if mode in {"local_agent", "local-agent"} or (
            mode == "auto" and self._local_agent_available(payload)
        ):
            return self._run_docker_local_agent(args, payload, timeout)
        return self._run_docker_local(args, timeout)

    def _run_docker_local(
        self, args: List[str], timeout: int
    ) -> Dict[str, Any]:
        cmd = self._build_local_cmd(args)
        try:
            result = subprocess.run(
                cmd,
                check=False,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            return {
                "ok": result.returncode == 0,
                "stdout": result.stdout.strip(),
                "stderr": result.stderr.strip(),
                "returncode": result.returncode,
                "command": cmd,
            }
        except FileNotFoundError:
            return {"ok": False, "error": "docker_cli_not_found", "command": cmd}
        except Exception as exc:
            return {"ok": False, "error": str(exc), "command": cmd}

    def _build_local_cmd(self, args: List[str]) -> List[str]:
        if self._docker_script.exists():
            return ["bash", str(self._docker_script), *args]
        return ["docker", *args]

    def _run_docker_local_agent(
        self, args: List[str], payload: Dict[str, Any], timeout: int
    ) -> Dict[str, Any]:
        command = shlex.join(self._build_local_cmd(args))
        ok, data = self._local_agent_request(
            "/shell/run",
            payload={
                "command": command,
                "timeout_sec": timeout,
            },
            timeout=timeout + 5,
            token=self._local_agent_token(payload),
        )
        if not ok:
            return {"ok": False, "error": data}
        exit_code = data.get("exit_code")
        returncode = data.get("returncode", exit_code)
        resolved_ok = data.get("ok")
        if resolved_ok is None:
            resolved_ok = returncode == 0
        return {
            "ok": resolved_ok,
            "stdout": data.get("stdout", ""),
            "stderr": data.get("stderr", ""),
            "returncode": returncode,
            "command": command,
        }

    def _local_agent_available(self, payload: Dict[str, Any]) -> bool:
        if not self.hub or not hasattr(self.hub, "local_agent"):
            return False
        try:
            status = self.hub.local_agent.status(
                host=payload.get("local_agent_host"),
                port=payload.get("local_agent_port"),
                token=payload.get("local_agent_token"),
                check_http=True,
            )
            return bool(status.get("reachable"))
        except Exception:
            return False

    def _local_agent_request(
        self,
        path: str,
        *,
        payload: Dict[str, Any],
        timeout: int,
        token: Optional[str],
    ) -> tuple[bool, Dict[str, Any]]:
        base = self._local_agent_base(payload)
        url = f"{base}{path}"
        headers = {"Accept": "application/json", "Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        try:
            response = requests.post(
                url, json=payload, headers=headers, timeout=timeout
            )
            response.raise_for_status()
            return True, response.json()
        except Exception as exc:
            logger.debug(f"Docker local agent request failed: {exc}")
            return False, {"error": str(exc)}

    @staticmethod
    def _local_agent_base(payload: Dict[str, Any]) -> str:
        host = payload.get("local_agent_host") or os.getenv(
            "AAS_LOCAL_AGENT_HOST", "127.0.0.1"
        )
        port = payload.get("local_agent_port") or os.getenv(
            "AAS_LOCAL_AGENT_PORT", "8031"
        )
        return f"http://{host}:{port}"

    @staticmethod
    def _local_agent_token(payload: Dict[str, Any]) -> Optional[str]:
        return payload.get("local_agent_token") or os.getenv(
            "AAS_LOCAL_AGENT_TOKEN"
        )

    @staticmethod
    def _attach_parsed_json(result: Dict[str, Any]) -> None:
        raw = str(result.get("stdout") or "").strip()
        if not raw:
            return
        try:
            result["parsed"] = json.loads(raw)
        except Exception as exc:
            result["parse_error"] = str(exc)

    @staticmethod
    def _attach_parsed_json_lines(result: Dict[str, Any]) -> None:
        raw = str(result.get("stdout") or "")
        if not raw.strip():
            return
        parsed: List[Any] = []
        errors: List[str] = []
        for idx, line in enumerate(raw.splitlines(), start=1):
            line = line.strip()
            if not line:
                continue
            try:
                parsed.append(json.loads(line))
            except Exception as exc:
                errors.append(f"line {idx}: {exc}")
        if parsed:
            result["parsed"] = parsed
        if errors:
            result["parse_error"] = "; ".join(errors[:3])


def register(hub: Optional[Any] = None) -> DockerControlPlugin:
    logger.debug("Docker control plugin loaded")
    return DockerControlPlugin(hub)
