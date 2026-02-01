"""Local agent host FastAPI server."""

from __future__ import annotations

import json
import os
import re
import subprocess
import threading
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.error import URLError
from urllib.request import urlopen

import aiohttp
from fastapi import Depends, FastAPI, Header, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8031


@dataclass
class LocalAgentConfig:
    host: str
    port: int
    allow_shell: bool
    read_only: bool
    max_output_chars: int
    max_read_bytes: int
    max_write_bytes: int
    allowed_roots: list[Path]
    allowed_extensions: Optional[set[str]]
    denied_extensions: set[str]
    max_list_entries: int
    tunnel_enabled: bool
    tunnel_provider: str
    tunnel_api_addr: str
    tunnel_region: Optional[str]
    tunnel_subdomain: Optional[str]
    tunnel_domain: Optional[str]
    tunnel_auth_token: Optional[str]
    tunnel_cloudflared_bin: str
    tunnel_cloudflared_hostname: Optional[str]
    tunnel_cloudflared_quick: bool
    tunnel_cloudflared_url: Optional[str]
    tunnel_tailscale_bin: str
    tunnel_tailscale_hostname: Optional[str]
    tunnel_tailscale_funnel: bool
    tunnel_tailscale_url: Optional[str]
    lmstudio_base_url: str
    lmstudio_api_mode: str
    lmstudio_model: Optional[str]
    lmstudio_api_key: Optional[str]
    lmstudio_openai_base_url: str
    lmstudio_anthropic_base_url: str


class TunnelStatus(BaseModel):
    running: bool
    provider: Optional[str] = None
    public_url: Optional[str] = None
    api_addr: Optional[str] = None


class TunnelStartRequest(BaseModel):
    provider: Optional[str] = None


class ShellRequest(BaseModel):
    command: str
    timeout_sec: int = 120


class ShellResponse(BaseModel):
    exit_code: int
    stdout: str
    stderr: str


class FsPath(BaseModel):
    path: str


class FsRead(BaseModel):
    path: str
    encoding: str = "utf-8"


class FsWrite(BaseModel):
    path: str
    content: str
    encoding: str = "utf-8"
    overwrite: bool = True


class FsListRequest(BaseModel):
    path: str
    recursive: bool = False
    max_depth: int = 3
    max_entries: Optional[int] = None


class FsStatRequest(BaseModel):
    path: str


class FsMkdirRequest(BaseModel):
    path: str
    parents: bool = True
    exist_ok: bool = True


class QueueTask(BaseModel):
    command: str
    timeout_sec: int = 120
    task_id: Optional[str] = None


class ProxyRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    path: str
    method: str = "POST"
    params: Optional[Dict[str, Any]] = None
    json_body: Optional[Dict[str, Any]] = Field(default=None, alias="json")
    headers: Optional[Dict[str, str]] = None
    stream: bool = False
    base_url: Optional[str] = None


def _env_first(*names: str) -> Optional[str]:
    for name in names:
        value = os.getenv(name)
        if value is not None:
            return value
    return None


def _env_flag(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "y", "on"}


def _truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + "\n...<truncated>"


def _normalize_extension(path: Path) -> str:
    return path.suffix.lower().lstrip(".")


def _ensure_extension_allowed(path: Path, config: LocalAgentConfig) -> None:
    if path.is_dir():
        return
    ext = _normalize_extension(path)
    if config.denied_extensions and ext in config.denied_extensions:
        raise HTTPException(status_code=403, detail="File extension denied")
    if config.allowed_extensions is not None and ext not in config.allowed_extensions:
        raise HTTPException(status_code=403, detail="File extension not allowed")


def _ensure_allowed_path(path: Path, roots: list[Path]) -> Path:
    resolved = path.expanduser().resolve()
    for root in roots:
        try:
            resolved.relative_to(root)
            return resolved
        except ValueError:
            continue
    raise HTTPException(status_code=403, detail="Path not allowed")


def _detect_api_mode(raw_mode: str, base_url: str) -> str:
    mode = (raw_mode or "auto").strip().lower()
    if mode in {"native_v1", "native", "v1"}:
        return "native_v1"
    if mode in {"openai_compat", "openai", "compat"}:
        return "openai_compat"
    if "/api/v1" in base_url:
        return "native_v1"
    return "openai_compat"


