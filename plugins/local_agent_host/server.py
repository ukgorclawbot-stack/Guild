"""Local agent host FastAPI server."""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import hashlib
import threading
import time
import uuid
from datetime import datetime, timezone
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.error import URLError
from urllib.request import urlopen

import aiohttp
from fastapi import (
    Depends,
    FastAPI,
    Header,
    HTTPException,
    Query,
    Request,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from plugins.local_agent_host.continue_loop import (
    ContinueLoopConfig,
    run_until_terminal,
)
from plugins.local_agent_host.step_back import (
    HardBlockQualification,
    classify_outcome,
    resolve_step_back_command_plan,
)

# Omnidirectional discovery event emitter
try:
    from uaf.work_packet_event_emitter import WorkPacketEventEmitter
    _event_emitter = WorkPacketEventEmitter.get_instance()
except ImportError:
    _event_emitter = None  # Graceful degradation if not available


def _atomic_write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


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
    log_enabled: bool
    log_dir: Path
    log_payloads: bool
    log_max_payload_chars: int
    log_redact_keys: set[str]
    log_redact_patterns: list[str]


class TunnelStatus(BaseModel):
    running: bool
    provider: Optional[str] = None
    public_url: Optional[str] = None
    api_addr: Optional[str] = None


class TunnelStartRequest(BaseModel):
    provider: Optional[str] = None
    funnel: Optional[bool] = None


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


class RuntimeUnitSpecPayload(BaseModel):
    unitId: str
    command: str
    args: list[str] = Field(default_factory=list)
    cwd: Optional[str] = None
    env: Dict[str, str] = Field(default_factory=dict)
    killTree: bool = True
    jobObject: bool = True


class RuntimeUnitRunPayload(BaseModel):
    spec: RuntimeUnitSpecPayload
    timeoutSec: Optional[int] = None
    captureLogs: bool = True
    dryRun: bool = False


class RuntimeUnitStopPayload(BaseModel):
    unitId: str


class InferenceModelsListPayload(BaseModel):
    roots: Optional[list[str]] = None
    extensions: Optional[list[str]] = None
    maxDepth: int = 4
    maxEntries: int = 200


class InferenceModelsRecommendPayload(BaseModel):
    purpose: str = "both"  # chat|embeddings|both
    prefer: str = "small"  # small|quality
    maxSizeGb: Optional[float] = None

    roots: Optional[list[str]] = None
    extensions: Optional[list[str]] = None
    maxDepth: int = 6
    maxEntries: int = 500


class InferenceModelsBootstrapPayload(BaseModel):
    purpose: str = "both"  # chat|embeddings|both
    prefer: str = "small"  # small|quality
    maxSizeGb: Optional[float] = None

    roots: Optional[list[str]] = None
    extensions: Optional[list[str]] = None
    maxDepth: int = 6
    maxEntries: int = 500

    apply: bool = False
    rollbackOnFailure: bool = True
    backendTypeOverride: Optional[str] = None
    autoPort: bool = True
    chatPort: Optional[int] = None
    embeddingsPort: Optional[int] = None
    waitReadySec: int = 3
    setActiveChat: bool = True
    setActiveEmbeddings: bool = False


class InferenceBackendRunPayload(BaseModel):
    backendId: str
    openaiBaseUrl: str
    openaiHeaders: Optional[Dict[str, str]] = None
    unitSpec: RuntimeUnitSpecPayload
    timeoutSec: Optional[int] = None
    captureLogs: bool = True
    dryRun: bool = False
    setActive: bool = True


class InferenceBackendActivatePayload(BaseModel):
    backendId: str


class InferenceBackendStopPayload(BaseModel):
    backendId: str
    clearActiveIfMatches: bool = True


class InferenceBackendRemovePayload(BaseModel):
    backendId: str
    clearActiveIfMatches: bool = True


class InferenceActiveClearPayload(BaseModel):
    clear: bool = True


class InferenceStubRunPayload(BaseModel):
    backendId: str = "stub"
    modelId: str = "aas-stub"
    port: Optional[int] = None
    setActive: bool = True
    dryRun: bool = False


class InferenceModelLoadPayload(BaseModel):
    backendType: str = "llama_cpp_server"
    backendId: Optional[str] = None

    modelId: Optional[str] = None
    modelPath: Optional[str] = None
    modelRoots: Optional[list[str]] = None

    port: Optional[int] = None
    openaiHeaders: Optional[Dict[str, str]] = None
    serverBin: Optional[str] = None
    extraArgs: Optional[list[str]] = None

    setActive: bool = True
    waitReadySec: int = 0
    dryRun: bool = False


class WorkPacketCreatePayload(BaseModel):
    packetId: Optional[str] = None
    title: str
    goal: Optional[str] = None
    constraints: list[str] = Field(default_factory=list)
    verifyCommands: list[str] = Field(default_factory=list)


class WorkPacketNotePayload(BaseModel):
    packetId: str
    text: str
    author: Optional[str] = None


class WorkPacketDelegateRuntimePayload(BaseModel):
    packetId: str
    spec: RuntimeUnitSpecPayload
    timeoutSec: Optional[int] = None
    captureLogs: bool = True
    dryRun: bool = False
    delegationExtensions: Optional[Dict[str, Any]] = None
    note: Optional[str] = None


class WorkPacketDelegateRuntimeAutoPayload(BaseModel):
    packetId: str
    role: str = "task"
    command: str
    args: list[str] = Field(default_factory=list)
    cwd: Optional[str] = None
    env: Dict[str, str] = Field(default_factory=dict)
    timeoutSec: Optional[int] = None
    captureLogs: bool = True
    dryRun: bool = False
    killTree: bool = True
    jobObject: bool = True
    delegationExtensions: Optional[Dict[str, Any]] = None
    note: Optional[str] = None


class WorkPacketVerifyPayload(BaseModel):
    packetId: str
    commands: Optional[list[str]] = None
    timeoutSec: Optional[int] = None


class WorkPacketSetStatePayload(BaseModel):
    packetId: str
    state: str
    author: Optional[str] = None
    note: Optional[str] = None


class WorkPacketAdvancePayload(BaseModel):
    packetId: str
    phase: str
    state: Optional[str] = None
    author: Optional[str] = None
    text: Optional[str] = None


class WorkPacketDelegateVerifyPayload(BaseModel):
    packetId: str
    timeoutSec: Optional[int] = None
    note: Optional[str] = None


class WorkPacketChatTerminalPayload(BaseModel):
    packetId: str
    role: str = "verify"
    runId: Optional[str] = "latest"
    attemptsUsed: int = 0
    retryBudget: int = 3
    pollSec: float = 1.0
    maxPolls: int = 120
    alternativePathAttempted: bool = False
    externalUnblockRequired: bool = False
    unblockInputs: list[str] = Field(default_factory=list)
    softBlockCommands: list[str] = Field(default_factory=list)
    autoSoftBlockPlanId: Optional[str] = None
    autoSoftBlockPlanPath: Optional[str] = None
    cancelOnTimeout: bool = True
    cancelTokenPath: Optional[str] = None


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


def _split_env_list(raw: Optional[str]) -> list[str]:
    if not raw:
        return []
    return [item.strip() for item in raw.split(",") if item.strip()]


def _truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + "\n...<truncated>"


def _safe_work_packet_id(packet_id: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", str(packet_id)).strip("-._")
    return cleaned or "packet"


def _safe_role_id(role: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", str(role)).strip("-._")
    return cleaned or "task"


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
    tunnel_api_addr = os.getenv(
        "AAS_LOCAL_AGENT_TUNNEL_API_ADDR", "http://127.0.0.1:4040"
    )
    tunnel_region = os.getenv("AAS_LOCAL_AGENT_TUNNEL_REGION")
    tunnel_subdomain = os.getenv("AAS_LOCAL_AGENT_TUNNEL_SUBDOMAIN")
    tunnel_domain = os.getenv("AAS_LOCAL_AGENT_TUNNEL_DOMAIN")
    tunnel_auth_token = os.getenv("AAS_LOCAL_AGENT_TUNNEL_AUTH_TOKEN")
    tunnel_cloudflared_bin = os.getenv(
        "AAS_LOCAL_AGENT_TUNNEL_CLOUDFLARED_BIN", "cloudflared"
    )
    tunnel_cloudflared_hostname = os.getenv(
        "AAS_LOCAL_AGENT_TUNNEL_CLOUDFLARED_HOSTNAME"
    )
    tunnel_cloudflared_quick = _env_flag(
        "AAS_LOCAL_AGENT_TUNNEL_CLOUDFLARED_QUICK", True
    )
    tunnel_cloudflared_url = os.getenv("AAS_LOCAL_AGENT_TUNNEL_CLOUDFLARED_URL")
    tunnel_tailscale_bin = os.getenv(
        "AAS_LOCAL_AGENT_TUNNEL_TAILSCALE_BIN", "tailscale"
    )
    tunnel_tailscale_hostname = os.getenv("AAS_LOCAL_AGENT_TUNNEL_TAILSCALE_HOSTNAME")
    tunnel_tailscale_funnel = _env_flag(
        "AAS_LOCAL_AGENT_TUNNEL_TAILSCALE_FUNNEL", False
    )
    tunnel_tailscale_url = os.getenv("AAS_LOCAL_AGENT_TUNNEL_TAILSCALE_URL")

    lmstudio_base_url = (
        _env_first("LMSTUDIO_BASE_URL", "LM_STUDIO_BASE_URL")
        or "http://localhost:1234/api/v1"
    )
    lmstudio_openai_base_url = (
        _env_first("LMSTUDIO_OPENAI_BASE_URL", "LM_STUDIO_OPENAI_BASE_URL")
        or "http://localhost:1234/v1"
    )
    lmstudio_anthropic_base_url = (
        _env_first("LMSTUDIO_ANTHROPIC_BASE_URL", "LM_STUDIO_ANTHROPIC_BASE_URL")
        or "http://localhost:1234/v1"
    )
    lmstudio_api_mode_raw = (
        _env_first("LMSTUDIO_API_MODE", "LM_STUDIO_API_MODE") or "auto"
    )
    lmstudio_api_mode = _detect_api_mode(lmstudio_api_mode_raw, lmstudio_base_url)
    lmstudio_model = _env_first("LMSTUDIO_MODEL", "LM_STUDIO_MODEL")
    lmstudio_api_key = _env_first("LMSTUDIO_API_KEY", "LM_STUDIO_API_KEY")

    log_enabled = _env_flag("AAS_LOCAL_AGENT_LOG_ENABLED", False)
    log_dir_raw = os.getenv("AAS_LOCAL_AGENT_LOG_DIR", "artifacts/local_agent/logs")
    log_dir = Path(log_dir_raw).expanduser().resolve()
    log_payloads = _env_flag("AAS_LOCAL_AGENT_LOG_PAYLOADS", False)
    log_max_payload_chars = int(
        os.getenv("AAS_LOCAL_AGENT_LOG_MAX_PAYLOAD_CHARS", "4000")
    )
    log_redact_keys_raw = os.getenv(
        "AAS_LOCAL_AGENT_LOG_REDACT_KEYS",
        "authorization,token,api_key,secret,password,passwd,key",
    )
    log_redact_keys = {item.lower() for item in _split_env_list(log_redact_keys_raw)}
    log_redact_patterns = _split_env_list(
        os.getenv("AAS_LOCAL_AGENT_LOG_REDACT_PATTERNS", "")
    )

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
        log_enabled=log_enabled,
        log_dir=log_dir,
        log_payloads=log_payloads,
        log_max_payload_chars=log_max_payload_chars,
        log_redact_keys=log_redact_keys,
        log_redact_patterns=log_redact_patterns,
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


def _lmstudio_headers(
    config: LocalAgentConfig, extra: Optional[Dict[str, str]] = None
) -> Dict[str, str]:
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
    try:
        timeout = aiohttp.ClientTimeout(
            total=15, connect=3, sock_connect=3, sock_read=15
        )
        async with aiohttp.ClientSession(timeout=timeout) as session:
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
    except HTTPException:
        raise
    except (aiohttp.ClientError, OSError, TimeoutError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


async def _proxy_stream(
    method: str,
    url: str,
    payload: Optional[Dict[str, Any]] = None,
    params: Optional[Dict[str, Any]] = None,
    headers: Optional[Dict[str, str]] = None,
) -> StreamingResponse:
    timeout = aiohttp.ClientTimeout(
        total=None, connect=3, sock_connect=3, sock_read=None
    )
    session = aiohttp.ClientSession(timeout=timeout)
    try:
        resp = await session.request(
            method,
            url,
            json=payload,
            params=params,
            headers=headers,
        )
    except (aiohttp.ClientError, OSError, TimeoutError) as exc:
        await session.close()
        raise HTTPException(status_code=503, detail=str(exc)) from exc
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


class LocalAgentLogger:
    def __init__(self, config: LocalAgentConfig) -> None:
        self.enabled = config.log_enabled
        self.log_dir = config.log_dir
        self.log_payloads = config.log_payloads
        self.max_payload_chars = max(256, config.log_max_payload_chars)
        self.redact_keys = {key.lower() for key in config.log_redact_keys}
        self.redact_patterns = [
            re.compile(pattern, re.IGNORECASE)
            for pattern in config.log_redact_patterns
            if pattern
        ]
        self._blocked_keys = {
            "content",
            "data",
            "file",
            "files",
            "image",
            "images",
            "audio",
            "bytes",
            "buffer",
            "blob",
        }
        self._lock = threading.Lock()
        self._session_id = uuid.uuid4().hex
        self._log_path: Optional[Path] = None
        if self.enabled:
            self.log_dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            self._log_path = (
                self.log_dir / f"local_agent_{stamp}_{self._session_id[:8]}.jsonl"
            )

    def classify_path(self, path: str) -> str:
        if path in {"/tool", "/shell/run"}:
            return "tool_command"
        if path.startswith("/fs/"):
            return "fs_operation"
        if path == "/chat":
            return "chat"
        if path.startswith("/lmstudio/"):
            return "lmstudio_proxy"
        if path.startswith("/v1/"):
            return "openai_proxy"
        return "local_agent_request"

    def _redact_text(self, text: str) -> str:
        output = text
        for pattern in self.redact_patterns:
            output = pattern.sub("<redacted>", output)
        return _truncate(output, self.max_payload_chars)

    def _sanitize_value(self, value: Any) -> Any:
        if isinstance(value, dict):
            sanitized: Dict[str, Any] = {}
            for key, item in value.items():
                key_lower = str(key).lower()
                if key_lower in self.redact_keys or key_lower in self._blocked_keys:
                    sanitized[key] = "<redacted>"
                else:
                    sanitized[key] = self._sanitize_value(item)
            return sanitized
        if isinstance(value, list):
            return [self._sanitize_value(item) for item in value]
        if isinstance(value, str):
            return self._redact_text(value)
        return value

    def _should_capture_payload(self, request: Request) -> bool:
        if not self.log_payloads:
            return False
        if request.method not in {"POST", "PUT", "PATCH"}:
            return False
        path = request.url.path
        if path in {"/fs/write-stream", "/fs/read-stream"}:
            return False
        content_type = request.headers.get("content-type", "")
        return "application/json" in content_type.lower()

    async def capture_payload(self, request: Request) -> Optional[Dict[str, Any]]:
        if not self._should_capture_payload(request):
            return None
        content_length = request.headers.get("content-length")
        max_bytes = self.max_payload_chars
        if content_length:
            try:
                length_int = int(content_length)
            except ValueError:
                length_int = None
            if length_int and length_int > max_bytes:
                return {
                    "payload_bytes": length_int,
                    "payload_truncated": True,
                }
        body = await request.body()
        request._body = body
        if not body:
            return {"payload_bytes": 0}
        if len(body) > max_bytes:
            return {
                "payload_bytes": len(body),
                "payload_truncated": True,
            }
        try:
            decoded = json.loads(body)
        except json.JSONDecodeError:
            text = body.decode("utf-8", errors="ignore")
            return {
                "payload_bytes": len(body),
                "payload_text": self._redact_text(text),
            }
        return {
            "payload_bytes": len(body),
            "payload": self._sanitize_value(decoded),
        }

    def write_event(
        self, event_type: str, data: Dict[str, Any], session_id: Optional[str] = None
    ) -> None:
        if not self.enabled or not self._log_path:
            return
        event = {
            "schema": "MerlinSessionEvent",
            "version": "1.0.0",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "session_id": session_id or self._session_id,
            "source": {"service": "local_agent_host", "component": "http"},
            "event_type": event_type,
            "data": data,
        }
        payload = json.dumps(event, ensure_ascii=True)
        with self._lock:
            self._log_path.parent.mkdir(parents=True, exist_ok=True)
            with self._log_path.open("a", encoding="utf-8") as handle:
                handle.write(payload + "\n")


class TunnelManager:
    def __init__(self, config: LocalAgentConfig):
        self._config = config
        self._process: Optional[subprocess.Popen] = None
        self._public_url: Optional[str] = None
        self._provider: Optional[str] = None
        self._running_flag = False
        self._output_thread: Optional[threading.Thread] = None
        self._status_path = (
            self._config.log_dir.parent / "tunnel_status.json"
        ).resolve()

    def _write_status_file(self, status: "TunnelStatus") -> None:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "running": status.running,
            "provider": status.provider,
            "public_url": status.public_url,
            "api_addr": status.api_addr,
            "local_url": f"http://{self._config.host}:{self._config.port}",
            "token_required": bool(_auth_token_from_env()),
        }
        try:
            self._status_path.parent.mkdir(parents=True, exist_ok=True)
            self._status_path.write_text(
                json.dumps(payload, indent=2), encoding="utf-8"
            )
        except Exception:
            pass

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
        matches = re.findall(r"https?://[^\s\"]+", line)
        if not matches:
            return
        for url in matches:
            if re.search(
                r"(trycloudflare\.com|cfargotunnel\.com|ngrok(?:-free)?\.app|ngrok\.io|ts\.net)",
                url,
                re.IGNORECASE,
            ):
                self._public_url = url
                return

    def _start_output_reader(self) -> None:
        proc = self._process
        stdout = None if proc is None else proc.stdout
        if stdout is None:
            return

        stdout_any: Any = stdout

        def _reader() -> None:
            for raw in stdout_any:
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
            raise HTTPException(
                status_code=500, detail="cloudflared not found"
            ) from exc
        self._provider = "cloudflared"
        self._running_flag = True
        if self._config.tunnel_cloudflared_url:
            self._public_url = self._config.tunnel_cloudflared_url
        elif self._config.tunnel_cloudflared_hostname:
            self._public_url = f"https://{self._config.tunnel_cloudflared_hostname}"
        self._start_output_reader()
        return self.status()

    def _start_tailscale(self, funnel: Optional[bool] = None) -> TunnelStatus:
        if self._running():
            return self.status()
        target_url = f"http://127.0.0.1:{self._config.port}"
        use_funnel = self._config.tunnel_tailscale_funnel if funnel is None else funnel
        if use_funnel:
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

    def start(
        self, provider: Optional[str], funnel: Optional[bool] = None
    ) -> TunnelStatus:
        selected = provider or self._config.tunnel_provider
        if self._provider and self._provider != selected:
            self.stop()
        if selected == "ngrok":
            return self._start_ngrok()
        if selected == "cloudflared":
            return self._start_cloudflared()
        if selected == "tailscale":
            return self._start_tailscale(funnel=funnel)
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
        status = TunnelStatus(
            running=running,
            provider=self._provider if running else None,
            public_url=self._public_url if running else None,
            api_addr=self._config.tunnel_api_addr if running else None,
        )
        self._write_status_file(status)
        return status


class QueueManager:
    def __init__(self, config: LocalAgentConfig) -> None:
        self._config = config
        self._enabled = _env_flag("AAS_LOCAL_AGENT_QUEUE_ENABLED", True)
        base_dir = Path(
            os.getenv("AAS_LOCAL_AGENT_QUEUE_DIR", "artifacts/local_agent/queue")
        )
        self._queue_dir = base_dir
        self._processed_dir = Path(
            os.getenv(
                "AAS_LOCAL_AGENT_QUEUE_PROCESSED_DIR", "artifacts/local_agent/processed"
            )
        )
        self._results_dir = Path(
            os.getenv(
                "AAS_LOCAL_AGENT_QUEUE_RESULTS_DIR", "artifacts/local_agent/results"
            )
        )
        self._poll_interval = float(os.getenv("AAS_LOCAL_AGENT_QUEUE_POLL_SEC", "1.0"))
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()

    def start(self) -> None:
        if not self._enabled or self._thread is not None:
            return
        self._queue_dir.mkdir(parents=True, exist_ok=True)
        self._processed_dir.mkdir(parents=True, exist_ok=True)
        self._results_dir.mkdir(parents=True, exist_ok=True)
        self._thread = threading.Thread(
            target=self._run, name="local-agent-queue", daemon=True
        )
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
        self.logger = LocalAgentLogger(config)

        from plugins.local_agent_host.runtime_units import RuntimeUnitRunner

        units_dir = (
            Path(os.getenv("AAS_LOCAL_AGENT_UNITS_DIR", "artifacts/local_agent/units"))
            .expanduser()
            .resolve()
        )
        self.units = RuntimeUnitRunner(base_dir=units_dir)

        # Inference backend registry (MVP): in-memory, per-process.
        self.inference_lock = threading.Lock()
        self.inference_state_path = (
            Path(
                os.getenv(
                    "AAS_LOCAL_AGENT_INFERENCE_STATE_FILE",
                    "artifacts/local_agent/inference_state.json",
                )
            )
            .expanduser()
            .resolve()
        )

        self.inference_active_backend_id: Optional[str] = None
        self.inference_active_openai_base_url: Optional[str] = None
        self.inference_active_openai_headers: Optional[Dict[str, str]] = None
        self.inference_backends: Dict[str, Dict[str, Any]] = {}

        self._load_inference_state()

        self.work_packets_dir = (
            Path(
                os.getenv(
                    "AAS_LOCAL_AGENT_WORK_PACKETS_DIR",
                    "artifacts/local_agent/work_packets",
                )
            )
            .expanduser()
            .resolve()
        )
        self.work_packet_traces_dir = (
            Path(
                os.getenv(
                    "AAS_LOCAL_AGENT_WORK_PACKET_TRACES_DIR",
                    "artifacts/local_agent/work_packet_traces",
                )
            )
            .expanduser()
            .resolve()
        )

    def _load_inference_state(self) -> None:
        path = self.inference_state_path
        if not path.exists():
            return
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return
        active_backend_id = str(payload.get("activeBackendId") or "").strip() or None
        backends = payload.get("backends") or {}
        if isinstance(backends, dict):
            for backend_id, record in backends.items():
                if not isinstance(record, dict):
                    continue
                bid = str(backend_id).strip()
                if not bid:
                    continue
                unit_id = str(record.get("unitId") or "").strip()
                openai_base_url = str(record.get("openaiBaseUrl") or "").strip()
                if not unit_id or not openai_base_url:
                    continue
                self.inference_backends[bid] = {
                    "backendId": bid,
                    "unitId": unit_id,
                    "openaiBaseUrl": openai_base_url,
                    "openaiHeaders": {},
                }

        self.inference_active_backend_id = active_backend_id
        if active_backend_id and active_backend_id in self.inference_backends:
            record = self.inference_backends[active_backend_id]
            self.inference_active_openai_base_url = (
                str(record.get("openaiBaseUrl") or "").strip() or None
            )
            self.inference_active_openai_headers = {}

    def persist_inference_state(self) -> None:
        payload: Dict[str, Any] = {
            "schemaName": "LocalAgentInferenceState",
            "schemaVersion": "1.0.0",
            "generatedUtc": datetime.now(timezone.utc).isoformat(),
            "activeBackendId": self.inference_active_backend_id,
            "backends": {
                backend_id: {
                    "unitId": str(record.get("unitId") or "").strip(),
                    "openaiBaseUrl": str(record.get("openaiBaseUrl") or "").strip(),
                }
                for backend_id, record in sorted(self.inference_backends.items())
            },
        }
        try:
            _atomic_write_json(self.inference_state_path, payload)
        except Exception:
            pass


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


def _runtime_unit_status_payload(handle: Any) -> Dict[str, Any]:
    return {
        "schemaName": "RuntimeUnitStatus",
        "schemaVersion": "1.0.0",
        "generatedUtc": datetime.now(timezone.utc).isoformat(),
        "unitId": getattr(handle, "unit_id", None) or getattr(handle, "unitId", ""),
        "state": getattr(handle, "state", "unknown"),
        "pid": getattr(handle, "pid", None),
        "startedUtc": getattr(handle, "started_utc", None),
        "endedUtc": getattr(handle, "ended_utc", None),
        "exitCode": getattr(handle, "exit_code", None),
        "logDir": getattr(handle, "log_dir", None),
    }


def _inference_backend_status_payload(
    *,
    backend_id: str,
    openai_base_url: str,
    unit_id: Optional[str],
    unit_status: Optional[Dict[str, Any]],
    active: bool,
) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "schemaName": "InferenceBackendStatus",
        "schemaVersion": "1.0.0",
        "generatedUtc": datetime.now(timezone.utc).isoformat(),
        "backendId": backend_id,
        "openaiBaseUrl": openai_base_url,
        "active": bool(active),
        "unitId": unit_id,
        "extensions": {},
    }
    if unit_status is not None:
        payload["unitStatus"] = unit_status
    return payload


def _chunk_to_text(chunk: Any) -> str:
    if chunk is None:
        return ""
    if isinstance(chunk, str):
        return chunk
    if isinstance(chunk, memoryview):
        return chunk.tobytes().decode("utf-8", errors="ignore")
    if isinstance(chunk, (bytes, bytearray)):
        return bytes(chunk).decode("utf-8", errors="ignore")
    return str(chunk)


def _openai_v1_base_url() -> str:
    # Allow AAS to switch /v1 proxies to an AAS-managed inference backend.
    return (
        _state.inference_active_openai_base_url
        or _state.config.lmstudio_openai_base_url
    )


def _openai_v1_headers() -> Dict[str, str]:
    if _state.inference_active_openai_base_url:
        # Do not leak LM Studio auth headers to non-LMStudio providers.
        return dict(_state.inference_active_openai_headers or {})
    return _lmstudio_headers(_state.config)


def _free_port() -> int:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    _, port = sock.getsockname()
    sock.close()
    return int(port)


def _env_first_stripped(*names: str) -> Optional[str]:
    for name in names:
        v = os.getenv(name)
        if v and v.strip():
            return v.strip()
    return None


def _wait_http_ready(url: str, *, timeout_sec: int) -> bool:
    if timeout_sec <= 0:
        return True
    deadline = time.time() + int(timeout_sec)
    while time.time() < deadline:
        try:
            # Avoid importing requests; stdlib is enough.
            with urlopen(url, timeout=1) as resp:
                if 200 <= int(resp.status) < 500:
                    return True
        except Exception:
            time.sleep(0.1)
    return False


def _read_stderr_tail(log_dir: Optional[str], *, max_bytes: int = 8000) -> str:
    if not log_dir:
        return ""
    try:
        path = Path(str(log_dir)) / "stderr.log"
        if not path.exists() or not path.is_file():
            return ""
        data = path.read_bytes()
        if len(data) > int(max_bytes):
            data = data[-int(max_bytes) :]
        return data.decode("utf-8", errors="replace")
    except Exception:
        return ""


def _read_tail(path: Path, *, max_bytes: int) -> str:
    try:
        if not path.exists() or not path.is_file():
            return ""
        data = path.read_bytes()
        if len(data) > int(max_bytes):
            data = data[-int(max_bytes) :]
        return data.decode("utf-8", errors="replace")
    except Exception:
        return ""


def _model_id_from_path(p: str) -> str:
    try:
        return Path(str(p)).stem
    except Exception:
        return str(p)


def _pick_backend_type_for_load() -> str:
    # Choose a backend type based on local availability.
    try:
        import importlib.util

        if importlib.util.find_spec("llama_cpp.server") is not None:
            return "llama_cpp_python_server"
    except Exception:
        pass

    server_bin = _env_first_stripped(
        "AAS_INFERENCE_LLAMA_CPP_SERVER_BIN", "AAS_LLAMA_CPP_SERVER_BIN"
    )
    if server_bin:
        try:
            resolved = Path(server_bin).expanduser().resolve()
            _ensure_allowed_path(resolved, _state.config.allowed_roots)
            if resolved.exists():
                return "llama_cpp_server"
        except Exception:
            pass

    return "stub"


def _model_size_gb(size_bytes: int) -> float:
    try:
        return float(size_bytes) / (1024.0**3)
    except Exception:
        return 0.0


def _prefer_sort_key(*, entry: Any, prefer: str) -> tuple:
    # Prefer: "small" => smaller first; "quality" => larger first.
    size = int(getattr(entry, "size_bytes", 0) or 0)
    prefer = (prefer or "small").strip().lower()
    if prefer == "quality":
        return (-size,)
    return (size,)


def _select_candidate(
    entries: list[Any], *, purpose: str, prefer: str, max_size_gb: Optional[float]
) -> Optional[Any]:
    purpose = (purpose or "").strip().lower()

    def _eligible(e: Any) -> bool:
        tags = set(getattr(e, "tags", []) or [])
        if "mmproj" in tags:
            return False
        if purpose == "embeddings":
            return "embedding" in tags
        if purpose == "chat":
            # Heuristic: prefer coder/instruct if possible.
            return True
        return True

    candidates = [e for e in entries if _eligible(e)]
    if not candidates:
        return None

    if purpose == "chat":
        # Apply a soft preference ordering.
        def _rank(e: Any) -> tuple:
            tags = set(getattr(e, "tags", []) or [])
            # lower rank is better
            rank = 9
            if "coder" in tags:
                rank = 0
            elif "instruct" in tags:
                rank = 1
            return (rank, *_prefer_sort_key(entry=e, prefer=prefer))

        candidates.sort(key=_rank)
    else:
        candidates.sort(key=lambda e: _prefer_sort_key(entry=e, prefer=prefer))

    if max_size_gb is not None:
        limit = float(max_size_gb)
        filtered = [
            e
            for e in candidates
            if _model_size_gb(int(getattr(e, "size_bytes", 0) or 0)) <= limit
        ]
        if filtered:
            return filtered[0]

    return candidates[0]


def _bootstrap_plan_from_recommend_result(
    recommend_result: Dict[str, Any],
    *,
    apply: bool,
    purpose: str,
    wait_ready_sec: int,
    set_active_chat: bool,
    set_active_embeddings: bool,
    auto_port: bool,
    chat_port: Optional[int],
    embeddings_port: Optional[int],
    backend_type_override: Optional[str],
) -> list[Dict[str, Any]]:
    recs = recommend_result.get("recommendations") or []
    if not isinstance(recs, list):
        return []

    purpose = (purpose or "both").strip().lower()
    want_chat = purpose in {"chat", "both"}
    want_emb = purpose in {"embeddings", "both"}

    emb: list[Dict[str, Any]] = []
    chat: list[Dict[str, Any]] = []

    for rec in recs:
        if not isinstance(rec, dict):
            continue
        rec_purpose = str(rec.get("purpose") or "").strip().lower()
        if rec_purpose == "chat" and not want_chat:
            continue
        if rec_purpose == "embeddings" and not want_emb:
            continue
        lp = rec.get("loadPayload")
        if not isinstance(lp, dict):
            continue

        payload = dict(lp)
        payload["dryRun"] = not bool(apply)
        payload["waitReadySec"] = int(wait_ready_sec)

        if backend_type_override:
            payload["backendType"] = str(backend_type_override)

        if rec_purpose == "chat":
            payload["setActive"] = bool(set_active_chat)
            if chat_port is not None:
                payload["port"] = int(chat_port)
            elif auto_port:
                payload.pop("port", None)
            chat.append(payload)
        elif rec_purpose == "embeddings":
            payload["setActive"] = bool(set_active_embeddings)
            if embeddings_port is not None:
                payload["port"] = int(embeddings_port)
            elif auto_port:
                payload.pop("port", None)
            emb.append(payload)

    return emb[:1] + chat[:1]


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

    @app.middleware("http")
    async def _log_requests(request: Request, call_next):
        logger = _state.logger
        if not logger.enabled:
            return await call_next(request)
        start = time.perf_counter()
        session_id = request.headers.get("x-merlin-session-id") or request.headers.get(
            "x-session-id"
        )
        request_id = str(uuid.uuid4())
        payload_info = await logger.capture_payload(request)
        error = None
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        except Exception as exc:
            error = str(exc)
            raise
        finally:
            duration_ms = int((time.perf_counter() - start) * 1000)
            data = {
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "query": request.url.query,
                "status_code": status_code,
                "duration_ms": duration_ms,
                "client": request.client.host if request.client else None,
                "user_agent": request.headers.get("user-agent"),
            }
            if session_id:
                data["session_id"] = session_id
            if payload_info:
                data.update(payload_info)
            if error:
                data["error"] = error
            event_type = logger.classify_path(request.url.path)
            logger.write_event(event_type, data, session_id=session_id)

    @app.get("/health")
    def health() -> Dict[str, Any]:
        return {"status": "ok"}

    @app.get("/system/info")
    def system_info(_: None = Depends(_verify_token)) -> Dict[str, Any]:
        tunnel = (
            _state.tunnel.status()
            if _state.config.tunnel_enabled
            else TunnelStatus(running=False)
        )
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
                sorted(_state.config.allowed_extensions)
                if _state.config.allowed_extensions
                else None
            ),
            "denied_extensions": sorted(_state.config.denied_extensions),
            "max_list_entries": _state.config.max_list_entries,
            "log_enabled": _state.config.log_enabled,
            "log_dir": str(_state.config.log_dir),
            "log_payloads": _state.config.log_payloads,
            "log_max_payload_chars": _state.config.log_max_payload_chars,
            "log_redact_keys": sorted(_state.config.log_redact_keys),
            "log_redact_patterns": _state.config.log_redact_patterns,
            "tunnel_enabled": _state.config.tunnel_enabled,
            "tunnel_provider": _state.config.tunnel_provider,
            "tunnel_api_addr": _state.config.tunnel_api_addr,
            "tunnel_public_url": tunnel.public_url,
            "tunnel": tunnel.dict(),
            "queue": queue_status,
            "cwd": str(Path.cwd()),
        }

    @app.post("/tunnel/start")
    def tunnel_start(
        payload: TunnelStartRequest, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        if not _state.config.tunnel_enabled:
            raise HTTPException(status_code=400, detail="Tunnel disabled")
        return _state.tunnel.start(payload.provider, payload.funnel).dict()

    @app.post("/tunnel/stop")
    def tunnel_stop(_: None = Depends(_verify_token)) -> Dict[str, Any]:
        return _state.tunnel.stop().dict()

    @app.get("/tunnel/status")
    def tunnel_status(_: None = Depends(_verify_token)) -> Dict[str, Any]:
        return _state.tunnel.status().dict()

    @app.post("/queue/enqueue")
    def queue_enqueue(
        payload: QueueTask, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        return _state.queue.enqueue(payload)

    @app.get("/queue/status")
    def queue_status(_: None = Depends(_verify_token)) -> Dict[str, Any]:
        return _state.queue.status()

    @app.post("/shell/run")
    def shell_run(
        payload: ShellRequest, _: None = Depends(_verify_token)
    ) -> ShellResponse:
        if not _state.config.allow_shell:
            raise HTTPException(status_code=403, detail="Shell execution disabled")
        return _run_shell_command(
            payload.command, payload.timeout_sec, _state.config.max_output_chars
        )

    @app.post("/tool")
    def tool_run(
        payload: ShellRequest, _: None = Depends(_verify_token)
    ) -> ShellResponse:
        if not _state.config.allow_shell:
            raise HTTPException(status_code=403, detail="Shell execution disabled")
        return _run_shell_command(
            payload.command, payload.timeout_sec, _state.config.max_output_chars
        )

    @app.post("/runtime/unit/run")
    def runtime_unit_run(
        payload: RuntimeUnitRunPayload, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        if not _state.config.allow_shell:
            raise HTTPException(status_code=403, detail="Shell execution disabled")

        from plugins.local_agent_host.runtime_units import RuntimeUnitSpec

        cwd = payload.spec.cwd
        if cwd:
            _ensure_allowed_path(Path(cwd), _state.config.allowed_roots)

        spec = RuntimeUnitSpec(
            unit_id=str(payload.spec.unitId),
            command=str(payload.spec.command),
            args=[str(a) for a in (payload.spec.args or [])],
            cwd=str(cwd) if cwd else None,
            env={str(k): str(v) for k, v in (payload.spec.env or {}).items()},
            kill_tree=bool(payload.spec.killTree),
            job_object=bool(payload.spec.jobObject),
            capture_logs=bool(payload.captureLogs),
        )

        if payload.dryRun:
            fake = {
                "unit_id": spec.unit_id,
                "pid": None,
                "started_utc": None,
                "ended_utc": None,
                "exit_code": None,
                "state": "stopped",
                "log_dir": None,
            }
            return _runtime_unit_status_payload(fake)

        handle = _state.units.run(spec, timeout_sec=payload.timeoutSec)
        return _runtime_unit_status_payload(handle)

    @app.post("/runtime/unit/stop")
    def runtime_unit_stop(
        payload: RuntimeUnitStopPayload, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        if not _state.config.allow_shell:
            raise HTTPException(status_code=403, detail="Shell execution disabled")
        handle = _state.units.stop(str(payload.unitId))
        return _runtime_unit_status_payload(handle)

    @app.get("/runtime/unit/status/{unit_id}")
    def runtime_unit_status(
        unit_id: str, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        handle = _state.units.status(str(unit_id))
        return _runtime_unit_status_payload(handle)

    @app.get("/runtime/unit/list")
    def runtime_unit_list(_: None = Depends(_verify_token)) -> Dict[str, Any]:
        unit_ids = _state.units.list_unit_ids()
        items: list[Dict[str, Any]] = []
        for unit_id in unit_ids:
            try:
                items.append(_runtime_unit_status_payload(_state.units.status(unit_id)))
            except Exception:
                items.append(
                    {
                        "schemaName": "RuntimeUnitStatus",
                        "schemaVersion": "1.0.0",
                        "generatedUtc": datetime.now(timezone.utc).isoformat(),
                        "unitId": unit_id,
                        "state": "unknown",
                    }
                )
        return {
            "schemaName": "RuntimeUnitStatusList",
            "schemaVersion": "1.0.0",
            "generatedUtc": datetime.now(timezone.utc).isoformat(),
            "items": items,
        }

    @app.get("/runtime/unit/logs/{unit_id}")
    def runtime_unit_logs(
        unit_id: str,
        which: str = "both",
        max_bytes: int = 8000,
        _: None = Depends(_verify_token),
    ) -> Dict[str, Any]:
        which = (which or "both").strip().lower()
        if which not in {"stdout", "stderr", "both"}:
            raise HTTPException(status_code=400, detail="Invalid which")
        max_bytes = max(0, int(max_bytes))
        if max_bytes > 200_000:
            max_bytes = 200_000

        h = _state.units.status(str(unit_id))
        log_dir = getattr(h, "log_dir", None)
        if not log_dir:
            raise HTTPException(status_code=404, detail="No logs available")
        base = Path(str(log_dir))
        stdout_tail = ""
        stderr_tail = ""
        if which in {"stdout", "both"}:
            stdout_tail = _read_tail(base / "stdout.log", max_bytes=max_bytes)
        if which in {"stderr", "both"}:
            stderr_tail = _read_tail(base / "stderr.log", max_bytes=max_bytes)

        return {
            "unitId": str(unit_id),
            "logDir": str(base),
            "stdout": stdout_tail,
            "stderr": stderr_tail,
        }

    def _work_packet_path(packet_id: str) -> Path:
        safe = _safe_work_packet_id(packet_id)
        return _state.work_packets_dir / f"{safe}.json"

    def _work_packet_trace_path(packet_id: str) -> Path:
        safe = _safe_work_packet_id(packet_id)
        return _state.work_packet_traces_dir / f"{safe}.json"

    def _load_work_packet(packet_id: str) -> Dict[str, Any]:
        path = _work_packet_path(packet_id)
        if not path.exists():
            raise HTTPException(status_code=404, detail="Work packet not found")
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise HTTPException(
                status_code=500, detail="Work packet read failed"
            ) from exc
        if payload.get("schemaName") != "WorkPacket":
            raise HTTPException(status_code=500, detail="Work packet schema mismatch")
        return payload

    def _persist_work_packet(packet: Dict[str, Any]) -> None:
        packet_id = str(packet.get("packetId") or "").strip()
        if not packet_id:
            raise HTTPException(status_code=400, detail="Missing packetId")
        path = _work_packet_path(packet_id)
        _atomic_write_json(path, packet)

    @app.post("/work/packet/create")
    def work_packet_create(
        payload: WorkPacketCreatePayload, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        if _state.config.read_only:
            raise HTTPException(status_code=403, detail="Read-only mode enabled")

        packet_id = str(payload.packetId or "").strip()
        if not packet_id:
            packet_id = f"wp-{uuid.uuid4().hex[:12]}"

        safe_id = _safe_work_packet_id(packet_id)
        if not safe_id:
            raise HTTPException(status_code=400, detail="Invalid packetId")

        now = datetime.now(timezone.utc).isoformat()
        packet: Dict[str, Any] = {
            "schemaName": "WorkPacket",
            "schemaVersion": "1.0.0",
            "packetId": packet_id,
            "createdUtc": now,
            "updatedUtc": now,
            "state": "open",
            "title": str(payload.title).strip(),
            "goal": (str(payload.goal).strip() if payload.goal else None),
            "constraints": [str(x) for x in (payload.constraints or [])],
            "verifyCommands": [str(x) for x in (payload.verifyCommands or [])],
            "notes": [],
            "delegations": [],
            "extensions": {},
        }

        path = _work_packet_path(packet_id)
        if path.exists():
            raise HTTPException(status_code=409, detail="Work packet already exists")

        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            _persist_work_packet(packet)
            
            # Emit work packet created event
            if _event_emitter:
                try:
                    _event_emitter.emit(
                        event_type="WORK_PACKET_CREATED",
                        work_packet_id=packet_id,
                        source="local_agent_host",
                        metadata={
                            "title": packet.get("title"),
                            "state": packet.get("state"),
                            "constraints": packet.get("constraints", []),
                        }
                    )
                except Exception:
                    pass  # Non-blocking event emission
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(
                status_code=500, detail="Work packet write failed"
            ) from exc

        return packet

    def _work_packet_preset_names() -> list[str]:
        return ["repo-default", "fast", "none"]

    def _work_packet_preset_desc(name: str) -> str:
        name = str(name or "").strip().lower()
        if name == "fast":
            return "Fast verification subset."
        if name == "none":
            return "No default verify commands."
        return "Default repo verification."

    def _work_packet_preset_verify_commands(name: str) -> list[str]:
        name = str(name or "").strip().lower()
        if name == "none":
            return []
        if os.name == "nt":
            if name == "fast":
                return [
                    'powershell -NoProfile -Command "./eng/validate-contracts.ps1"',
                    '".venv/Scripts/python.exe" -m pytest -q tests/test_local_agent_work_packets.py tests/test_local_agent_work_packets_status.py tests/test_local_agent_work_packets_cli_smoke.py',
                ]
            return [
                'powershell -NoProfile -Command "./eng/validate-contracts.ps1"',
                '".venv/Scripts/python.exe" -m pytest -q',
            ]
        return ["python -m pytest -q"]

    def _work_packet_preset_item(name: str) -> Dict[str, Any]:
        key = str(name or "").strip().lower()
        if key not in {"repo-default", "fast", "none"}:
            raise HTTPException(status_code=404, detail="Preset not found")
        verify = _work_packet_preset_verify_commands(key)
        digest = hashlib.sha256(
            (key + "\n" + "\n".join(verify)).encode("utf-8", errors="replace")
        ).hexdigest()
        return {
            "name": key,
            "description": _work_packet_preset_desc(key),
            "verifyCommands": verify,
            "extensions": {"verifyCommandsSha256": digest},
        }

    def _work_packet_preset_digest(name: str) -> str:
        item = _work_packet_preset_item(name)
        ext = item.get("extensions") or {}
        digest = ext.get("verifyCommandsSha256")
        return str(digest or "")

    @app.post("/work/packet/init")
    def work_packet_init(
        payload: WorkPacketInitPayload, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        if _state.config.read_only:
            raise HTTPException(status_code=403, detail="Read-only mode enabled")

        packet_id = str(payload.packetId or "").strip()
        if not packet_id:
            raise HTTPException(status_code=400, detail="Missing packetId")

        preset = str(payload.preset or "").strip().lower() or "repo-default"
        if preset not in {"repo-default", "fast", "none"}:
            raise HTTPException(status_code=400, detail="Invalid preset")

        verify = payload.verifyCommands
        if verify is None:
            verify = _work_packet_preset_verify_commands(preset)

        req = WorkPacketCreatePayload(
            packetId=packet_id,
            title=(payload.title or f"Work Packet: {packet_id}"),
            goal=payload.goal,
            constraints=list(payload.constraints or []),
            verifyCommands=list(verify or []),
        )
        packet = work_packet_create(req, _)
        try:
            ext = packet.get("extensions")
            if not isinstance(ext, dict):
                ext = {}
            ext["initPreset"] = preset
            ext["initVerifySource"] = (
                "explicit" if payload.verifyCommands is not None else "preset"
            )
            ext["initPlatform"] = str(sys.platform)
            if payload.verifyCommands is None:
                ext["initPresetVerifyCommandsSha256"] = _work_packet_preset_digest(
                    preset
                )
            packet["extensions"] = ext
            packet["updatedUtc"] = datetime.now(timezone.utc).isoformat()
            _persist_work_packet(packet)
        except Exception:
            # If extension persistence fails, leave the packet created and
            # continue returning it.
            pass
        return packet

    @app.get("/work/packet/presets")
    def work_packet_presets(_: None = Depends(_verify_token)) -> Dict[str, Any]:
        items: list[Dict[str, Any]] = []
        for name in _work_packet_preset_names():
            items.append(_work_packet_preset_item(name))

        return {
            "schemaName": "WorkPacketPresetsResult",
            "schemaVersion": "1.0.0",
            "generatedUtc": datetime.now(timezone.utc).isoformat(),
            "platform": str(sys.platform),
            "items": items,
            "extensions": {},
        }

    @app.get("/work/packet/presets/{name}")
    def work_packet_preset_get(
        name: str, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        item = _work_packet_preset_item(name)
        return {
            "schemaName": "WorkPacketPresetResult",
            "schemaVersion": "1.0.0",
            "generatedUtc": datetime.now(timezone.utc).isoformat(),
            "platform": str(sys.platform),
            "item": item,
            "extensions": {},
        }

    @app.get("/work/packet/get/{packet_id}")
    def work_packet_get(
        packet_id: str, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        return _load_work_packet(str(packet_id))

    @app.get("/work/packet/list")
    def work_packet_list(_: None = Depends(_verify_token)) -> Dict[str, Any]:
        items: list[Dict[str, Any]] = []
        try:
            base = _state.work_packets_dir
            if base.exists() and base.is_dir():
                for p in sorted(base.glob("*.json"), key=lambda x: x.name.lower()):
                    try:
                        payload = json.loads(p.read_text(encoding="utf-8"))
                    except Exception:
                        continue
                    if payload.get("schemaName") != "WorkPacket":
                        continue
                    items.append(payload)
        except Exception:
            items = []

        return {
            "schemaName": "WorkPacketListResult",
            "schemaVersion": "1.0.0",
            "generatedUtc": datetime.now(timezone.utc).isoformat(),
            "items": items,
            "extensions": {},
        }

    @app.post("/work/packet/note")
    def work_packet_note(
        payload: WorkPacketNotePayload, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        if _state.config.read_only:
            raise HTTPException(status_code=403, detail="Read-only mode enabled")

        packet_id = str(payload.packetId).strip()
        if not packet_id:
            raise HTTPException(status_code=400, detail="Missing packetId")
        text = str(payload.text or "").strip()
        if not text:
            raise HTTPException(status_code=400, detail="Missing text")

        packet = _load_work_packet(packet_id)
        now = datetime.now(timezone.utc).isoformat()
        note = {
            "utc": now,
            "author": (str(payload.author).strip() if payload.author else None),
            "text": text,
        }
        notes = packet.get("notes")
        if not isinstance(notes, list):
            notes = []
        notes.append(note)
        packet["notes"] = notes
        packet["updatedUtc"] = now

        try:
            _persist_work_packet(packet)
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(
                status_code=500, detail="Work packet write failed"
            ) from exc

        return packet

    @app.get("/work/packet/status/{packet_id}")
    def work_packet_status(
        packet_id: str,
        role: Optional[str] = None,
        runId: Optional[str] = None,
        _: None = Depends(_verify_token),
    ) -> Dict[str, Any]:
        packet = _load_work_packet(str(packet_id))
        items: list[Dict[str, Any]] = []
        want_role = str(role or "").strip().lower() if role is not None else None
        want_run = str(runId or "").strip() if runId is not None else None

        delegations = packet.get("delegations")
        if want_run and want_run.strip().lower() == "latest":
            latest = None
            if isinstance(delegations, list):
                for d in delegations:
                    if not isinstance(d, dict):
                        continue
                    if str(d.get("kind") or "").strip() != "runtime_unit":
                        continue
                    ext = d.get("extensions") or {}
                    if not isinstance(ext, dict):
                        continue
                    if want_role:
                        have_role = str(ext.get("role") or "").strip().lower()
                        if have_role != want_role:
                            continue
                    rid = str(ext.get("runId") or "").strip()
                    if rid:
                        latest = rid
            want_run = latest
        if isinstance(delegations, list):
            for d in delegations:
                if not isinstance(d, dict):
                    continue
                kind = str(d.get("kind") or "").strip()
                ref = str(d.get("ref") or "").strip()
                if not kind or not ref:
                    continue
                if kind != "runtime_unit":
                    continue

                ext = d.get("extensions") or {}
                if not isinstance(ext, dict):
                    ext = {}

                if want_role:
                    have = str(ext.get("role") or "").strip().lower()
                    if have != want_role:
                        continue

                if want_run:
                    have_run = str(ext.get("runId") or "").strip()
                    if have_run != want_run:
                        continue

                unit_status = None
                try:
                    unit_status = _runtime_unit_status_payload(_state.units.status(ref))
                except Exception:
                    unit_status = {
                        "schemaName": "RuntimeUnitStatus",
                        "schemaVersion": "1.0.0",
                        "generatedUtc": datetime.now(timezone.utc).isoformat(),
                        "unitId": ref,
                        "state": "unknown",
                    }

                items.append(
                    {
                        "kind": "runtime_unit",
                        "ref": ref,
                        "unitStatus": unit_status,
                        "extensions": {str(k): v for k, v in ext.items()},
                    }
                )

        return {
            "schemaName": "WorkPacketStatusResult",
            "schemaVersion": "1.0.0",
            "generatedUtc": datetime.now(timezone.utc).isoformat(),
            "role": want_role if want_role else None,
            "runId": want_run if want_run else None,
            "packet": packet,
            "delegations": items,
            "extensions": {},
        }

    @app.get("/work/packet/logs/{packet_id}")
    def work_packet_logs(
        packet_id: str,
        role: Optional[str] = None,
        runId: Optional[str] = None,
        which: str = "both",
        max_bytes: int = 8000,
        _: None = Depends(_verify_token),
    ) -> Dict[str, Any]:
        packet = _load_work_packet(str(packet_id))
        which = (which or "both").strip().lower()
        if which not in {"stdout", "stderr", "both"}:
            raise HTTPException(status_code=400, detail="Invalid which")
        max_bytes = max(0, int(max_bytes))
        if max_bytes > 200_000:
            max_bytes = 200_000

        want_role = str(role or "").strip().lower() if role is not None else None
        want_run = str(runId or "").strip() if runId is not None else None

        items: list[Dict[str, Any]] = []
        delegations = packet.get("delegations")

        if want_run and want_run.strip().lower() == "latest":
            latest = None
            if isinstance(delegations, list):
                for d in delegations:
                    if not isinstance(d, dict):
                        continue
                    if str(d.get("kind") or "").strip() != "runtime_unit":
                        continue
                    ext = d.get("extensions") or {}
                    if not isinstance(ext, dict):
                        continue
                    if want_role:
                        have_role = str(ext.get("role") or "").strip().lower()
                        if have_role != want_role:
                            continue
                    rid = str(ext.get("runId") or "").strip()
                    if rid:
                        latest = rid
            want_run = latest

        if isinstance(delegations, list):
            for d in delegations:
                if not isinstance(d, dict):
                    continue
                kind = str(d.get("kind") or "").strip()
                ref = str(d.get("ref") or "").strip()
                if kind != "runtime_unit" or not ref:
                    continue

                ext = d.get("extensions") or {}
                if not isinstance(ext, dict):
                    ext = {}

                if want_role:
                    have = str(ext.get("role") or "").strip().lower()
                    if have != want_role:
                        continue
                if want_run:
                    have_run = str(ext.get("runId") or "").strip()
                    if have_run != want_run:
                        continue

                stdout_tail = ""
                stderr_tail = ""
                log_dir = None
                error = None
                try:
                    h = _state.units.status(ref)
                    log_dir = getattr(h, "log_dir", None)
                    if log_dir:
                        base = Path(str(log_dir))
                        if which in {"stdout", "both"}:
                            stdout_tail = _read_tail(
                                base / "stdout.log", max_bytes=max_bytes
                            )
                        if which in {"stderr", "both"}:
                            stderr_tail = _read_tail(
                                base / "stderr.log", max_bytes=max_bytes
                            )
                except Exception as exc:
                    error = str(exc)

                items.append(
                    {
                        "kind": "runtime_unit",
                        "ref": ref,
                        "unitId": ref,
                        "logDir": str(log_dir) if log_dir else None,
                        "stdout": stdout_tail,
                        "stderr": stderr_tail,
                        "error": error,
                        "extensions": {str(k): v for k, v in ext.items()},
                    }
                )

        return {
            "schemaName": "WorkPacketLogsResult",
            "schemaVersion": "1.0.0",
            "generatedUtc": datetime.now(timezone.utc).isoformat(),
            "packetId": str(packet.get("packetId") or packet_id),
            "role": want_role if want_role else None,
            "runId": want_run if want_run else None,
            "which": which,
            "maxBytes": int(max_bytes),
            "items": items,
            "extensions": {},
        }

    @app.get("/work/packet/verify-summary/{packet_id}")
    def work_packet_verify_summary(
        packet_id: str,
        role: str = "verify",
        runId: Optional[str] = None,
        failedOnly: bool = False,
        includeLogs: bool = False,
        which: str = "stderr",
        max_bytes: int = 8000,
        _: None = Depends(_verify_token),
    ) -> Dict[str, Any]:
        packet = _load_work_packet(str(packet_id))

        want_role = str(role or "verify").strip().lower() or "verify"
        want_run = str(runId or "").strip() if runId is not None else None

        which = (which or "stderr").strip().lower()
        if which not in {"stdout", "stderr", "both"}:
            raise HTTPException(status_code=400, detail="Invalid which")
        max_bytes = max(0, int(max_bytes))
        if max_bytes > 200_000:
            max_bytes = 200_000

        items: list[Dict[str, Any]] = []
        total = running = exited = failed = unknown = passed = 0

        delegations = packet.get("delegations")

        if want_run and want_run.strip().lower() == "latest":
            latest = None
            if isinstance(delegations, list):
                for d in delegations:
                    if not isinstance(d, dict):
                        continue
                    if str(d.get("kind") or "").strip() != "runtime_unit":
                        continue
                    ext = d.get("extensions") or {}
                    if not isinstance(ext, dict):
                        continue
                    have_role = str(ext.get("role") or "").strip().lower()
                    if want_role and have_role != want_role:
                        continue
                    rid = str(ext.get("runId") or "").strip()
                    if rid:
                        latest = rid
            want_run = latest

        if isinstance(delegations, list):
            for d in delegations:
                if not isinstance(d, dict):
                    continue
                if str(d.get("kind") or "").strip() != "runtime_unit":
                    continue
                ref = str(d.get("ref") or "").strip()
                if not ref:
                    continue

                ext = d.get("extensions") or {}
                if not isinstance(ext, dict):
                    ext = {}
                have_role = str(ext.get("role") or "").strip().lower()
                if want_role and have_role != want_role:
                    continue
                if want_run:
                    have_run = str(ext.get("runId") or "").strip()
                    if have_run != want_run:
                        continue

                total += 1
                try:
                    status_payload = _runtime_unit_status_payload(
                        _state.units.status(ref)
                    )
                except Exception:
                    status_payload = {
                        "schemaName": "RuntimeUnitStatus",
                        "schemaVersion": "1.0.0",
                        "generatedUtc": datetime.now(timezone.utc).isoformat(),
                        "unitId": ref,
                        "state": "unknown",
                    }

                state = str(status_payload.get("state") or "").strip().lower()
                exit_code = status_payload.get("exitCode")

                if state == "running":
                    running += 1
                elif state in {"exited", "stopped"}:
                    exited += 1
                    if exit_code is None:
                        pass
                    elif int(exit_code) == 0:
                        passed += 1
                    else:
                        failed += 1
                elif state == "failed":
                    failed += 1
                else:
                    unknown += 1

                is_fail = False
                if state == "failed":
                    is_fail = True
                elif state in {"exited", "stopped"}:
                    try:
                        is_fail = exit_code is not None and int(exit_code) != 0
                    except Exception:
                        is_fail = False

                if (not failedOnly) or is_fail:
                    items.append(
                        {
                            "ref": ref,
                            "unitStatus": status_payload,
                            "extensions": {str(k): v for k, v in ext.items()},
                        }
                    )

                    if includeLogs:
                        try:
                            h2 = _state.units.status(ref)
                            log_dir = getattr(h2, "log_dir", None)
                            if log_dir:
                                base = Path(str(log_dir))
                                stdout_tail = ""
                                stderr_tail = ""
                                if which in {"stdout", "both"}:
                                    stdout_tail = _read_tail(
                                        base / "stdout.log", max_bytes=max_bytes
                                    )
                                if which in {"stderr", "both"}:
                                    stderr_tail = _read_tail(
                                        base / "stderr.log", max_bytes=max_bytes
                                    )
                                items[-1]["extensions"]["logDir"] = str(log_dir)
                                items[-1]["extensions"]["stdoutTail"] = stdout_tail
                                items[-1]["extensions"]["stderrTail"] = stderr_tail
                        except Exception as exc:
                            items[-1]["extensions"]["logsError"] = str(exc)

        overall = "empty"
        if total == 0:
            overall = "empty"
        elif failed > 0:
            overall = "failed"
        elif running > 0:
            overall = "running"
        elif unknown > 0:
            overall = "unknown"
        else:
            # All exited/stopped with exitCode==0 counts as passed.
            overall = "passed" if passed == total else "unknown"

        return {
            "schemaName": "WorkPacketVerifySummaryResult",
            "schemaVersion": "1.0.0",
            "generatedUtc": datetime.now(timezone.utc).isoformat(),
            "packetId": str(packet.get("packetId") or packet_id),
            "role": want_role,
            "runId": want_run if want_run else None,
            "overall": overall,
            "totals": {
                "total": int(total),
                "running": int(running),
                "exited": int(exited),
                "failed": int(failed),
                "unknown": int(unknown),
                "passed": int(passed),
            },
            "items": items,
            "extensions": {},
        }

    @app.get("/work/packet/trace/{packet_id}")
    def work_packet_trace_get(
        packet_id: str, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        path = _work_packet_trace_path(str(packet_id))
        if not path.exists():
            raise HTTPException(status_code=404, detail="Work packet trace not found")
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise HTTPException(
                status_code=500, detail="Work packet trace read failed"
            ) from exc
        if not isinstance(payload, dict):
            raise HTTPException(status_code=500, detail="Work packet trace invalid")
        return payload

    @app.get("/work/packet/trace-list")
    def work_packet_trace_list(
        packetId: Optional[str] = None,
        _: None = Depends(_verify_token),
    ) -> Dict[str, Any]:
        base = _state.work_packet_traces_dir
        items: list[Dict[str, Any]] = []
        want_packet = str(packetId or "").strip() if packetId is not None else None
        want_safe = _safe_work_packet_id(want_packet) if want_packet else None

        if base.exists() and base.is_dir():
            paths = sorted(
                base.glob("*.json"),
                key=lambda p: p.stat().st_mtime if p.exists() else 0,
                reverse=True,
            )
            for p in paths:
                packet_guess = p.stem
                if want_safe and packet_guess != want_safe:
                    continue
                stat = p.stat()
                items.append(
                    {
                        "packetId": packet_guess,
                        "path": str(p),
                        "sizeBytes": int(stat.st_size),
                        "mtimeUtc": datetime.fromtimestamp(
                            stat.st_mtime, tz=timezone.utc
                        ).isoformat(),
                    }
                )

        return {
            "schemaName": "WorkPacketTraceListResult",
            "schemaVersion": "1.0.0",
            "generatedUtc": datetime.now(timezone.utc).isoformat(),
            "packetId": want_packet if want_packet else None,
            "items": items,
            "extensions": {},
        }

    @app.get("/work/packet/trace-index")
    def work_packet_trace_index(_: None = Depends(_verify_token)) -> Dict[str, Any]:
        base = _state.work_packet_traces_dir
        totals = {
            "files": 0,
            "complete": 0,
            "hard_block": 0,
            "soft_block": 0,
            "cancelled": 0,
            "in_progress": 0,
            "unknown": 0,
        }
        items: list[Dict[str, Any]] = []

        if base.exists() and base.is_dir():
            paths = sorted(
                base.glob("*.json"),
                key=lambda p: p.stat().st_mtime if p.exists() else 0,
                reverse=True,
            )
            for p in paths:
                totals["files"] += 1
                outcome = "unknown"
                terminal = False
                packet_id = p.stem
                try:
                    payload = json.loads(p.read_text(encoding="utf-8"))
                    if isinstance(payload, dict):
                        packet_id = str(payload.get("packetId") or packet_id)
                        result = payload.get("result") or {}
                        if isinstance(result, dict):
                            outcome = (
                                str(result.get("outcome") or "unknown").strip().lower()
                            )
                            terminal = bool(result.get("terminal"))
                except Exception:
                    outcome = "unknown"

                if outcome in totals:
                    totals[outcome] += 1
                else:
                    totals["unknown"] += 1

                stat = p.stat()
                items.append(
                    {
                        "packetId": packet_id,
                        "outcome": outcome,
                        "terminal": bool(terminal),
                        "path": str(p),
                        "mtimeUtc": datetime.fromtimestamp(
                            stat.st_mtime, tz=timezone.utc
                        ).isoformat(),
                    }
                )

        return {
            "schemaName": "WorkPacketTraceIndexResult",
            "schemaVersion": "1.0.0",
            "generatedUtc": datetime.now(timezone.utc).isoformat(),
            "traceDir": str(base),
            "totals": totals,
            "items": items,
            "extensions": {},
        }

    @app.get("/work/packet/terminal-outcome/{packet_id}")
    def work_packet_terminal_outcome(
        packet_id: str,
        role: str = "verify",
        runId: Optional[str] = None,
        attemptsUsed: int = 0,
        retryBudget: int = 3,
        alternativePathAttempted: bool = False,
        externalUnblockRequired: bool = False,
        unblockInput: Optional[list[str]] = Query(default=None),
        _: None = Depends(_verify_token),
    ) -> Dict[str, Any]:
        packet = _load_work_packet(str(packet_id))
        packet_state = str(packet.get("state") or "").strip().lower() or "open"

        attempts_used = max(0, int(attemptsUsed))
        retry_budget = max(0, int(retryBudget))
        unblock_inputs = [
            str(x).strip() for x in (unblockInput or []) if str(x).strip()
        ]

        verify_summary = work_packet_verify_summary(
            packet_id=str(packet_id),
            role=role,
            runId=runId,
            failedOnly=False,
            includeLogs=False,
            which="stderr",
            max_bytes=8000,
            _=_,
        )

        verify_overall = str(verify_summary.get("overall") or "unknown").strip().lower()
        qualification = HardBlockQualification(
            retries_exhausted=(attempts_used >= retry_budget),
            alternative_path_attempted=bool(alternativePathAttempted),
            external_unblock_required=bool(externalUnblockRequired),
            unblock_inputs_provided=(len(unblock_inputs) > 0),
        )
        hard_block_qualification = qualification.as_dict()

        classified = classify_outcome(
            verify_overall=verify_overall,
            packet_state=packet_state,
            qualification=qualification,
        )
        outcome = str(classified["outcome"])
        terminal = bool(classified["terminal"])
        recommendation = str(classified["recommendation"])

        return {
            "schemaName": "WorkPacketTerminalOutcomeResult",
            "schemaVersion": "1.0.0",
            "generatedUtc": datetime.now(timezone.utc).isoformat(),
            "packetId": str(packet.get("packetId") or packet_id),
            "role": str(verify_summary.get("role") or role),
            "runId": verify_summary.get("runId"),
            "packetState": packet_state,
            "verifyOverall": verify_overall,
            "outcome": outcome,
            "terminal": bool(terminal),
            "retryBudget": int(retry_budget),
            "attemptsUsed": int(attempts_used),
            "hardBlockQualification": hard_block_qualification,
            "unblockInputs": unblock_inputs,
            "recommendation": recommendation,
            "summary": {
                "overall": verify_overall,
                "totals": verify_summary.get("totals") or {},
            },
            "extensions": {},
        }

    @app.post("/work/packet/chat-terminal")
    def work_packet_chat_terminal(
        payload: WorkPacketChatTerminalPayload, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        packet_id = str(payload.packetId or "").strip()
        if not packet_id:
            raise HTTPException(status_code=400, detail="Missing packetId")

        unblock_inputs = [
            str(x).strip() for x in (payload.unblockInputs or []) if str(x).strip()
        ]
        soft_block_commands = [
            str(x).strip() for x in (payload.softBlockCommands or []) if str(x).strip()
        ]
        step_back_plan = resolve_step_back_command_plan(
            explicit_commands=soft_block_commands,
            playbook_id=payload.autoSoftBlockPlanId,
            playbook_path=payload.autoSoftBlockPlanPath,
            unblock_inputs=unblock_inputs,
            external_unblock_required=bool(payload.externalUnblockRequired),
        )
        resolved_soft_block_commands = [
            str(x).strip()
            for x in (step_back_plan.get("commands") or [])
            if str(x).strip()
        ]
        cancel_token_path = (
            Path(str(payload.cancelTokenPath)).expanduser().resolve()
            if payload.cancelTokenPath
            else None
        )
        step_back_actions: list[Dict[str, Any]] = []

        def _fetch(current_attempts: int) -> Dict[str, Any]:
            if cancel_token_path is not None and cancel_token_path.exists():
                return {
                    "schemaName": "WorkPacketTerminalOutcomeResult",
                    "schemaVersion": "1.0.0",
                    "generatedUtc": datetime.now(timezone.utc).isoformat(),
                    "packetId": packet_id,
                    "role": str(payload.role or "verify"),
                    "runId": payload.runId,
                    "packetState": "cancelled",
                    "verifyOverall": "unknown",
                    "outcome": "cancelled",
                    "terminal": True,
                    "retryBudget": int(payload.retryBudget),
                    "attemptsUsed": int(current_attempts),
                    "hardBlockQualification": {
                        "retriesExhausted": False,
                        "alternativePathAttempted": False,
                        "externalUnblockRequired": False,
                        "unblockInputsProvided": False,
                    },
                    "unblockInputs": [],
                    "recommendation": "stop",
                    "summary": {"overall": "unknown", "totals": {}},
                    "extensions": {
                        "cancelledByTokenPath": str(cancel_token_path),
                    },
                }
            return work_packet_terminal_outcome(
                packet_id=packet_id,
                role=str(payload.role or "verify"),
                runId=payload.runId,
                attemptsUsed=int(current_attempts),
                retryBudget=int(payload.retryBudget),
                alternativePathAttempted=bool(payload.alternativePathAttempted),
                externalUnblockRequired=bool(payload.externalUnblockRequired),
                unblockInput=unblock_inputs,
                _=_,
            )

        def _on_soft_block(
            current_attempts: int, current_payload: Dict[str, Any]
        ) -> None:
            if len(resolved_soft_block_commands) == 0:
                return
            if not _state.config.allow_shell:
                step_back_actions.append(
                    {
                        "generatedUtc": datetime.now(timezone.utc).isoformat(),
                        "attempt": int(current_attempts),
                        "command": None,
                        "exitCode": 403,
                        "stdoutTail": "",
                        "stderrTail": "shell execution disabled",
                        "triggerOutcome": str(
                            current_payload.get("outcome") or "soft_block"
                        ),
                    }
                )
                return
            for cmdline in resolved_soft_block_commands:
                res = _run_shell_command(
                    command=cmdline,
                    timeout_sec=120,
                    limit=int(_state.config.max_output_chars),
                )
                step_back_actions.append(
                    {
                        "generatedUtc": datetime.now(timezone.utc).isoformat(),
                        "attempt": int(current_attempts),
                        "command": cmdline,
                        "exitCode": int(res.exit_code),
                        "stdoutTail": str(res.stdout or "")[-4000:],
                        "stderrTail": str(res.stderr or "")[-4000:],
                        "triggerOutcome": str(
                            current_payload.get("outcome") or "soft_block"
                        ),
                    }
                )

        loop_run = run_until_terminal(
            _fetch,
            attempts_used=max(0, int(payload.attemptsUsed)),
            config=ContinueLoopConfig(
                retry_budget=max(0, int(payload.retryBudget)),
                max_polls=max(1, int(payload.maxPolls)),
                poll_sec=max(0.05, float(payload.pollSec)),
                auto_increment_attempts=True,
            ),
            on_soft_block=_on_soft_block
            if len(resolved_soft_block_commands) > 0
            else None,
        )

        terminal_outcome = loop_run.get("result") or {}
        if not isinstance(terminal_outcome, dict):
            terminal_outcome = {}

        loop_meta = loop_run.get("loop") or {}
        if not isinstance(loop_meta, dict):
            loop_meta = {}

        timeout_reached = bool(loop_meta.get("maxPollsReached")) and not bool(
            terminal_outcome.get("terminal")
        )
        if timeout_reached and bool(payload.cancelOnTimeout):
            terminal_outcome = {
                **terminal_outcome,
                "outcome": "cancelled",
                "terminal": True,
                "recommendation": "stop",
                "extensions": {
                    **(
                        terminal_outcome.get("extensions")
                        if isinstance(terminal_outcome.get("extensions"), dict)
                        else {}
                    ),
                    "timeoutReached": True,
                    "timeoutSource": "work_packet_chat_terminal",
                },
            }

        outcome = str(terminal_outcome.get("outcome") or "in_progress")
        terminal = bool(terminal_outcome.get("terminal"))

        hard_block_report: Optional[Dict[str, Any]] = None
        if outcome == "hard_block":
            hard_block_report = {
                "reason": "retry budget exhausted; external unblock required",
                "requiredUnblockInputs": unblock_inputs,
                "qualification": terminal_outcome.get("hardBlockQualification") or {},
            }

        return {
            "schemaName": "WorkPacketChatTerminalResult",
            "schemaVersion": "1.0.0",
            "generatedUtc": datetime.now(timezone.utc).isoformat(),
            "packetId": packet_id,
            "role": str(payload.role or "verify"),
            "runId": payload.runId,
            "outcome": outcome,
            "terminal": bool(terminal),
            "timeoutReached": bool(timeout_reached),
            "suppressedInterimPolls": max(
                0, int(loop_meta.get("pollsExecuted", 0)) - 1
            ),
            "hardBlockReport": hard_block_report,
            "terminalOutcome": terminal_outcome,
            "loop": loop_meta,
            "stepBackActions": step_back_actions,
            "extensions": {
                "stepBackPlan": {
                    "source": str(step_back_plan.get("source") or "none"),
                    "planId": step_back_plan.get("planId"),
                    "inferred": bool(step_back_plan.get("inferred")),
                    "title": str(step_back_plan.get("title") or ""),
                    "summary": str(step_back_plan.get("summary") or ""),
                    "playbookPath": step_back_plan.get("playbookPath"),
                    "commandCount": len(resolved_soft_block_commands),
                    "availablePlans": step_back_plan.get("availablePlans") or [],
                }
            },
        }

    @app.post("/work/packet/delegate/runtime")
    def work_packet_delegate_runtime(
        payload: WorkPacketDelegateRuntimePayload, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        if _state.config.read_only:
            raise HTTPException(status_code=403, detail="Read-only mode enabled")
        if not _state.config.allow_shell:
            raise HTTPException(status_code=403, detail="Shell execution disabled")

        packet_id = str(payload.packetId or "").strip()
        if not packet_id:
            raise HTTPException(status_code=400, detail="Missing packetId")

        from plugins.local_agent_host.runtime_units import RuntimeUnitSpec

        cwd = payload.spec.cwd
        if cwd:
            _ensure_allowed_path(Path(cwd), _state.config.allowed_roots)

        spec = RuntimeUnitSpec(
            unit_id=str(payload.spec.unitId),
            command=str(payload.spec.command),
            args=[str(a) for a in (payload.spec.args or [])],
            cwd=str(cwd) if cwd else None,
            env={str(k): str(v) for k, v in (payload.spec.env or {}).items()},
            kill_tree=bool(payload.spec.killTree),
            job_object=bool(payload.spec.jobObject),
            capture_logs=bool(payload.captureLogs),
        )

        packet = _load_work_packet(packet_id)
        now = datetime.now(timezone.utc).isoformat()

        if payload.dryRun:
            unit_id = spec.unit_id
        else:
            _state.units.run(spec, timeout_sec=payload.timeoutSec)
            unit_id = spec.unit_id
            
            # Emit work packet started event
            if _event_emitter:
                try:
                    _event_emitter.emit(
                        event_type="WORK_PACKET_STARTED",
                        work_packet_id=packet_id,
                        source="local_agent_host",
                        metadata={
                            "unit_id": unit_id,
                            "command": spec.command,
                            "timeout_sec": payload.timeoutSec,
                        }
                    )
                except Exception:
                    pass  # Non-blocking event emission

        delegations = packet.get("delegations")
        if not isinstance(delegations, list):
            delegations = []
        ext = payload.delegationExtensions or {}
        if not isinstance(ext, dict):
            ext = {}
        delegations.append(
            {
                "kind": "runtime_unit",
                "ref": str(unit_id),
                "createdUtc": now,
                "extensions": {str(k): v for k, v in ext.items()},
            }
        )
        packet["delegations"] = delegations

        if payload.note:
            notes = packet.get("notes")
            if not isinstance(notes, list):
                notes = []
            notes.append(
                {
                    "utc": now,
                    "author": None,
                    "text": str(payload.note),
                }
            )
            packet["notes"] = notes

        packet["updatedUtc"] = now
        _persist_work_packet(packet)
        return packet

    @app.post("/work/packet/delegate/runtime-auto")
    def work_packet_delegate_runtime_auto(
        payload: WorkPacketDelegateRuntimeAutoPayload, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        if _state.config.read_only:
            raise HTTPException(status_code=403, detail="Read-only mode enabled")
        if not _state.config.allow_shell:
            raise HTTPException(status_code=403, detail="Shell execution disabled")

        packet_id = str(payload.packetId or "").strip()
        if not packet_id:
            raise HTTPException(status_code=400, detail="Missing packetId")

        safe_pid = _safe_work_packet_id(packet_id)
        safe_role = _safe_role_id(payload.role)
        run_id = uuid.uuid4().hex[:8]
        unit_id = f"work.{safe_role}.{safe_pid}.{run_id}"

        spec_payload = RuntimeUnitSpecPayload(
            unitId=unit_id,
            command=str(payload.command),
            args=[str(a) for a in (payload.args or [])],
            cwd=str(payload.cwd) if payload.cwd else None,
            env={str(k): str(v) for k, v in (payload.env or {}).items()},
            killTree=bool(payload.killTree),
            jobObject=bool(payload.jobObject),
        )

        req = WorkPacketDelegateRuntimePayload(
            packetId=packet_id,
            spec=spec_payload,
            timeoutSec=payload.timeoutSec,
            captureLogs=bool(payload.captureLogs),
            dryRun=bool(payload.dryRun),
            delegationExtensions=payload.delegationExtensions,
            note=payload.note,
        )
        return work_packet_delegate_runtime(req, _)

    @app.post("/work/packet/verify")
    def work_packet_verify(
        payload: WorkPacketVerifyPayload, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        if _state.config.read_only:
            raise HTTPException(status_code=403, detail="Read-only mode enabled")
        if not _state.config.allow_shell:
            raise HTTPException(status_code=403, detail="Shell execution disabled")

        packet_id = str(payload.packetId or "").strip()
        if not packet_id:
            raise HTTPException(status_code=400, detail="Missing packetId")

        packet = _load_work_packet(packet_id)
        commands = payload.commands
        if commands is None:
            commands = packet.get("verifyCommands")
        if not isinstance(commands, list) or not commands:
            raise HTTPException(status_code=400, detail="No verify commands")

        # Create a runtime unit per command so verification can be polled via
        # /runtime/unit/status and logs endpoints.
        from plugins.local_agent_host.runtime_units import RuntimeUnitSpec

        now = datetime.now(timezone.utc).isoformat()
        safe_pid = _safe_work_packet_id(packet_id)
        run_id = uuid.uuid4().hex[:8]

        delegations = packet.get("delegations")
        if not isinstance(delegations, list):
            delegations = []

        for idx, raw in enumerate(commands):
            cmdline = str(raw or "").strip()
            if not cmdline:
                continue
            unit_id = f"work.verify.{safe_pid}.{run_id}.{idx + 1}"

            if os.name == "nt":
                command = "cmd"
                args = ["/c", cmdline]
            else:
                command = "bash"
                args = ["-lc", cmdline]

            spec = RuntimeUnitSpec(
                unit_id=unit_id,
                command=command,
                args=args,
                cwd=None,
                env={},
                kill_tree=True,
                job_object=True,
                capture_logs=True,
            )
            _state.units.run(spec, timeout_sec=payload.timeoutSec)
            delegations.append(
                {
                    "kind": "runtime_unit",
                    "ref": unit_id,
                    "createdUtc": now,
                    "extensions": {
                        "role": "verify",
                        "command": cmdline,
                        "runId": run_id,
                    },
                }
            )

        packet["delegations"] = delegations
        notes = packet.get("notes")
        if not isinstance(notes, list):
            notes = []
        notes.append(
            {
                "utc": now,
                "author": None,
                "text": f"Delegated verify runId={run_id} commands={len(commands)}",
            }
        )
        packet["notes"] = notes
        packet["updatedUtc"] = now
        _persist_work_packet(packet)
        return packet

    @app.post("/work/packet/delegate/verify")
    def work_packet_delegate_verify(
        payload: WorkPacketDelegateVerifyPayload, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        # Convenience wrapper: delegate the packet's own verifyCommands.
        req = WorkPacketVerifyPayload(
            packetId=payload.packetId,
            commands=None,
            timeoutSec=payload.timeoutSec,
        )
        packet = work_packet_verify(req, _)

        if payload.note:
            now = datetime.now(timezone.utc).isoformat()
            notes = packet.get("notes")
            if not isinstance(notes, list):
                notes = []
            notes.append(
                {
                    "utc": now,
                    "author": None,
                    "text": str(payload.note),
                }
            )
            packet["notes"] = notes
            packet["updatedUtc"] = now
            _persist_work_packet(packet)

        return packet

    @app.post("/work/packet/state")
    def work_packet_set_state(
        payload: WorkPacketSetStatePayload, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        if _state.config.read_only:
            raise HTTPException(status_code=403, detail="Read-only mode enabled")

        packet_id = str(payload.packetId or "").strip()
        if not packet_id:
            raise HTTPException(status_code=400, detail="Missing packetId")

        state = str(payload.state or "").strip().lower()
        if state not in {"open", "in_progress", "blocked", "done", "cancelled"}:
            raise HTTPException(status_code=400, detail="Invalid state")

        packet = _load_work_packet(packet_id)
        now = datetime.now(timezone.utc).isoformat()
        packet["state"] = state
        packet["updatedUtc"] = now

        note_text = str(payload.note or "").strip() if payload.note else ""
        if note_text:
            notes = packet.get("notes")
            if not isinstance(notes, list):
                notes = []
            notes.append(
                {
                    "utc": now,
                    "author": (str(payload.author).strip() if payload.author else None),
                    "text": note_text,
                }
            )
            packet["notes"] = notes

        _persist_work_packet(packet)
        return packet

    @app.post("/work/packet/advance")
    def work_packet_advance(
        payload: WorkPacketAdvancePayload, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        if _state.config.read_only:
            raise HTTPException(status_code=403, detail="Read-only mode enabled")

        packet_id = str(payload.packetId or "").strip()
        if not packet_id:
            raise HTTPException(status_code=400, detail="Missing packetId")

        phase = str(payload.phase or "").strip().lower()
        allowed = {
            "plan",
            "research",
            "review",
            "decide",
            "document",
            "delegate",
            "do",
            "verify",
            "repeat",
        }
        if phase not in allowed:
            raise HTTPException(status_code=400, detail="Invalid phase")

        new_state = None
        if payload.state is not None:
            new_state = str(payload.state or "").strip().lower()
            if new_state not in {"open", "in_progress", "blocked", "done", "cancelled"}:
                raise HTTPException(status_code=400, detail="Invalid state")

        packet = _load_work_packet(packet_id)
        now = datetime.now(timezone.utc).isoformat()
        if new_state:
            old_state = packet.get("state")
            packet["state"] = new_state
            
            # Emit state change event
            if _event_emitter and old_state != new_state:
                try:
                    event_type_map = {
                        "in_progress": "WORK_PACKET_EXECUTING",
                        "done": "WORK_PACKET_COMPLETED",
                        "blocked": "WORK_PACKET_ESCALATED",
                        "cancelled": "WORK_PACKET_FAILED",
                    }
                    event_type = event_type_map.get(new_state, "WORK_PACKET_EXECUTING")
                    _event_emitter.emit(
                        event_type=event_type,
                        work_packet_id=packet_id,
                        source="local_agent_host",
                        metadata={
                            "old_state": old_state,
                            "new_state": new_state,
                            "phase": phase,
                        }
                    )
                except Exception:
                    pass  # Non-blocking event emission

        note_text = str(payload.text or "").strip() if payload.text else ""
        text = f"[phase:{phase}]" if not note_text else f"[phase:{phase}] {note_text}"
        notes = packet.get("notes")
        if not isinstance(notes, list):
            notes = []
        notes.append(
            {
                "utc": now,
                "author": (str(payload.author).strip() if payload.author else None),
                "text": text,
            }
        )
        packet["notes"] = notes
        packet["updatedUtc"] = now
        _persist_work_packet(packet)
        return packet

    @app.post("/inference/models/list")
    def inference_models_list(
        payload: InferenceModelsListPayload, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        from plugins.local_agent_host.inference_registry import (
            default_model_roots,
            scan_models,
        )

        roots = payload.roots or default_model_roots()
        safe_roots: list[str] = []
        for r in roots:
            try:
                resolved = _ensure_allowed_path(Path(r), _state.config.allowed_roots)
                safe_roots.append(str(resolved))
            except HTTPException:
                continue
        models, truncated = scan_models(
            roots=safe_roots,
            extensions=payload.extensions,
            max_depth=int(payload.maxDepth),
            max_entries=int(payload.maxEntries),
        )
        return {
            "schemaName": "InferenceModelsListResult",
            "schemaVersion": "1.0.0",
            "generatedUtc": datetime.now(timezone.utc).isoformat(),
            "roots": safe_roots,
            "truncated": bool(truncated),
            "models": [
                {
                    "id": m.model_id,
                    "path": m.path,
                    "format": m.fmt,
                    "sizeBytes": m.size_bytes,
                    "mtimeUtc": m.mtime_utc,
                    "tags": m.tags,
                }
                for m in models
            ],
            "extensions": {},
        }

    @app.post("/inference/models/recommend")
    def inference_models_recommend(
        payload: InferenceModelsRecommendPayload, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        from plugins.local_agent_host.inference_registry import (
            default_model_roots,
            scan_models,
        )

        purpose = (payload.purpose or "both").strip().lower()
        if purpose not in {"chat", "embeddings", "both"}:
            raise HTTPException(status_code=400, detail="Invalid purpose")
        prefer = (payload.prefer or "small").strip().lower()
        if prefer not in {"small", "quality"}:
            raise HTTPException(status_code=400, detail="Invalid prefer")

        roots = payload.roots or default_model_roots()
        safe_roots: list[str] = []
        for r in roots:
            try:
                resolved = _ensure_allowed_path(Path(r), _state.config.allowed_roots)
                safe_roots.append(str(resolved))
            except HTTPException:
                continue

        entries, truncated = scan_models(
            roots=safe_roots,
            extensions=payload.extensions,
            max_depth=int(payload.maxDepth),
            max_entries=int(payload.maxEntries),
        )

        backend_type = _pick_backend_type_for_load()
        warnings: list[str] = []
        if backend_type == "stub":
            warnings.append(
                "No native llama backend detected; recommendations will default to stub unless configured"
            )

        recs: list[Dict[str, Any]] = []

        def _mk_load(
            e: Any, *, purpose_tag: str, port: int, set_active: bool
        ) -> Dict[str, Any]:
            mid = getattr(e, "model_id", None) or _model_id_from_path(
                getattr(e, "path", "")
            )
            return {
                "schemaName": "InferenceModelLoad",
                "schemaVersion": "1.0.0",
                "issuedUtc": datetime.now(timezone.utc).isoformat(),
                "backendType": backend_type,
                "backendId": str(mid),
                "modelId": str(mid),
                "modelPath": str(getattr(e, "path", "")),
                "port": int(port),
                "openaiHeaders": {},
                "extraArgs": [],
                "setActive": bool(set_active),
                "waitReadySec": 3,
                "dryRun": True,
            }

        # Embeddings recommendation
        if purpose in {"embeddings", "both"}:
            e = _select_candidate(
                entries,
                purpose="embeddings",
                prefer=prefer,
                max_size_gb=payload.maxSizeGb,
            )
            if e is None:
                warnings.append("No embedding-tagged models found")
            else:
                mid = str(getattr(e, "model_id", ""))
                recs.append(
                    {
                        "purpose": "embeddings",
                        "modelId": mid,
                        "path": str(getattr(e, "path", "")),
                        "backendType": backend_type,
                        "reason": "Embedding-tagged model in configured roots",
                        "loadPayload": _mk_load(
                            e, purpose_tag="embeddings", port=8090, set_active=False
                        ),
                    }
                )

        # Chat recommendation
        if purpose in {"chat", "both"}:
            e = _select_candidate(
                entries,
                purpose="chat",
                prefer=prefer,
                max_size_gb=payload.maxSizeGb,
            )
            if e is None:
                warnings.append("No chat models found")
            else:
                mid = str(getattr(e, "model_id", ""))
                reason = "Selected from local models"
                tags = set(getattr(e, "tags", []) or [])
                if "coder" in tags:
                    reason = "Coder-tagged model selected"
                elif "instruct" in tags:
                    reason = "Instruct-tagged model selected"
                recs.append(
                    {
                        "purpose": "chat",
                        "modelId": mid,
                        "path": str(getattr(e, "path", "")),
                        "backendType": backend_type,
                        "reason": reason,
                        "loadPayload": _mk_load(
                            e, purpose_tag="chat", port=8089, set_active=True
                        ),
                    }
                )

        return {
            "schemaName": "InferenceModelsRecommendResult",
            "schemaVersion": "1.0.0",
            "generatedUtc": datetime.now(timezone.utc).isoformat(),
            "roots": safe_roots,
            "truncated": bool(truncated),
            "warnings": warnings,
            "recommendations": recs,
            "extensions": {},
        }

    @app.post("/inference/models/bootstrap")
    def inference_models_bootstrap(
        payload: InferenceModelsBootstrapPayload, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        # 1) Recommend
        recommend_payload = InferenceModelsRecommendPayload(
            purpose=payload.purpose,
            prefer=payload.prefer,
            maxSizeGb=payload.maxSizeGb,
            roots=payload.roots,
            extensions=payload.extensions,
            maxDepth=int(payload.maxDepth),
            maxEntries=int(payload.maxEntries),
        )
        recommend_result = inference_models_recommend(recommend_payload)

        # 2) Plan
        plan = _bootstrap_plan_from_recommend_result(
            recommend_result,
            apply=bool(payload.apply),
            purpose=str(payload.purpose),
            wait_ready_sec=int(payload.waitReadySec),
            set_active_chat=bool(payload.setActiveChat),
            set_active_embeddings=bool(payload.setActiveEmbeddings),
            auto_port=bool(payload.autoPort),
            chat_port=payload.chatPort,
            embeddings_port=payload.embeddingsPort,
            backend_type_override=payload.backendTypeOverride,
        )

        if not payload.apply:
            return {
                "schemaName": "InferenceModelsBootstrapResult",
                "schemaVersion": "1.0.0",
                "generatedUtc": datetime.now(timezone.utc).isoformat(),
                "recommendResult": recommend_result,
                "plan": plan,
                "loads": [],
                "extensions": {},
            }

        # 3) Apply
        started_backend_ids: list[str] = []
        loads: list[Dict[str, Any]] = []
        try:
            for item in plan:
                # Ensure non-dry-run
                item = dict(item)
                item["dryRun"] = False
                item["waitReadySec"] = int(payload.waitReadySec)

                # Contract payloads include schema metadata; strip for the
                # server-side load request model.
                load_req = dict(item)
                load_req.pop("schemaName", None)
                load_req.pop("schemaVersion", None)
                load_req.pop("issuedUtc", None)

                load_payload = InferenceModelLoadPayload(**load_req)
                res = inference_models_load(load_payload, auth=None)
                loads.append(res)
                bid = str(item.get("backendId") or item.get("modelId") or "").strip()
                if bid:
                    started_backend_ids.append(bid)
        except HTTPException:
            if payload.rollbackOnFailure:
                for bid in reversed(started_backend_ids):
                    try:
                        inference_backend_stop(
                            InferenceBackendStopPayload(
                                backendId=bid,
                                clearActiveIfMatches=True,
                            )
                        )
                    except Exception:
                        pass
                    try:
                        inference_backend_remove(
                            InferenceBackendRemovePayload(
                                backendId=bid,
                                clearActiveIfMatches=True,
                            )
                        )
                    except Exception:
                        pass
            raise

        return {
            "schemaName": "InferenceModelsBootstrapResult",
            "schemaVersion": "1.0.0",
            "generatedUtc": datetime.now(timezone.utc).isoformat(),
            "recommendResult": recommend_result,
            "plan": plan,
            "loads": loads,
            "extensions": {},
        }

    @app.get("/inference/active")
    def inference_active(_: None = Depends(_verify_token)) -> Dict[str, Any]:
        return {
            "active_openai_base_url": _state.inference_active_openai_base_url,
            "default_openai_base_url": _state.config.lmstudio_openai_base_url,
        }

    @app.get("/inference/capabilities")
    def inference_capabilities(_: None = Depends(_verify_token)) -> Dict[str, Any]:
        import importlib.util

        try:
            llama_cpp_python = importlib.util.find_spec("llama_cpp.server") is not None
        except ModuleNotFoundError:
            llama_cpp_python = False

        server_bin = _env_first_stripped(
            "AAS_INFERENCE_LLAMA_CPP_SERVER_BIN", "AAS_LLAMA_CPP_SERVER_BIN"
        )
        llama_cpp_server = False
        server_path = None
        server_allowed = False
        if server_bin:
            try:
                resolved = Path(server_bin).expanduser().resolve()
                server_path = str(resolved)
                # Mirror the real enforcement in /inference/models/load.
                try:
                    _ensure_allowed_path(resolved, _state.config.allowed_roots)
                    server_allowed = True
                except HTTPException:
                    server_allowed = False
                llama_cpp_server = bool(server_allowed and resolved.exists())
            except Exception:
                llama_cpp_server = False

        return {
            "schemaName": "InferenceCapabilities",
            "schemaVersion": "1.0.0",
            "generatedUtc": datetime.now(timezone.utc).isoformat(),
            "capabilities": {
                "stub": True,
                "llamaCppPythonServer": bool(llama_cpp_python),
                "llamaCppServer": bool(llama_cpp_server),
            },
            "details": {
                "llamaCppServerBin": server_path,
                "llamaCppServerAllowed": bool(server_allowed),
            },
        }

    @app.post("/inference/active/clear")
    def inference_active_clear(
        payload: InferenceActiveClearPayload, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        if payload.clear:
            with _state.inference_lock:
                _state.inference_active_backend_id = None
                _state.inference_active_openai_base_url = None
                _state.inference_active_openai_headers = None
                _state.persist_inference_state()
        return {
            "ok": True,
            "active_openai_base_url": _state.inference_active_openai_base_url,
        }

    @app.post("/inference/backend/run")
    def inference_backend_run(
        payload: InferenceBackendRunPayload, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        if not _state.config.allow_shell:
            raise HTTPException(status_code=403, detail="Shell execution disabled")

        backend_id = str(payload.backendId).strip()
        if not backend_id:
            raise HTTPException(status_code=400, detail="Missing backendId")
        openai_base_url = str(payload.openaiBaseUrl).strip()
        if not openai_base_url:
            raise HTTPException(status_code=400, detail="Missing openaiBaseUrl")

        from plugins.local_agent_host.runtime_units import RuntimeUnitSpec

        cwd = payload.unitSpec.cwd
        if cwd:
            _ensure_allowed_path(Path(cwd), _state.config.allowed_roots)

        spec = RuntimeUnitSpec(
            unit_id=str(payload.unitSpec.unitId),
            command=str(payload.unitSpec.command),
            args=[str(a) for a in (payload.unitSpec.args or [])],
            cwd=str(cwd) if cwd else None,
            env={str(k): str(v) for k, v in (payload.unitSpec.env or {}).items()},
            kill_tree=bool(payload.unitSpec.killTree),
            job_object=bool(payload.unitSpec.jobObject),
            capture_logs=bool(payload.captureLogs),
        )

        if payload.dryRun:
            return _inference_backend_status_payload(
                backend_id=backend_id,
                openai_base_url=openai_base_url,
                unit_id=spec.unit_id,
                unit_status=None,
                active=bool(payload.setActive),
            )

        handle = _state.units.run(spec, timeout_sec=payload.timeoutSec)
        unit_status = _runtime_unit_status_payload(handle)

        headers = {str(k): str(v) for k, v in (payload.openaiHeaders or {}).items()}

        with _state.inference_lock:
            _state.inference_backends[backend_id] = {
                "backendId": backend_id,
                "unitId": spec.unit_id,
                "openaiBaseUrl": openai_base_url,
                "openaiHeaders": headers,
            }
            if payload.setActive:
                _state.inference_active_backend_id = backend_id
                _state.inference_active_openai_base_url = openai_base_url
                _state.inference_active_openai_headers = headers
            _state.persist_inference_state()

        return _inference_backend_status_payload(
            backend_id=backend_id,
            openai_base_url=openai_base_url,
            unit_id=spec.unit_id,
            unit_status=unit_status,
            active=bool(payload.setActive),
        )

    @app.post("/inference/backend/activate")
    def inference_backend_activate(
        payload: InferenceBackendActivatePayload, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        backend_id = str(payload.backendId).strip()
        if not backend_id:
            raise HTTPException(status_code=400, detail="Missing backendId")
        with _state.inference_lock:
            record = _state.inference_backends.get(backend_id)
        if not record:
            raise HTTPException(status_code=404, detail="Backend not found")
        openai_base_url = str(record.get("openaiBaseUrl") or "").strip()
        headers = record.get("openaiHeaders") or {}
        if not openai_base_url:
            raise HTTPException(status_code=400, detail="Backend missing openaiBaseUrl")
        with _state.inference_lock:
            _state.inference_active_backend_id = backend_id
            _state.inference_active_openai_base_url = openai_base_url
            _state.inference_active_openai_headers = {
                str(k): str(v) for k, v in headers.items()
            }
            _state.persist_inference_state()
        return {
            "ok": True,
            "backendId": backend_id,
            "openaiBaseUrl": openai_base_url,
        }

    @app.get("/inference/backend/status/{backend_id}")
    def inference_backend_status(
        backend_id: str, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        backend_id = str(backend_id).strip()
        record = _state.inference_backends.get(backend_id)
        if not record:
            raise HTTPException(status_code=404, detail="Backend not found")
        unit_id = str(record.get("unitId") or "").strip() or None
        openai_base_url = str(record.get("openaiBaseUrl") or "").strip()
        unit_status = None
        if unit_id:
            h = _state.units.status(unit_id)
            unit_status = _runtime_unit_status_payload(h)
        active = _state.inference_active_openai_base_url == openai_base_url
        return _inference_backend_status_payload(
            backend_id=backend_id,
            openai_base_url=openai_base_url,
            unit_id=unit_id,
            unit_status=unit_status,
            active=active,
        )

    @app.get("/inference/backend/logs/{backend_id}")
    def inference_backend_logs(
        backend_id: str,
        which: str = "both",
        max_bytes: int = 8000,
        _: None = Depends(_verify_token),
    ) -> Dict[str, Any]:
        backend_id = str(backend_id).strip()
        record = _state.inference_backends.get(backend_id)
        if not record:
            raise HTTPException(status_code=404, detail="Backend not found")
        unit_id = str(record.get("unitId") or "").strip()
        if not unit_id:
            raise HTTPException(status_code=404, detail="Backend has no unit")
        logs = runtime_unit_logs(unit_id, which=which, max_bytes=max_bytes)
        logs["backendId"] = backend_id
        logs["openaiBaseUrl"] = str(record.get("openaiBaseUrl") or "")
        return logs

    @app.get("/inference/backend/list")
    def inference_backend_list(_: None = Depends(_verify_token)) -> Dict[str, Any]:
        items: list[Dict[str, Any]] = []
        for backend_id, record in sorted(_state.inference_backends.items()):
            openai_base_url = str(record.get("openaiBaseUrl") or "").strip()
            unit_id = str(record.get("unitId") or "").strip() or None
            unit_status = None
            if unit_id:
                unit_status = _runtime_unit_status_payload(_state.units.status(unit_id))
            active = _state.inference_active_openai_base_url == openai_base_url
            items.append(
                _inference_backend_status_payload(
                    backend_id=backend_id,
                    openai_base_url=openai_base_url,
                    unit_id=unit_id,
                    unit_status=unit_status,
                    active=active,
                )
            )
        return {
            "schemaName": "InferenceBackendStatusList",
            "schemaVersion": "1.0.0",
            "generatedUtc": datetime.now(timezone.utc).isoformat(),
            "items": items,
        }

    @app.post("/inference/backend/stop")
    def inference_backend_stop(
        payload: InferenceBackendStopPayload, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        backend_id = str(payload.backendId).strip()
        if not backend_id:
            raise HTTPException(status_code=400, detail="Missing backendId")
        with _state.inference_lock:
            record = _state.inference_backends.get(backend_id)
        if not record:
            raise HTTPException(status_code=404, detail="Backend not found")
        unit_id = str(record.get("unitId") or "").strip() or None
        openai_base_url = str(record.get("openaiBaseUrl") or "").strip()

        if unit_id:
            _state.units.stop(unit_id)

        if payload.clearActiveIfMatches:
            with _state.inference_lock:
                if (
                    _state.inference_active_backend_id == backend_id
                    or _state.inference_active_openai_base_url == openai_base_url
                ):
                    _state.inference_active_backend_id = None
                    _state.inference_active_openai_base_url = None
                    _state.inference_active_openai_headers = None
                    _state.persist_inference_state()

        unit_status = None
        if unit_id:
            unit_status = _runtime_unit_status_payload(_state.units.status(unit_id))
        active = _state.inference_active_openai_base_url == openai_base_url
        return _inference_backend_status_payload(
            backend_id=backend_id,
            openai_base_url=openai_base_url,
            unit_id=unit_id,
            unit_status=unit_status,
            active=active,
        )

    @app.post("/inference/backend/remove")
    def inference_backend_remove(
        payload: InferenceBackendRemovePayload, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        backend_id = str(payload.backendId).strip()
        if not backend_id:
            raise HTTPException(status_code=400, detail="Missing backendId")
        with _state.inference_lock:
            record = _state.inference_backends.get(backend_id)
        if not record:
            raise HTTPException(status_code=404, detail="Backend not found")
        openai_base_url = str(record.get("openaiBaseUrl") or "").strip()
        with _state.inference_lock:
            if payload.clearActiveIfMatches and (
                _state.inference_active_backend_id == backend_id
                or _state.inference_active_openai_base_url == openai_base_url
            ):
                _state.inference_active_backend_id = None
                _state.inference_active_openai_base_url = None
                _state.inference_active_openai_headers = None
            if backend_id in _state.inference_backends:
                del _state.inference_backends[backend_id]
            _state.persist_inference_state()
        return {"ok": True, "backendId": backend_id}

    @app.post("/inference/backend/run-stub")
    def inference_backend_run_stub(
        payload: InferenceStubRunPayload, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        if not _state.config.allow_shell:
            raise HTTPException(status_code=403, detail="Shell execution disabled")

        backend_id = str(payload.backendId).strip() or "stub"
        model_id = str(payload.modelId).strip() or "aas-stub"
        port = int(payload.port) if payload.port else _free_port()
        openai_base_url = f"http://127.0.0.1:{port}/v1"
        unit_id = f"inference.stub.{backend_id}"

        if payload.dryRun:
            return _inference_backend_status_payload(
                backend_id=backend_id,
                openai_base_url=openai_base_url,
                unit_id=unit_id,
                unit_status=None,
                active=bool(payload.setActive),
            )

        # Prefer running with the same Python executable as the host.
        # Ensure repo root is on PYTHONPATH for `-m plugins.*` in dev runs.
        py_exe = sys.executable
        cwd = str(Path.cwd().resolve())
        _ensure_allowed_path(Path(cwd), _state.config.allowed_roots)
        env = {"PYTHONPATH": cwd}

        from plugins.local_agent_host.runtime_units import RuntimeUnitSpec

        spec = RuntimeUnitSpec(
            unit_id=unit_id,
            command=py_exe,
            args=[
                "-m",
                "plugins.local_agent_host.inference_stub_server",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
                "--model-id",
                model_id,
            ],
            cwd=cwd,
            env=env,
            kill_tree=True,
            # For long-running inference backends, prefer not binding lifecycle
            # to the host process (JobObject kill-on-close).
            job_object=False,
            capture_logs=False,
        )

        handle = _state.units.run(spec, timeout_sec=None)
        unit_status = _runtime_unit_status_payload(handle)

        with _state.inference_lock:
            _state.inference_backends[backend_id] = {
                "backendId": backend_id,
                "unitId": unit_id,
                "openaiBaseUrl": openai_base_url,
                "openaiHeaders": {},
            }
            if payload.setActive:
                _state.inference_active_backend_id = backend_id
                _state.inference_active_openai_base_url = openai_base_url
                _state.inference_active_openai_headers = {}
            _state.persist_inference_state()

        return _inference_backend_status_payload(
            backend_id=backend_id,
            openai_base_url=openai_base_url,
            unit_id=unit_id,
            unit_status=unit_status,
            active=bool(payload.setActive),
        )

    @app.post("/inference/models/load")
    def inference_models_load(
        payload: InferenceModelLoadPayload, auth: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        if not _state.config.allow_shell:
            raise HTTPException(status_code=403, detail="Shell execution disabled")

        backend_type = str(payload.backendType or "").strip()
        if backend_type not in {"stub", "llama_cpp_server", "llama_cpp_python_server"}:
            raise HTTPException(status_code=400, detail="Unsupported backendType")

        port = int(payload.port) if payload.port else _free_port()
        if port < 1 or port > 65535:
            raise HTTPException(status_code=400, detail="Invalid port")

        backend_id = str(payload.backendId).strip() if payload.backendId else ""
        if not backend_id:
            # Prefer modelId, then modelPath stem, else generic.
            if payload.modelId:
                backend_id = str(payload.modelId).strip()
            elif payload.modelPath:
                backend_id = Path(str(payload.modelPath)).stem
            else:
                backend_id = f"backend-{port}"

        openai_base_url = f"http://127.0.0.1:{port}/v1"
        headers = {str(k): str(v) for k, v in (payload.openaiHeaders or {}).items()}
        safe_backend_id = re.sub(r"[^A-Za-z0-9._-]+", "-", backend_id).strip("-._")
        unit_id = f"inference.{backend_type}.{safe_backend_id}"

        # Resolve model path if needed.
        model_path: Optional[Path] = None
        if payload.modelPath:
            model_path = Path(str(payload.modelPath)).expanduser().resolve()
        elif payload.modelId:
            # Best-effort lookup by scanning configured roots.
            from plugins.local_agent_host.inference_registry import (
                default_model_roots,
                scan_models,
            )

            roots = payload.modelRoots or default_model_roots()
            safe_roots: list[str] = []
            for r in roots:
                try:
                    safe_roots.append(
                        str(_ensure_allowed_path(Path(r), _state.config.allowed_roots))
                    )
                except HTTPException:
                    continue
            models, _truncated = scan_models(
                roots=safe_roots,
                extensions=[".gguf", ".safetensors"],
                max_depth=6,
                max_entries=500,
            )
            mid = str(payload.modelId).strip()
            for m in models:
                if m.model_id == mid:
                    model_path = Path(m.path).expanduser().resolve()
                    break

        if backend_type == "stub":
            # Stub does not require model path.
            if payload.dryRun:
                return _inference_backend_status_payload(
                    backend_id=backend_id,
                    openai_base_url=openai_base_url,
                    unit_id=unit_id,
                    unit_status=None,
                    active=bool(payload.setActive),
                )

            # Launch the stub server as a unit.
            py_exe = sys.executable
            cwd = str(Path.cwd().resolve())
            _ensure_allowed_path(Path(cwd), _state.config.allowed_roots)
            env = {"PYTHONPATH": cwd}

            from plugins.local_agent_host.runtime_units import RuntimeUnitSpec

            spec = RuntimeUnitSpec(
                unit_id=unit_id,
                command=py_exe,
                args=[
                    "-m",
                    "plugins.local_agent_host.inference_stub_server",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(port),
                    "--model-id",
                    str(payload.modelId or "aas-stub"),
                ],
                cwd=cwd,
                env=env,
                kill_tree=True,
                job_object=False,
                capture_logs=False,
            )
            handle = _state.units.run(spec, timeout_sec=None)
            unit_status = _runtime_unit_status_payload(handle)

            ok = _wait_http_ready(
                f"http://127.0.0.1:{port}/health",
                timeout_sec=int(payload.waitReadySec or 0),
            )
            if not ok:
                _state.units.stop(unit_id)
                with _state.inference_lock:
                    if backend_id in _state.inference_backends:
                        del _state.inference_backends[backend_id]
                    if _state.inference_active_backend_id == backend_id:
                        _state.inference_active_backend_id = None
                        _state.inference_active_openai_base_url = None
                        _state.inference_active_openai_headers = None
                    _state.persist_inference_state()
                raise HTTPException(
                    status_code=502,
                    detail="Backend did not become ready (stub)",
                )

            with _state.inference_lock:
                _state.inference_backends[backend_id] = {
                    "backendId": backend_id,
                    "unitId": unit_id,
                    "openaiBaseUrl": openai_base_url,
                    "openaiHeaders": headers,
                }
                if payload.setActive:
                    _state.inference_active_backend_id = backend_id
                    _state.inference_active_openai_base_url = openai_base_url
                    _state.inference_active_openai_headers = headers
                _state.persist_inference_state()

            return _inference_backend_status_payload(
                backend_id=backend_id,
                openai_base_url=openai_base_url,
                unit_id=unit_id,
                unit_status=unit_status,
                active=bool(payload.setActive),
            )

        if backend_type == "llama_cpp_python_server":
            if model_path is None:
                raise HTTPException(status_code=400, detail="Missing modelPath/modelId")
            _ensure_allowed_path(model_path, _state.config.allowed_roots)
            if not model_path.exists() or not model_path.is_file():
                raise HTTPException(status_code=404, detail="Model file not found")

            extra = [str(x) for x in (payload.extraArgs or [])]
            from plugins.local_agent_host.runtime_units import RuntimeUnitSpec

            spec = RuntimeUnitSpec(
                unit_id=unit_id,
                command=sys.executable,
                args=[
                    "-m",
                    "llama_cpp.server",
                    "--model",
                    str(model_path),
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(port),
                    *extra,
                ],
                cwd=None,
                env={},
                kill_tree=True,
                job_object=False,
                capture_logs=True,
            )

            if payload.dryRun:
                return _inference_backend_status_payload(
                    backend_id=backend_id,
                    openai_base_url=openai_base_url,
                    unit_id=unit_id,
                    unit_status=None,
                    active=bool(payload.setActive),
                )

            # Preflight check: ensure llama-cpp-python server module exists.
            try:
                import importlib.util

                if importlib.util.find_spec("llama_cpp.server") is None:
                    raise HTTPException(
                        status_code=400,
                        detail="llama_cpp.server not available (install llama-cpp-python[server])",
                    )
            except HTTPException:
                raise
            except Exception:
                raise HTTPException(
                    status_code=400,
                    detail="llama_cpp.server not available (install llama-cpp-python[server])",
                )

            handle = _state.units.run(spec, timeout_sec=None)
            unit_status = _runtime_unit_status_payload(handle)
            ok = _wait_http_ready(
                f"http://127.0.0.1:{port}/v1/models",
                timeout_sec=int(payload.waitReadySec or 0),
            )
            if not ok:
                _state.units.stop(unit_id)
                stderr_tail = _read_stderr_tail(unit_status.get("logDir"))
                with _state.inference_lock:
                    if backend_id in _state.inference_backends:
                        del _state.inference_backends[backend_id]
                    if _state.inference_active_backend_id == backend_id:
                        _state.inference_active_backend_id = None
                        _state.inference_active_openai_base_url = None
                        _state.inference_active_openai_headers = None
                    _state.persist_inference_state()
                raise HTTPException(
                    status_code=502,
                    detail=(
                        "Backend did not become ready (llama_cpp_python_server)"
                        + ("\n" + stderr_tail if stderr_tail else "")
                    ),
                )

            with _state.inference_lock:
                _state.inference_backends[backend_id] = {
                    "backendId": backend_id,
                    "unitId": unit_id,
                    "openaiBaseUrl": openai_base_url,
                    "openaiHeaders": headers,
                }
                if payload.setActive:
                    _state.inference_active_backend_id = backend_id
                    _state.inference_active_openai_base_url = openai_base_url
                    _state.inference_active_openai_headers = headers
                _state.persist_inference_state()

            return _inference_backend_status_payload(
                backend_id=backend_id,
                openai_base_url=openai_base_url,
                unit_id=unit_id,
                unit_status=unit_status,
                active=bool(payload.setActive),
            )

        # llama_cpp_server
        if model_path is None:
            raise HTTPException(status_code=400, detail="Missing modelPath/modelId")
        _ensure_allowed_path(model_path, _state.config.allowed_roots)
        if not model_path.exists() or not model_path.is_file():
            raise HTTPException(status_code=404, detail="Model file not found")

        server_bin = (
            str(payload.serverBin).strip()
            if payload.serverBin
            else (
                _env_first_stripped(
                    "AAS_INFERENCE_LLAMA_CPP_SERVER_BIN", "AAS_LLAMA_CPP_SERVER_BIN"
                )
                or ""
            )
        )
        if not server_bin:
            raise HTTPException(
                status_code=400,
                detail="Missing serverBin (set AAS_INFERENCE_LLAMA_CPP_SERVER_BIN)",
            )
        server_path = Path(server_bin).expanduser().resolve()
        _ensure_allowed_path(server_path, _state.config.allowed_roots)
        if not server_path.exists():
            raise HTTPException(status_code=404, detail="serverBin not found")

        extra = [str(x) for x in (payload.extraArgs or [])]
        args = [
            "--model",
            str(model_path),
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            *extra,
        ]

        from plugins.local_agent_host.runtime_units import RuntimeUnitSpec

        spec = RuntimeUnitSpec(
            unit_id=unit_id,
            command=str(server_path),
            args=args,
            cwd=None,
            env={},
            kill_tree=True,
            job_object=False,
            capture_logs=True,
        )

        if payload.dryRun:
            return _inference_backend_status_payload(
                backend_id=backend_id,
                openai_base_url=openai_base_url,
                unit_id=unit_id,
                unit_status=None,
                active=bool(payload.setActive),
            )

        handle = _state.units.run(spec, timeout_sec=None)
        unit_status = _runtime_unit_status_payload(handle)
        ok = _wait_http_ready(
            f"http://127.0.0.1:{port}/v1/models",
            timeout_sec=int(payload.waitReadySec or 0),
        )
        if not ok:
            _state.units.stop(unit_id)
            stderr_tail = _read_stderr_tail(unit_status.get("logDir"))
            with _state.inference_lock:
                if backend_id in _state.inference_backends:
                    del _state.inference_backends[backend_id]
                if _state.inference_active_backend_id == backend_id:
                    _state.inference_active_backend_id = None
                    _state.inference_active_openai_base_url = None
                    _state.inference_active_openai_headers = None
                _state.persist_inference_state()
            raise HTTPException(
                status_code=502,
                detail=(
                    "Backend did not become ready (llama_cpp_server)"
                    + ("\n" + stderr_tail if stderr_tail else "")
                ),
            )

        with _state.inference_lock:
            _state.inference_backends[backend_id] = {
                "backendId": backend_id,
                "unitId": unit_id,
                "openaiBaseUrl": openai_base_url,
                "openaiHeaders": headers,
            }
            if payload.setActive:
                _state.inference_active_backend_id = backend_id
                _state.inference_active_openai_base_url = openai_base_url
                _state.inference_active_openai_headers = headers
            _state.persist_inference_state()

        return _inference_backend_status_payload(
            backend_id=backend_id,
            openai_base_url=openai_base_url,
            unit_id=unit_id,
            unit_status=unit_status,
            active=bool(payload.setActive),
        )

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
    async def lmstudio_models_load(
        request: Request, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        payload = await request.json()
        url = _join_url(_state.config.lmstudio_base_url, "/models/load")
        headers = _lmstudio_headers(_state.config)
        return await _proxy_json("POST", url, payload=payload, headers=headers)

    @app.post("/lmstudio/models/unload")
    async def lmstudio_models_unload(
        request: Request, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        payload = await request.json()
        url = _join_url(_state.config.lmstudio_base_url, "/models/unload")
        headers = _lmstudio_headers(_state.config)
        return await _proxy_json("POST", url, payload=payload, headers=headers)

    @app.post("/lmstudio/models/download")
    async def lmstudio_models_download(
        request: Request, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        payload = await request.json()
        url = _join_url(_state.config.lmstudio_base_url, "/models/download")
        headers = _lmstudio_headers(_state.config)
        return await _proxy_json("POST", url, payload=payload, headers=headers)

    @app.get("/lmstudio/models/download/status")
    async def lmstudio_models_download_status(
        _: None = Depends(_verify_token),
    ) -> Dict[str, Any]:
        url = _join_url(_state.config.lmstudio_base_url, "/models/download/status")
        headers = _lmstudio_headers(_state.config)
        return await _proxy_json("GET", url, headers=headers)

    @app.post("/lmstudio/proxy")
    async def lmstudio_proxy(
        payload: ProxyRequest, _: None = Depends(_verify_token)
    ) -> Any:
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
    async def lmstudio_openai_responses(
        request: Request, _: None = Depends(_verify_token)
    ) -> Any:
        payload = await request.json()
        payload = _apply_default_model(payload)
        url = _join_url(_state.config.lmstudio_openai_base_url, "/responses")
        headers = _lmstudio_headers(_state.config)
        if payload.get("stream"):
            return await _proxy_stream("POST", url, payload=payload, headers=headers)
        return await _proxy_json("POST", url, payload=payload, headers=headers)

    @app.post("/lmstudio/openai/chat-completions")
    async def lmstudio_openai_chat(
        request: Request, _: None = Depends(_verify_token)
    ) -> Any:
        payload = await request.json()
        payload = _apply_default_model(payload)
        url = _join_url(_state.config.lmstudio_openai_base_url, "/chat/completions")
        headers = _lmstudio_headers(_state.config)
        if payload.get("stream"):
            return await _proxy_stream("POST", url, payload=payload, headers=headers)
        return await _proxy_json("POST", url, payload=payload, headers=headers)

    @app.post("/lmstudio/anthropic/messages")
    async def lmstudio_anthropic_messages(
        request: Request, _: None = Depends(_verify_token)
    ) -> Any:
        payload = await request.json()
        payload = _apply_default_model(payload)
        url = _join_url(_state.config.lmstudio_anthropic_base_url, "/messages")
        headers = _lmstudio_headers(_state.config)
        if payload.get("stream"):
            return await _proxy_stream("POST", url, payload=payload, headers=headers)
        return await _proxy_json("POST", url, payload=payload, headers=headers)

    async def _openai_v1_proxy(request: Request, path: str) -> Any:
        payload: Optional[Dict[str, Any]] = None
        if request.method in {"POST", "PUT", "PATCH"}:
            try:
                payload = await request.json()
            except Exception:
                payload = None
        if isinstance(payload, dict):
            payload = _apply_default_model(payload)
            stream = bool(payload.get("stream"))
        else:
            stream = False
        params = dict(request.query_params) or None
        url = _join_url(_openai_v1_base_url(), path)
        headers = _openai_v1_headers()
        if stream:
            return await _proxy_stream(
                request.method,
                url,
                payload=payload,
                params=params,
                headers=headers,
            )
        return await _proxy_json(
            request.method,
            url,
            payload=payload,
            params=params,
            headers=headers,
        )

    @app.get("/v1/models")
    async def openai_v1_models(
        request: Request, _: None = Depends(_verify_token)
    ) -> Any:
        return await _openai_v1_proxy(request, "/models")

    @app.post("/v1/chat/completions")
    async def openai_v1_chat_completions(
        request: Request, _: None = Depends(_verify_token)
    ) -> Any:
        return await _openai_v1_proxy(request, "/chat/completions")

    @app.post("/v1/responses")
    async def openai_v1_responses(
        request: Request, _: None = Depends(_verify_token)
    ) -> Any:
        return await _openai_v1_proxy(request, "/responses")

    @app.post("/v1/embeddings")
    async def openai_v1_embeddings(
        request: Request, _: None = Depends(_verify_token)
    ) -> Any:
        return await _openai_v1_proxy(request, "/embeddings")

    @app.post("/fs/list")
    def fs_list(
        payload: FsListRequest, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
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
            for item in sorted(
                target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())
            ):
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
            raise HTTPException(
                status_code=400, detail="Refusing to delete directories"
            )
        _ensure_extension_allowed(target, _state.config)
        target.unlink()
        return {"path": str(target), "deleted": True}

    @app.post("/fs/mkdir")
    def fs_mkdir(
        payload: FsMkdirRequest, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
        if _state.config.read_only:
            raise HTTPException(status_code=403, detail="Read-only mode enabled")
        target = _ensure_allowed_path(Path(payload.path), _state.config.allowed_roots)
        if target.exists() and not payload.exist_ok:
            raise HTTPException(status_code=409, detail="Path exists")
        target.mkdir(parents=payload.parents, exist_ok=payload.exist_ok)
        return {"path": str(target), "created": True}

    @app.post("/fs/stat")
    def fs_stat(
        payload: FsStatRequest, _: None = Depends(_verify_token)
    ) -> Dict[str, Any]:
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
        overwrite = request.headers.get("X-Overwrite", "true").lower() in {
            "1",
            "true",
            "yes",
            "y",
        }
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
                            raise HTTPException(
                                status_code=403, detail="Shell execution disabled"
                            )
                        result = _run_shell_command(
                            command, timeout_sec, _state.config.max_output_chars
                        )
                        await websocket.send_json(
                            {
                                "type": "response",
                                "id": request_id,
                                "data": result.dict(),
                            }
                        )
                        continue
                    if req_type == "chat":
                        payload = message.get("payload") or cleaned
                        response = await _handle_chat(payload)
                        if isinstance(response, StreamingResponse):
                            async for chunk in response.body_iterator:  # type: ignore[attr-defined]
                                if chunk:
                                    text = _chunk_to_text(chunk)
                                    await websocket.send_json(
                                        {
                                            "type": "stream",
                                            "id": request_id,
                                            "data": text,
                                        }
                                    )
                            await websocket.send_json(
                                {"type": "done", "id": request_id}
                            )
                        else:
                            await websocket.send_json(
                                {"type": "response", "id": request_id, "data": response}
                            )
                        continue
                    if req_type in {"openai_responses", "openai-responses"}:
                        payload = message.get("payload") or {}
                        payload = _apply_default_model(payload)
                        url = _join_url(
                            _state.config.lmstudio_openai_base_url, "/responses"
                        )
                        headers = _lmstudio_headers(_state.config)
                        if payload.get("stream") or message.get("stream"):
                            response = await _proxy_stream(
                                "POST", url, payload=payload, headers=headers
                            )
                            async for chunk in response.body_iterator:  # type: ignore[attr-defined]
                                if chunk:
                                    text = _chunk_to_text(chunk)
                                    await websocket.send_json(
                                        {
                                            "type": "stream",
                                            "id": request_id,
                                            "data": text,
                                        }
                                    )
                            await websocket.send_json(
                                {"type": "done", "id": request_id}
                            )
                        else:
                            data = await _proxy_json(
                                "POST", url, payload=payload, headers=headers
                            )
                            await websocket.send_json(
                                {"type": "response", "id": request_id, "data": data}
                            )
                        continue
                    if req_type in {"openai_chat", "openai-chat"}:
                        payload = message.get("payload") or {}
                        payload = _apply_default_model(payload)
                        url = _join_url(
                            _state.config.lmstudio_openai_base_url, "/chat/completions"
                        )
                        headers = _lmstudio_headers(_state.config)
                        if payload.get("stream") or message.get("stream"):
                            response = await _proxy_stream(
                                "POST", url, payload=payload, headers=headers
                            )
                            async for chunk in response.body_iterator:  # type: ignore[attr-defined]
                                if chunk:
                                    text = _chunk_to_text(chunk)
                                    await websocket.send_json(
                                        {
                                            "type": "stream",
                                            "id": request_id,
                                            "data": text,
                                        }
                                    )
                            await websocket.send_json(
                                {"type": "done", "id": request_id}
                            )
                        else:
                            data = await _proxy_json(
                                "POST", url, payload=payload, headers=headers
                            )
                            await websocket.send_json(
                                {"type": "response", "id": request_id, "data": data}
                            )
                        continue
                    if req_type in {"anthropic_messages", "anthropic-messages"}:
                        payload = message.get("payload") or {}
                        payload = _apply_default_model(payload)
                        url = _join_url(
                            _state.config.lmstudio_anthropic_base_url, "/messages"
                        )
                        headers = _lmstudio_headers(_state.config)
                        if payload.get("stream") or message.get("stream"):
                            response = await _proxy_stream(
                                "POST", url, payload=payload, headers=headers
                            )
                            async for chunk in response.body_iterator:  # type: ignore[attr-defined]
                                if chunk:
                                    text = _chunk_to_text(chunk)
                                    await websocket.send_json(
                                        {
                                            "type": "stream",
                                            "id": request_id,
                                            "data": text,
                                        }
                                    )
                            await websocket.send_json(
                                {"type": "done", "id": request_id}
                            )
                        else:
                            data = await _proxy_json(
                                "POST", url, payload=payload, headers=headers
                            )
                            await websocket.send_json(
                                {"type": "response", "id": request_id, "data": data}
                            )
                        continue
                    if req_type == "proxy":
                        proxy_payload = message.get("payload") or {}
                        method = proxy_payload.get("method", "POST")
                        path = proxy_payload.get("path")
                        if not path:
                            raise ValueError("Missing proxy path")
                        base_url = (
                            proxy_payload.get("base_url")
                            or _state.config.lmstudio_base_url
                        )
                        url = _join_url(base_url, path)
                        headers = _lmstudio_headers(
                            _state.config, proxy_payload.get("headers")
                        )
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
                                    text = _chunk_to_text(chunk)
                                    await websocket.send_json(
                                        {
                                            "type": "stream",
                                            "id": request_id,
                                            "data": text,
                                        }
                                    )
                            await websocket.send_json(
                                {"type": "done", "id": request_id}
                            )
                        else:
                            data = await _proxy_json(
                                method,
                                url,
                                payload=proxy_payload.get("json"),
                                params=proxy_payload.get("params"),
                                headers=headers,
                            )
                            await websocket.send_json(
                                {"type": "response", "id": request_id, "data": data}
                            )
                        continue
                    if req_type == "fs_read":
                        payload = FsRead(**cleaned)
                        result = fs_read(payload, None)
                        await websocket.send_json(
                            {"type": "response", "id": request_id, "data": result}
                        )
                        continue
                    if req_type == "fs_write":
                        payload = FsWrite(**cleaned)
                        result = fs_write(payload, None)
                        await websocket.send_json(
                            {"type": "response", "id": request_id, "data": result}
                        )
                        continue
                    if req_type == "fs_list":
                        payload = FsListRequest(**cleaned)
                        result = fs_list(payload, None)
                        await websocket.send_json(
                            {"type": "response", "id": request_id, "data": result}
                        )
                        continue
                    if req_type == "fs_stat":
                        payload = FsStatRequest(**cleaned)
                        result = fs_stat(payload, None)
                        await websocket.send_json(
                            {"type": "response", "id": request_id, "data": result}
                        )
                        continue
                    if req_type == "fs_delete":
                        payload = FsPath(**cleaned)
                        result = fs_delete(payload, None)
                        await websocket.send_json(
                            {"type": "response", "id": request_id, "data": result}
                        )
                        continue
                    if req_type == "fs_mkdir":
                        payload = FsMkdirRequest(**cleaned)
                        result = fs_mkdir(payload, None)
                        await websocket.send_json(
                            {"type": "response", "id": request_id, "data": result}
                        )
                        continue
                    if req_type == "tunnel_start":
                        provider = message.get("provider")
                        funnel = message.get("funnel")
                        result = tunnel_start(
                            TunnelStartRequest(provider=provider, funnel=funnel), None
                        )
                        await websocket.send_json(
                            {"type": "response", "id": request_id, "data": result}
                        )
                        continue
                    if req_type == "tunnel_stop":
                        result = tunnel_stop(None)
                        await websocket.send_json(
                            {"type": "response", "id": request_id, "data": result}
                        )
                        continue
                    if req_type == "tunnel_status":
                        result = tunnel_status(None)
                        await websocket.send_json(
                            {"type": "response", "id": request_id, "data": result}
                        )
                        continue
                    await websocket.send_json(
                        {"type": "error", "id": request_id, "error": "Unknown type"}
                    )
                except Exception as exc:
                    await websocket.send_json(
                        {"type": "error", "id": request_id, "error": str(exc)}
                    )
        except WebSocketDisconnect:
            return

    return app


app = create_app()


def _shell_env_with_git() -> Dict[str, str]:
    env = os.environ.copy()
    if os.name != "nt":
        return env

    default_pathext = ".COM;.EXE;.BAT;.CMD;.VBS;.VBE;.JS;.JSE;.WSF;.WSH;.MSC;.CPL"
    current_pathext = (env.get("PATHEXT") or "").upper()
    if ".EXE" not in current_pathext.split(";"):
        env["PATHEXT"] = default_pathext

    path_value = env.get("PATH", "")
    if shutil.which("git", path=path_value):
        return env

    candidates = [
        r"C:\Program Files\Git\cmd",
        r"C:\Program Files\Git\bin",
    ]
    for candidate in candidates:
        if Path(candidate, "git.exe").exists():
            env["PATH"] = (
                candidate if not path_value else f"{candidate}{os.pathsep}{path_value}"
            )
            break
    return env


def _run_shell_command(command: str, timeout_sec: int, limit: int) -> ShellResponse:
    try:
        env = _shell_env_with_git()
        proc = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            env=env,
        )
        stdout = _truncate(proc.stdout or "", limit)
        stderr = _truncate(proc.stderr or "", limit)
        return ShellResponse(exit_code=proc.returncode, stdout=stdout, stderr=stderr)
    except subprocess.TimeoutExpired as exc:
        stdout = _truncate(
            (exc.stdout or "") if isinstance(exc.stdout, str) else "", limit
        )
        stderr = _truncate(
            (exc.stderr or "") if isinstance(exc.stderr, str) else "", limit
        )
        return ShellResponse(
            exit_code=124, stdout=stdout, stderr=stderr or "Command timed out"
        )
    except Exception as exc:
        return ShellResponse(exit_code=1, stdout="", stderr=str(exc))


class WorkPacketInitPayload(BaseModel):
    packetId: str
    title: Optional[str] = None
    goal: Optional[str] = None
    constraints: list[str] = Field(default_factory=list)
    preset: Optional[str] = None
    verifyCommands: Optional[list[str]] = None