def load_config() -> LocalAgentConfig:
    host = os.getenv("AAS_LOCAL_AGENT_HOST", DEFAULT_HOST)
    port = int(os.getenv("AAS_LOCAL_AGENT_PORT", str(DEFAULT_PORT)))
    allow_shell = _env_flag("AAS_LOCAL_AGENT_ALLOW_SHELL", True)
    read_only = _env_flag("AAS_LOCAL_AGENT_READ_ONLY", False)
    max_output_chars = int(os.getenv("AAS_LOCAL_AGENT_MAX_OUTPUT_CHARS", "200000"))
    max_read_bytes = int(os.getenv("AAS_LOCAL_AGENT_MAX_READ_BYTES", "5000000"))
    max_write_bytes = int(os.getenv("AAS_LOCAL_AGENT_MAX_WRITE_BYTES", "5000000"))
    max_list_entries = int(os.getenv("AAS_LOCAL_AGENT_MAX_LIST_ENTRIES", "5000"))
    allowed_extensions_env = os.getenv("AAS_LOCAL_AGENT_ALLOWED_EXTENSIONS")
    if allowed_extensions_env:
        allowed_extensions = {
            item.strip().lower()
            for item in allowed_extensions_env.split(",")
            if item.strip()
        }
    else:
        allowed_extensions = None
    denied_extensions_env = os.getenv("AAS_LOCAL_AGENT_DENIED_EXTENSIONS", "")
    denied_extensions = {
        item.strip().lower()
        for item in denied_extensions_env.split(",")
        if item.strip()
    }
    roots_env = os.getenv("AAS_LOCAL_AGENT_ROOTS")
    if roots_env:
        allowed_roots = [
            Path(item.strip()).expanduser().resolve()
            for item in roots_env.split(",")
            if item.strip()
        ]
    else:
        allowed_roots = [Path.cwd().resolve()]

    tunnel_enabled = _env_flag("AAS_LOCAL_AGENT_TUNNEL_ENABLED", True)
    tunnel_provider = os.getenv("AAS_LOCAL_AGENT_TUNNEL_PROVIDER", "ngrok")
    tunnel_api_addr = os.getenv("AAS_LOCAL_AGENT_TUNNEL_API_ADDR", "http://127.0.0.1:4040")
    tunnel_region = os.getenv("AAS_LOCAL_AGENT_TUNNEL_REGION")
    tunnel_subdomain = os.getenv("AAS_LOCAL_AGENT_TUNNEL_SUBDOMAIN")
    tunnel_domain = os.getenv("AAS_LOCAL_AGENT_TUNNEL_DOMAIN")
    tunnel_auth_token = os.getenv("AAS_LOCAL_AGENT_TUNNEL_AUTH_TOKEN")
    tunnel_cloudflared_bin = os.getenv("AAS_LOCAL_AGENT_TUNNEL_CLOUDFLARED_BIN", "cloudflared")
    tunnel_cloudflared_hostname = os.getenv("AAS_LOCAL_AGENT_TUNNEL_CLOUDFLARED_HOSTNAME")
    tunnel_cloudflared_quick = _env_flag("AAS_LOCAL_AGENT_TUNNEL_CLOUDFLARED_QUICK", True)
    tunnel_cloudflared_url = os.getenv("AAS_LOCAL_AGENT_TUNNEL_CLOUDFLARED_URL")
    tunnel_tailscale_bin = os.getenv("AAS_LOCAL_AGENT_TUNNEL_TAILSCALE_BIN", "tailscale")
    tunnel_tailscale_hostname = os.getenv("AAS_LOCAL_AGENT_TUNNEL_TAILSCALE_HOSTNAME")
    tunnel_tailscale_funnel = _env_flag("AAS_LOCAL_AGENT_TUNNEL_TAILSCALE_FUNNEL", False)
    tunnel_tailscale_url = os.getenv("AAS_LOCAL_AGENT_TUNNEL_TAILSCALE_URL")

    lmstudio_base_url = _env_first("LMSTUDIO_BASE_URL", "LM_STUDIO_BASE_URL") or "http://localhost:1234/api/v1"
    lmstudio_openai_base_url = (
        _env_first("LMSTUDIO_OPENAI_BASE_URL", "LM_STUDIO_OPENAI_BASE_URL")
        or "http://localhost:1234/v1"
    )
    lmstudio_anthropic_base_url = (
        _env_first("LMSTUDIO_ANTHROPIC_BASE_URL", "LM_STUDIO_ANTHROPIC_BASE_URL")
        or "http://localhost:1234/v1"
    )
    lmstudio_api_mode_raw = _env_first("LMSTUDIO_API_MODE", "LM_STUDIO_API_MODE") or "auto"
    lmstudio_api_mode = _detect_api_mode(lmstudio_api_mode_raw, lmstudio_base_url)
    lmstudio_model = _env_first("LMSTUDIO_MODEL", "LM_STUDIO_MODEL")
    lmstudio_api_key = _env_first("LMSTUDIO_API_KEY", "LM_STUDIO_API_KEY")

    return LocalAgentConfig(
        host=host,
        port=port,
        allow_shell=allow_shell,
        read_only=read_only,
        max_output_chars=max_output_chars,
        max_read_bytes=max_read_bytes,
        max_write_bytes=max_write_bytes,
        allowed_roots=allowed_roots,
        allowed_extensions=allowed_extensions,
        denied_extensions=denied_extensions,
        max_list_entries=max_list_entries,
        tunnel_enabled=tunnel_enabled,
        tunnel_provider=tunnel_provider,
        tunnel_api_addr=tunnel_api_addr,
        tunnel_region=tunnel_region,
        tunnel_subdomain=tunnel_subdomain,
        tunnel_domain=tunnel_domain,
        tunnel_auth_token=tunnel_auth_token,
        tunnel_cloudflared_bin=tunnel_cloudflared_bin,
        tunnel_cloudflared_hostname=tunnel_cloudflared_hostname,
        tunnel_cloudflared_quick=tunnel_cloudflared_quick,
        tunnel_cloudflared_url=tunnel_cloudflared_url,
        tunnel_tailscale_bin=tunnel_tailscale_bin,
        tunnel_tailscale_hostname=tunnel_tailscale_hostname,
        tunnel_tailscale_funnel=tunnel_tailscale_funnel,
        tunnel_tailscale_url=tunnel_tailscale_url,
        lmstudio_base_url=lmstudio_base_url,
        lmstudio_api_mode=lmstudio_api_mode,
        lmstudio_model=lmstudio_model,
        lmstudio_api_key=lmstudio_api_key,
        lmstudio_openai_base_url=lmstudio_openai_base_url,
        lmstudio_anthropic_base_url=lmstudio_anthropic_base_url,
    )


def _auth_token_from_env() -> Optional[str]:
    token = os.getenv("AAS_LOCAL_AGENT_TOKEN")
    return token.strip() if token else None


def _verify_token_value(provided: Optional[str]) -> None:
    expected = _auth_token_from_env()
    if not expected:
        return
    if provided != expected:
        raise HTTPException(status_code=401, detail="Invalid token")


def _verify_token(
    authorization: Optional[str] = Header(default=None),
    x_local_agent_token: Optional[str] = Header(default=None),
) -> None:
    expected = _auth_token_from_env()
    if not expected:
        return
    provided = None
    if authorization:
        parts = authorization.split(" ", 1)
        if len(parts) == 2 and parts[0].lower() == "bearer":
            provided = parts[1].strip()
    if not provided and x_local_agent_token:
        provided = x_local_agent_token.strip()
    _verify_token_value(provided)


def _lmstudio_headers(config: LocalAgentConfig, extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    headers: Dict[str, str] = {}
    if config.lmstudio_api_key:
        headers["Authorization"] = f"Bearer {config.lmstudio_api_key}"
    if extra:
        headers.update(extra)
    return headers


def _join_url(base: str, path: str) -> str:
    return base.rstrip("/") + "/" + path.lstrip("/")


async def _proxy_json(
    method: str,
    url: str,
    payload: Optional[Dict[str, Any]] = None,
    params: Optional[Dict[str, Any]] = None,
    headers: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    async with aiohttp.ClientSession() as session:
        async with session.request(
            method,
            url,
            json=payload,
            params=params,
            headers=headers,
        ) as resp:
            text = await resp.text()
            if resp.status >= 400:
                raise HTTPException(status_code=resp.status, detail=text)
            if not text:
                return {}
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                return {"text": text}


async def _proxy_stream(
    method: str,
    url: str,
    payload: Optional[Dict[str, Any]] = None,
    params: Optional[Dict[str, Any]] = None,
    headers: Optional[Dict[str, str]] = None,
) -> StreamingResponse:
    session = aiohttp.ClientSession()
    resp = await session.request(
        method,
        url,
        json=payload,
        params=params,
        headers=headers,
    )
    if resp.status >= 400:
        text = await resp.text()
        await resp.release()
        await session.close()
        raise HTTPException(status_code=resp.status, detail=text)

    async def _gen():
        async for chunk in resp.content.iter_any():
            if chunk:
                yield chunk
        await resp.release()
        await session.close()

    media_type = resp.headers.get("Content-Type", "text/event-stream")
    return StreamingResponse(_gen(), media_type=media_type)


class TunnelManager:
    def __init__(self, config: LocalAgentConfig):
        self._config = config
        self._process: Optional[subprocess.Popen] = None
        self._public_url: Optional[str] = None
        self._provider: Optional[str] = None
        self._running_flag = False
        self._output_thread: Optional[threading.Thread] = None

    def _running(self) -> bool:
        if self._process is not None:
            return self._process.poll() is None
        return self._running_flag

    def _get_ngrok_tunnel_url(self) -> Optional[str]:
        api = self._config.tunnel_api_addr.rstrip("/") + "/api/tunnels"
        try:
            with urlopen(api, timeout=2) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except (URLError, json.JSONDecodeError, TimeoutError):
            return None
        for tunnel in payload.get("tunnels", []):
            public_url = tunnel.get("public_url")
            if public_url:
                return public_url
        return None

    def _update_public_url_from_output(self, line: str) -> None:
        match = re.search(r"https?://[^\s\"]+", line)
        if match:
            self._public_url = match.group(0)

    def _start_output_reader(self) -> None:
        if not self._process or not self._process.stdout:
            return

        def _reader() -> None:
            for raw in self._process.stdout:  # type: ignore[assignment]
                if not raw:
                    continue
                try:
                    line = raw.decode("utf-8", errors="ignore")
                except AttributeError:
                    line = str(raw)
                self._update_public_url_from_output(line)

        self._output_thread = threading.Thread(target=_reader, daemon=True)
        self._output_thread.start()

    def _start_ngrok(self) -> TunnelStatus:
        if self._running():
            return self.status()
        cmd = [
            "ngrok",
            "http",
            str(self._config.port),
            "--log=stdout",
            "--log-format=json",
        ]
        if self._config.tunnel_region:
            cmd += ["--region", self._config.tunnel_region]
        if self._config.tunnel_subdomain:
            cmd += ["--subdomain", self._config.tunnel_subdomain]
        if self._config.tunnel_domain:
            cmd += ["--domain", self._config.tunnel_domain]
        env = os.environ.copy()
        if self._config.tunnel_auth_token:
            env["NGROK_AUTHTOKEN"] = self._config.tunnel_auth_token
        try:
            self._process = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=env,
            )
        except FileNotFoundError as exc:
            raise HTTPException(status_code=500, detail="ngrok not found") from exc
        self._provider = "ngrok"
        self._running_flag = True

        for _ in range(10):
            time.sleep(0.5)
            self._public_url = self._get_ngrok_tunnel_url()
            if self._public_url:
                break
        return self.status()

    def _start_cloudflared(self) -> TunnelStatus:
        if self._running():
            return self.status()
        cmd = [self._config.tunnel_cloudflared_bin, "tunnel"]
        target_url = f"http://127.0.0.1:{self._config.port}"
        cmd += ["--url", target_url]
        if self._config.tunnel_cloudflared_hostname:
            cmd += ["--hostname", self._config.tunnel_cloudflared_hostname]
        elif self._config.tunnel_cloudflared_quick:
            pass
        try:
            self._process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )
        except FileNotFoundError as exc:
            raise HTTPException(status_code=500, detail="cloudflared not found") from exc
        self._provider = "cloudflared"
        self._running_flag = True
        if self._config.tunnel_cloudflared_url:
            self._public_url = self._config.tunnel_cloudflared_url
        elif self._config.tunnel_cloudflared_hostname:
            self._public_url = f"https://{self._config.tunnel_cloudflared_hostname}"
        self._start_output_reader()
        return self.status()

    def _start_tailscale(self) -> TunnelStatus:
        if self._running():
            return self.status()
        target_url = f"http://127.0.0.1:{self._config.port}"
        if self._config.tunnel_tailscale_funnel:
            cmd = [self._config.tunnel_tailscale_bin, "funnel", target_url]
        else:
            cmd = [self._config.tunnel_tailscale_bin, "serve", target_url]
        try:
            self._process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )
        except FileNotFoundError as exc:
            raise HTTPException(status_code=500, detail="tailscale not found") from exc
        self._provider = "tailscale"
        self._running_flag = True
        if self._config.tunnel_tailscale_url:
            self._public_url = self._config.tunnel_tailscale_url
        elif self._config.tunnel_tailscale_hostname:
            self._public_url = f"https://{self._config.tunnel_tailscale_hostname}"
        self._start_output_reader()
        return self.status()

    def start(self, provider: Optional[str]) -> TunnelStatus:
        selected = provider or self._config.tunnel_provider
        if self._provider and self._provider != selected:
            self.stop()
        if selected == "ngrok":
            return self._start_ngrok()
        if selected == "cloudflared":
            return self._start_cloudflared()
        if selected == "tailscale":
            return self._start_tailscale()
        raise HTTPException(status_code=400, detail=f"Unsupported provider: {selected}")

    def stop(self) -> TunnelStatus:
        if self._process and self._process.poll() is None:
            self._process.terminate()
            try:
                self._process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self._process.kill()
        self._process = None
        self._running_flag = False
        self._provider = None
        return self.status()

    def status(self) -> TunnelStatus:
        running = self._running()
        if running and self._provider == "ngrok" and not self._public_url:
            self._public_url = self._get_ngrok_tunnel_url()
        return TunnelStatus(
            running=running,
            provider=self._provider if running else None,
            public_url=self._public_url if running else None,
            api_addr=self._config.tunnel_api_addr if running else None,
        )


class QueueManager:
    def __init__(self, config: LocalAgentConfig) -> None:
        self._config = config
        self._enabled = _env_flag("AAS_LOCAL_AGENT_QUEUE_ENABLED", True)
        base_dir = Path(os.getenv("AAS_LOCAL_AGENT_QUEUE_DIR", "artifacts/local_agent/queue"))
        self._queue_dir = base_dir
        self._processed_dir = Path(os.getenv("AAS_LOCAL_AGENT_QUEUE_PROCESSED_DIR", "artifacts/local_agent/processed"))
        self._results_dir = Path(os.getenv("AAS_LOCAL_AGENT_QUEUE_RESULTS_DIR", "artifacts/local_agent/results"))
        self._poll_interval = float(os.getenv("AAS_LOCAL_AGENT_QUEUE_POLL_SEC", "1.0"))
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()

    def start(self) -> None:
        if not self._enabled or self._thread is not None:
            return
        self._queue_dir.mkdir(parents=True, exist_ok=True)
        self._processed_dir.mkdir(parents=True, exist_ok=True)
        self._results_dir.mkdir(parents=True, exist_ok=True)
        self._thread = threading.Thread(target=self._run, name="local-agent-queue", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=2)

    def status(self) -> Dict[str, Any]:
        return {
            "enabled": self._enabled,
            "queue_dir": str(self._queue_dir),
            "processed_dir": str(self._processed_dir),
            "results_dir": str(self._results_dir),
            "poll_interval": self._poll_interval,
        }

    def enqueue(self, task: QueueTask) -> Dict[str, Any]:
        if not self._enabled:
            raise HTTPException(status_code=400, detail="Queue disabled")
        task_id = task.task_id or f"task_{int(time.time())}_{uuid.uuid4().hex[:8]}"
        payload = {
            "task_id": task_id,
            "command": task.command,
            "timeout_sec": task.timeout_sec,
            "created_at": time.time(),
        }
        self._queue_dir.mkdir(parents=True, exist_ok=True)
        tmp_path = self._queue_dir / f"{task_id}.json.tmp"
        final_path = self._queue_dir / f"{task_id}.json"
        tmp_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        tmp_path.replace(final_path)
        return {"task_id": task_id, "queued": True}

    def _run(self) -> None:
        while not self._stop_event.is_set():
            try:
                self._scan_once()
            except Exception:
                pass
            self._stop_event.wait(self._poll_interval)

    def _scan_once(self) -> None:
        if not self._queue_dir.exists():
            return
        for path in sorted(self._queue_dir.glob("*.json")):
            self._process_file(path)

    def _process_file(self, path: Path) -> None:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return
        command = payload.get("command")
        if not command:
            return
        timeout_sec = int(payload.get("timeout_sec") or 120)
        task_id = payload.get("task_id") or path.stem
        result = _run_shell_command(command, timeout_sec, self._config.max_output_chars)
        result_payload = {
            "task_id": task_id,
            "command": command,
            "timeout_sec": timeout_sec,
            "exit_code": result.exit_code,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "completed_at": time.time(),
        }
        self._results_dir.mkdir(parents=True, exist_ok=True)
        (self._results_dir / f"{task_id}.json").write_text(
            json.dumps(result_payload, indent=2), encoding="utf-8"
        )
        self._processed_dir.mkdir(parents=True, exist_ok=True)
        path.replace(self._processed_dir / path.name)


class LocalAgentState:
    def __init__(self, config: LocalAgentConfig):
        self.config = config
        self.tunnel = TunnelManager(config)
        self.queue = QueueManager(config)


_state = LocalAgentState(load_config())


def _apply_default_model(payload: Dict[str, Any]) -> Dict[str, Any]:
    if _state.config.lmstudio_model and not payload.get("model"):
        payload["model"] = _state.config.lmstudio_model
    return payload


def _build_chat_payload(raw: Dict[str, Any]) -> Dict[str, Any]:
    payload = dict(raw)
    if "message" in payload and "messages" not in payload:
        content = payload.pop("message")
        system = payload.pop("system", None)
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": content})
        payload["messages"] = messages
    return _apply_default_model(payload)


def _messages_to_input(messages: list[dict[str, Any]]) -> str:
    parts: list[str] = []
    for message in messages:
        role = (message or {}).get("role") or "user"
        content = (message or {}).get("content") or ""
        if role == "system":
            parts.append(f"system: {content}")
        else:
            parts.append(f"{role}: {content}")
    return "\n".join(parts).strip()


def _build_native_chat_payload(raw: Dict[str, Any]) -> Dict[str, Any]:
    payload = dict(raw)
    if "input" in payload:
        return _apply_default_model(payload)
    if "message" in payload and "messages" not in payload:
        message = payload.pop("message")
        system = payload.pop("system", None)
        if system:
            payload["input"] = f"system: {system}\nuser: {message}"
        else:
            payload["input"] = message
        return _apply_default_model(payload)
    messages = payload.pop("messages", None)
    if messages:
        payload["input"] = _messages_to_input(messages)
    return _apply_default_model(payload)


def _ws_token(websocket: WebSocket) -> Optional[str]:
    token = websocket.query_params.get("token")
    if token:
        return token
    auth = websocket.headers.get("authorization")
    if auth:
        parts = auth.split(" ", 1)
        if len(parts) == 2 and parts[0].lower() == "bearer":
            return parts[1].strip()
    return websocket.headers.get("x-local-agent-token")


async def _handle_chat(payload: Dict[str, Any]) -> Any:
    stream = bool(payload.get("stream"))
    if _state.config.lmstudio_api_mode == "native_v1":
        payload = _build_native_chat_payload(payload)
        base_url = _state.config.lmstudio_base_url
        path = "/chat"
    else:
        payload = _build_chat_payload(payload)
        base_url = _state.config.lmstudio_openai_base_url
        path = "/chat/completions"
    url = _join_url(base_url, path)
    headers = _lmstudio_headers(_state.config)
    if stream:
        return await _proxy_stream("POST", url, payload=payload, headers=headers)
    return await _proxy_json("POST", url, payload=payload, headers=headers)


def create_app() -> FastAPI:
    app = FastAPI()

    @app.on_event("startup")
    def _start_queue() -> None:
        _state.queue.start()

    @app.get("/health")
    def health() -> Dict[str, Any]:
        return {"status": "ok"}

    @app.get("/system/info")
    def system_info(_: None = Depends(_verify_token)) -> Dict[str, Any]:
        tunnel = _state.tunnel.status() if _state.config.tunnel_enabled else TunnelStatus(running=False)
        queue_status = _state.queue.status()
        return {
            "host": _state.config.host,
            "port": _state.config.port,
            "lmstudio_base_url": _state.config.lmstudio_base_url,
            "lmstudio_openai_base_url": _state.config.lmstudio_openai_base_url,
            "lmstudio_anthropic_base_url": _state.config.lmstudio_anthropic_base_url,
            "lmstudio_api_mode": _state.config.lmstudio_api_mode,
            "lmstudio_model": _state.config.lmstudio_model,
            "allow_shell": _state.config.allow_shell,
            "read_only": _state.config.read_only,
            "max_output_chars": _state.config.max_output_chars,
            "max_read_bytes": _state.config.max_read_bytes,
            "max_write_bytes": _state.config.max_write_bytes,
            "allowed_roots": [str(root) for root in _state.config.allowed_roots],
            "allowed_extensions": (
                sorted(_state.config.allowed_extensions) if _state.config.allowed_extensions else None
            ),
            "denied_extensions": sorted(_state.config.denied_extensions),
            "max_list_entries": _state.config.max_list_entries,
            "tunnel_enabled": _state.config.tunnel_enabled,
            "tunnel_provider": _state.config.tunnel_provider,
            "tunnel_api_addr": _state.config.tunnel_api_addr,
            "tunnel_public_url": tunnel.public_url,
            "tunnel": tunnel.dict(),
            "queue": queue_status,
            "cwd": str(Path.cwd()),
        }

    @app.post("/tunnel/start")
    def tunnel_start(payload: TunnelStartRequest, _: None = Depends(_verify_token)) -> Dict[str, Any]:
        if not _state.config.tunnel_enabled:
            raise HTTPException(status_code=400, detail="Tunnel disabled")
        return _state.tunnel.start(payload.provider).dict()

    @app.post("/tunnel/stop")
    def tunnel_stop(_: None = Depends(_verify_token)) -> Dict[str, Any]:
        return _state.tunnel.stop().dict()

    @app.get("/tunnel/status")
    def tunnel_status(_: None = Depends(_verify_token)) -> Dict[str, Any]:
        return _state.tunnel.status().dict()

    @app.post("/queue/enqueue")
    def queue_enqueue(payload: QueueTask, _: None = Depends(_verify_token)) -> Dict[str, Any]:
        return _state.queue.enqueue(payload)

    @app.get("/queue/status")
    def queue_status(_: None = Depends(_verify_token)) -> Dict[str, Any]:
        return _state.queue.status()

    @app.post("/shell/run")
    def shell_run(payload: ShellRequest, _: None = Depends(_verify_token)) -> ShellResponse:
        if not _state.config.allow_shell:
            raise HTTPException(status_code=403, detail="Shell execution disabled")
        return _run_shell_command(payload.command, payload.timeout_sec, _state.config.max_output_chars)

    @app.post("/tool")
    def tool_run(payload: ShellRequest, _: None = Depends(_verify_token)) -> ShellResponse:
        if not _state.config.allow_shell:
            raise HTTPException(status_code=403, detail="Shell execution disabled")
        return _run_shell_command(payload.command, payload.timeout_sec, _state.config.max_output_chars)

    @app.post("/chat")
    async def chat(request: Request, _: None = Depends(_verify_token)) -> Any:
        payload = await request.json()
        return await _handle_chat(payload)

    @app.get("/lmstudio/models")
    async def lmstudio_models(_: None = Depends(_verify_token)) -> Dict[str, Any]:
        url = _join_url(_state.config.lmstudio_base_url, "/models")
        headers = _lmstudio_headers(_state.config)
        return await _proxy_json("GET", url, headers=headers)

    @app.post("/lmstudio/models/load")
    async def lmstudio_models_load(request: Request, _: None = Depends(_verify_token)) -> Dict[str, Any]:
        payload = await request.json()
        url = _join_url(_state.config.lmstudio_base_url, "/models/load")
        headers = _lmstudio_headers(_state.config)
        return await _proxy_json("POST", url, payload=payload, headers=headers)

    @app.post("/lmstudio/models/unload")
    async def lmstudio_models_unload(request: Request, _: None = Depends(_verify_token)) -> Dict[str, Any]:
        payload = await request.json()
        url = _join_url(_state.config.lmstudio_base_url, "/models/unload")
        headers = _lmstudio_headers(_state.config)
        return await _proxy_json("POST", url, payload=payload, headers=headers)

    @app.post("/lmstudio/models/download")
    async def lmstudio_models_download(request: Request, _: None = Depends(_verify_token)) -> Dict[str, Any]:
        payload = await request.json()
        url = _join_url(_state.config.lmstudio_base_url, "/models/download")
        headers = _lmstudio_headers(_state.config)
        return await _proxy_json("POST", url, payload=payload, headers=headers)

    @app.get("/lmstudio/models/download/status")
    async def lmstudio_models_download_status(_: None = Depends(_verify_token)) -> Dict[str, Any]:
        url = _join_url(_state.config.lmstudio_base_url, "/models/download/status")
        headers = _lmstudio_headers(_state.config)
        return await _proxy_json("GET", url, headers=headers)

    @app.post("/lmstudio/proxy")
    async def lmstudio_proxy(payload: ProxyRequest, _: None = Depends(_verify_token)) -> Any:
        base_url = payload.base_url or _state.config.lmstudio_base_url
        url = _join_url(base_url, payload.path)
        headers = _lmstudio_headers(_state.config, payload.headers)
        if payload.stream:
            return await _proxy_stream(
                payload.method,
                url,
                payload=payload.json_body,
                params=payload.params,
                headers=headers,
            )
        return await _proxy_json(
            payload.method,
            url,
            payload=payload.json_body,
            params=payload.params,
            headers=headers,
        )

    @app.post("/lmstudio/openai/responses")
    async def lmstudio_openai_responses(request: Request, _: None = Depends(_verify_token)) -> Any:
        payload = await request.json()
        payload = _apply_default_model(payload)
        url = _join_url(_state.config.lmstudio_openai_base_url, "/responses")
        headers = _lmstudio_headers(_state.config)
        if payload.get("stream"):
            return await _proxy_stream("POST", url, payload=payload, headers=headers)
        return await _proxy_json("POST", url, payload=payload, headers=headers)

    @app.post("/lmstudio/openai/chat-completions")
    async def lmstudio_openai_chat(request: Request, _: None = Depends(_verify_token)) -> Any:
        payload = await request.json()
        payload = _apply_default_model(payload)
        url = _join_url(_state.config.lmstudio_openai_base_url, "/chat/completions")
        headers = _lmstudio_headers(_state.config)
        if payload.get("stream"):
            return await _proxy_stream("POST", url, payload=payload, headers=headers)
        return await _proxy_json("POST", url, payload=payload, headers=headers)

    @app.post("/lmstudio/anthropic/messages")
    async def lmstudio_anthropic_messages(request: Request, _: None = Depends(_verify_token)) -> Any:
        payload = await request.json()
        payload = _apply_default_model(payload)
        url = _join_url(_state.config.lmstudio_anthropic_base_url, "/messages")
        headers = _lmstudio_headers(_state.config)
        if payload.get("stream"):
            return await _proxy_stream("POST", url, payload=payload, headers=headers)
        return await _proxy_json("POST", url, payload=payload, headers=headers)

    @app.post("/fs/list")
    def fs_list(payload: FsListRequest, _: None = Depends(_verify_token)) -> Dict[str, Any]:
        target = _ensure_allowed_path(Path(payload.path), _state.config.allowed_roots)
        if not target.exists():
            raise HTTPException(status_code=404, detail="Path not found")
        if not target.is_dir():
            raise HTTPException(status_code=400, detail="Path is not a directory")
        max_entries = payload.max_entries or _state.config.max_list_entries
        entries: list[dict[str, Any]] = []

        def _append_entry(item: Path) -> None:
            if len(entries) >= max_entries:
                return
            try:
                size = item.stat().st_size if item.is_file() else None
            except OSError:
                size = None
            entries.append(
                {
                    "name": item.name,
                    "path": str(item),
                    "is_dir": item.is_dir(),
                    "size": size,
                }
            )

        if payload.recursive:
            root_depth = len(target.parts)
            for root, dirs, files in os.walk(target):
                depth = len(Path(root).parts) - root_depth
                if depth > payload.max_depth:
                    dirs[:] = []
                    continue
                for name in sorted(dirs):
                    if len(entries) >= max_entries:
                        break
                    _append_entry(Path(root) / name)
                for name in sorted(files):
                    if len(entries) >= max_entries:
                        break
                    _append_entry(Path(root) / name)
                if len(entries) >= max_entries:
                    break
        else:
            for item in sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
                _append_entry(item)
        return {"path": str(target), "entries": entries}

    @app.post("/fs/read")
    def fs_read(payload: FsRead, _: None = Depends(_verify_token)) -> Dict[str, Any]:
        target = _ensure_allowed_path(Path(payload.path), _state.config.allowed_roots)
        if not target.exists():
            raise HTTPException(status_code=404, detail="Path not found")
        if not target.is_file():
            raise HTTPException(status_code=400, detail="Path is not a file")
        _ensure_extension_allowed(target, _state.config)
        data = target.read_bytes()
        if len(data) > _state.config.max_read_bytes:
            raise HTTPException(status_code=413, detail="File too large")
        try:
            content = data.decode(payload.encoding)
        except UnicodeDecodeError as exc:
            raise HTTPException(status_code=400, detail="Decode failed") from exc
        return {"path": str(target), "content": content, "encoding": payload.encoding}

    @app.post("/fs/write")
    def fs_write(payload: FsWrite, _: None = Depends(_verify_token)) -> Dict[str, Any]:
        if _state.config.read_only:
            raise HTTPException(status_code=403, detail="Read-only mode enabled")
        target = _ensure_allowed_path(Path(payload.path), _state.config.allowed_roots)
        _ensure_extension_allowed(target, _state.config)
        if target.exists() and not payload.overwrite:
            raise HTTPException(status_code=409, detail="File exists")
        data = payload.content.encode(payload.encoding)
        if len(data) > _state.config.max_write_bytes:
            raise HTTPException(status_code=413, detail="Content too large")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return {"path": str(target), "bytes_written": len(data)}

    @app.post("/fs/delete")
    def fs_delete(payload: FsPath, _: None = Depends(_verify_token)) -> Dict[str, Any]:
        if _state.config.read_only:
            raise HTTPException(status_code=403, detail="Read-only mode enabled")
        target = _ensure_allowed_path(Path(payload.path), _state.config.allowed_roots)
        if not target.exists():
            raise HTTPException(status_code=404, detail="Path not found")
        if target.is_dir():
            raise HTTPException(status_code=400, detail="Refusing to delete directories")
        _ensure_extension_allowed(target, _state.config)
        target.unlink()
        return {"path": str(target), "deleted": True}

    @app.post("/fs/mkdir")
    def fs_mkdir(payload: FsMkdirRequest, _: None = Depends(_verify_token)) -> Dict[str, Any]:
        if _state.config.read_only:
            raise HTTPException(status_code=403, detail="Read-only mode enabled")
        target = _ensure_allowed_path(Path(payload.path), _state.config.allowed_roots)
        if target.exists() and not payload.exist_ok:
            raise HTTPException(status_code=409, detail="Path exists")
        target.mkdir(parents=payload.parents, exist_ok=payload.exist_ok)
        return {"path": str(target), "created": True}

    @app.post("/fs/stat")
    def fs_stat(payload: FsStatRequest, _: None = Depends(_verify_token)) -> Dict[str, Any]:
        target = _ensure_allowed_path(Path(payload.path), _state.config.allowed_roots)
        if not target.exists():
            raise HTTPException(status_code=404, detail="Path not found")
        if target.is_file():
            _ensure_extension_allowed(target, _state.config)
        try:
            stats = target.stat()
        except OSError as exc:
            raise HTTPException(status_code=500, detail="Stat failed") from exc
        return {
            "path": str(target),
            "is_dir": target.is_dir(),
            "size": stats.st_size,
            "mtime": stats.st_mtime,
            "ctime": stats.st_ctime,
        }

    @app.get("/fs/read-stream")
    def fs_read_stream(
        path: str,
        request: Request,
        _: None = Depends(_verify_token),
    ) -> StreamingResponse:
        target = _ensure_allowed_path(Path(path), _state.config.allowed_roots)
        if not target.exists():
            raise HTTPException(status_code=404, detail="Path not found")
        if not target.is_file():
            raise HTTPException(status_code=400, detail="Path is not a file")
        _ensure_extension_allowed(target, _state.config)
        file_size = target.stat().st_size
        if file_size > _state.config.max_read_bytes:
            raise HTTPException(status_code=413, detail="File too large")

        range_header = request.headers.get("Range")
        start = 0
        end = file_size - 1
        if range_header and range_header.startswith("bytes="):
            try:
                range_spec = range_header.replace("bytes=", "")
                start_str, end_str = range_spec.split("-", 1)
                if start_str:
                    start = int(start_str)
                if end_str:
                    end = int(end_str)
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid Range header")
        start = max(0, start)
        end = min(end, file_size - 1)
        if start > end:
            raise HTTPException(status_code=416, detail="Invalid range")

        def _iter_file() -> Any:
            with target.open("rb") as handle:
                handle.seek(start)
                remaining = end - start + 1
                chunk_size = 1024 * 1024
                while remaining > 0:
                    chunk = handle.read(min(chunk_size, remaining))
                    if not chunk:
                        break
                    remaining -= len(chunk)
                    yield chunk

        headers = {
            "Content-Range": f"bytes {start}-{end}/{file_size}",
            "Accept-Ranges": "bytes",
        }
        status_code = 206 if range_header else 200
        return StreamingResponse(_iter_file(), status_code=status_code, headers=headers)

    @app.post("/fs/write-stream")
    async def fs_write_stream(
        request: Request,
        _: None = Depends(_verify_token),
    ) -> Dict[str, Any]:
        if _state.config.read_only:
            raise HTTPException(status_code=403, detail="Read-only mode enabled")
        path_header = request.headers.get("X-Path")
        if not path_header:
            raise HTTPException(status_code=400, detail="Missing X-Path header")
        overwrite = request.headers.get("X-Overwrite", "true").lower() in {"1", "true", "yes", "y"}
        target = _ensure_allowed_path(Path(path_header), _state.config.allowed_roots)
        _ensure_extension_allowed(target, _state.config)
        if target.exists() and not overwrite:
            raise HTTPException(status_code=409, detail="File exists")
        target.parent.mkdir(parents=True, exist_ok=True)

        bytes_written = 0
        with target.open("wb") as handle:
            async for chunk in request.stream():
                if chunk:
                    bytes_written += len(chunk)
                    if bytes_written > _state.config.max_write_bytes:
                        raise HTTPException(status_code=413, detail="Content too large")
                    handle.write(chunk)
        return {"path": str(target), "bytes_written": bytes_written}

    @app.websocket("/ws")
    async def websocket_handler(websocket: WebSocket) -> None:
        await websocket.accept()
        token = _ws_token(websocket)
        try:
            _verify_token_value(token)
        except HTTPException:
            await websocket.close(code=1008)
            return
        try:
            while True:
                message = await websocket.receive_json()
                cleaned = {k: v for k, v in message.items() if k not in {"type", "id"}}
                request_id = message.get("id") or uuid.uuid4().hex
                req_type = message.get("type")
                try:
                    if req_type == "ping":
                        await websocket.send_json({"type": "pong", "id": request_id})
                        continue
                    if req_type == "tool":
                        command = message.get("command")
                        timeout_sec = int(message.get("timeout_sec") or 120)
                        if not command:
                            raise ValueError("Missing command")
                        if not _state.config.allow_shell:
                            raise HTTPException(status_code=403, detail="Shell execution disabled")
                        result = _run_shell_command(command, timeout_sec, _state.config.max_output_chars)
                        await websocket.send_json({"type": "response", "id": request_id, "data": result.dict()})
                        continue
                    if req_type == "chat":
                        payload = message.get("payload") or cleaned
                        response = await _handle_chat(payload)
                        if isinstance(response, StreamingResponse):
                            async for chunk in response.body_iterator:  # type: ignore[attr-defined]
                                if chunk:
                                    text = chunk.decode("utf-8", errors="ignore")
                                    await websocket.send_json({"type": "stream", "id": request_id, "data": text})
                            await websocket.send_json({"type": "done", "id": request_id})
                        else:
                            await websocket.send_json({"type": "response", "id": request_id, "data": response})
                        continue
                    if req_type in {"openai_responses", "openai-responses"}:
                        payload = message.get("payload") or {}
                        payload = _apply_default_model(payload)
                        url = _join_url(_state.config.lmstudio_openai_base_url, "/responses")
                        headers = _lmstudio_headers(_state.config)
                        if payload.get("stream") or message.get("stream"):
                            response = await _proxy_stream("POST", url, payload=payload, headers=headers)
                            async for chunk in response.body_iterator:  # type: ignore[attr-defined]
                                if chunk:
                                    text = chunk.decode("utf-8", errors="ignore")
                                    await websocket.send_json({"type": "stream", "id": request_id, "data": text})
                            await websocket.send_json({"type": "done", "id": request_id})
                        else:
                            data = await _proxy_json("POST", url, payload=payload, headers=headers)
                            await websocket.send_json({"type": "response", "id": request_id, "data": data})
                        continue
                    if req_type in {"openai_chat", "openai-chat"}:
                        payload = message.get("payload") or {}
                        payload = _apply_default_model(payload)
                        url = _join_url(_state.config.lmstudio_openai_base_url, "/chat/completions")
                        headers = _lmstudio_headers(_state.config)
                        if payload.get("stream") or message.get("stream"):
                            response = await _proxy_stream("POST", url, payload=payload, headers=headers)
                            async for chunk in response.body_iterator:  # type: ignore[attr-defined]
                                if chunk:
                                    text = chunk.decode("utf-8", errors="ignore")
                                    await websocket.send_json({"type": "stream", "id": request_id, "data": text})
                            await websocket.send_json({"type": "done", "id": request_id})
                        else:
                            data = await _proxy_json("POST", url, payload=payload, headers=headers)
                            await websocket.send_json({"type": "response", "id": request_id, "data": data})
                        continue
                    if req_type in {"anthropic_messages", "anthropic-messages"}:
                        payload = message.get("payload") or {}
                        payload = _apply_default_model(payload)
                        url = _join_url(_state.config.lmstudio_anthropic_base_url, "/messages")
                        headers = _lmstudio_headers(_state.config)
                        if payload.get("stream") or message.get("stream"):
                            response = await _proxy_stream("POST", url, payload=payload, headers=headers)
                            async for chunk in response.body_iterator:  # type: ignore[attr-defined]
                                if chunk:
                                    text = chunk.decode("utf-8", errors="ignore")
                                    await websocket.send_json({"type": "stream", "id": request_id, "data": text})
                            await websocket.send_json({"type": "done", "id": request_id})
                        else:
                            data = await _proxy_json("POST", url, payload=payload, headers=headers)
                            await websocket.send_json({"type": "response", "id": request_id, "data": data})
                        continue
                    if req_type == "proxy":
                        proxy_payload = message.get("payload") or {}
                        method = proxy_payload.get("method", "POST")
                        path = proxy_payload.get("path")
                        if not path:
                            raise ValueError("Missing proxy path")
                        base_url = proxy_payload.get("base_url") or _state.config.lmstudio_base_url
                        url = _join_url(base_url, path)
                        headers = _lmstudio_headers(_state.config, proxy_payload.get("headers"))
                        stream = bool(proxy_payload.get("stream"))
                        if stream:
                            response = await _proxy_stream(
                                method,
                                url,
                                payload=proxy_payload.get("json"),
                                params=proxy_payload.get("params"),
                                headers=headers,
                            )
                            async for chunk in response.body_iterator:  # type: ignore[attr-defined]
                                if chunk:
                                    text = chunk.decode("utf-8", errors="ignore")
                                    await websocket.send_json({"type": "stream", "id": request_id, "data": text})
                            await websocket.send_json({"type": "done", "id": request_id})
                        else:
                            data = await _proxy_json(
                                method,
                                url,
                                payload=proxy_payload.get("json"),
                                params=proxy_payload.get("params"),
                                headers=headers,
                            )
                            await websocket.send_json({"type": "response", "id": request_id, "data": data})
                        continue
                    if req_type == "fs_read":
                        payload = FsRead(**cleaned)
                        result = fs_read(payload, None)
                        await websocket.send_json({"type": "response", "id": request_id, "data": result})
                        continue
                    if req_type == "fs_write":
                        payload = FsWrite(**cleaned)
                        result = fs_write(payload, None)
                        await websocket.send_json({"type": "response", "id": request_id, "data": result})
                        continue
                    if req_type == "fs_list":
                        payload = FsListRequest(**cleaned)
                        result = fs_list(payload, None)
                        await websocket.send_json({"type": "response", "id": request_id, "data": result})
                        continue
                    if req_type == "fs_stat":
                        payload = FsStatRequest(**cleaned)
                        result = fs_stat(payload, None)
                        await websocket.send_json({"type": "response", "id": request_id, "data": result})
                        continue
                    if req_type == "fs_delete":
                        payload = FsPath(**cleaned)
                        result = fs_delete(payload, None)
                        await websocket.send_json({"type": "response", "id": request_id, "data": result})
                        continue
                    if req_type == "fs_mkdir":
                        payload = FsMkdirRequest(**cleaned)
                        result = fs_mkdir(payload, None)
                        await websocket.send_json({"type": "response", "id": request_id, "data": result})
                        continue
                    if req_type == "tunnel_start":
                        provider = message.get("provider")
                        result = tunnel_start(TunnelStartRequest(provider=provider), None)
                        await websocket.send_json({"type": "response", "id": request_id, "data": result})
                        continue
                    if req_type == "tunnel_stop":
                        result = tunnel_stop(None)
                        await websocket.send_json({"type": "response", "id": request_id, "data": result})
                        continue
                    if req_type == "tunnel_status":
                        result = tunnel_status(None)
                        await websocket.send_json({"type": "response", "id": request_id, "data": result})
                        continue
                    await websocket.send_json({"type": "error", "id": request_id, "error": "Unknown type"})
                except Exception as exc:
                    await websocket.send_json({"type": "error", "id": request_id, "error": str(exc)})
        except WebSocketDisconnect:
            return

    return app


app = create_app()


def _run_shell_command(command: str, timeout_sec: int, limit: int) -> ShellResponse:
    try:
        proc = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
        )
        stdout = _truncate(proc.stdout or "", limit)
        stderr = _truncate(proc.stderr or "", limit)
        return ShellResponse(exit_code=proc.returncode, stdout=stdout, stderr=stderr)
    except subprocess.TimeoutExpired as exc:
        stdout = _truncate((exc.stdout or "") if isinstance(exc.stdout, str) else "", limit)
        stderr = _truncate((exc.stderr or "") if isinstance(exc.stderr, str) else "", limit)
        return ShellResponse(exit_code=124, stdout=stdout, stderr=stderr or "Command timed out")
    except Exception as exc:
        return ShellResponse(exit_code=1, stdout="", stderr=str(exc))
