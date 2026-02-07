from __future__ import annotations

import asyncio
import json
import os
import socket
import ssl
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import uvicorn
from loguru import logger


def _env_flag(name: str, default: str = "true") -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes", "on"}


def _parse_ports(raw: str) -> List[int]:
    ports: List[int] = []
    for chunk in raw.split(","):
        value = chunk.strip()
        if not value:
            continue
        try:
            port = int(value)
        except ValueError:
            continue
        if 0 < port < 65536:
            ports.append(port)
    return ports


def _default_compat_ports(web_port: int) -> List[int]:
    if web_port == 8000:
        return [8001]
    if web_port == 8001:
        return [8000]
    return []


def _resolve_compat_ports(web_port: int) -> List[int]:
    raw = os.getenv("AAS_WEB_COMPAT_PORTS")
    if raw:
        return [p for p in _parse_ports(raw) if p != web_port]
    if not _env_flag("AAS_WEB_COMPAT_AUTO", "true"):
        return []
    return [p for p in _default_compat_ports(web_port) if p != web_port]


def _probe_host(host: str) -> str:
    if host in {"0.0.0.0", "::"}:
        return "127.0.0.1"
    return host


def _is_port_free(host: str, port: int) -> bool:
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    try:
        with socket.socket(family, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind((host, port))
        return True
    except OSError:
        return False


def _find_free_port(host: str, start: int, attempts: int = 10) -> Optional[int]:
    for offset in range(attempts):
        candidate = start + offset
        if _is_port_free(host, candidate):
            return candidate
    return None


def _health_probe(host: str, port: int, scheme: str, timeout: float) -> bool:
    url = f"{scheme}://{host}:{port}/health"
    request = Request(url, method="GET")
    context = None
    if scheme == "https":
        context = ssl._create_unverified_context()
    try:
        with urlopen(request, timeout=timeout, context=context) as resp:
            if resp.status != 200:
                return False
            try:
                data = json.loads(resp.read().decode("utf-8"))
            except Exception:
                return True
            if isinstance(data, dict):
                status = data.get("status") or data.get("overall_status")
                if status:
                    return str(status).lower() == "healthy"
            return True
    except (HTTPError, URLError, OSError):
        return False


@dataclass
class WebRuntime:
    host: str
    port: int
    ssl_kwargs: Dict[str, Any]
    server: uvicorn.Server
    task: Optional[asyncio.Task] = None
    alias_servers: Dict[int, uvicorn.Server] = field(default_factory=dict)
    alias_tasks: Dict[int, asyncio.Task] = field(default_factory=dict)


async def run_api_self_repair(
    *,
    app: Any,
    web_runtime: WebRuntime,
    background_tasks: List[asyncio.Task],
    update_runtime: Callable[[str, int], None],
    track_task: Optional[Callable[[asyncio.Task, str], None]] = None,
) -> None:
    if not _env_flag("AAS_SMART_FUNCTIONS_ENABLED", "true"):
        return
    if not _env_flag("AAS_SMART_API_REPAIR", "true"):
        return

    interval = max(3, int(os.getenv("AAS_SMART_API_REPAIR_INTERVAL", "10")))
    failure_threshold = max(1, int(os.getenv("AAS_SMART_API_REPAIR_FAILURES", "2")))
    timeout = float(os.getenv("AAS_SMART_API_REPAIR_TIMEOUT", "1.2"))
    allow_port_shift = _env_flag("AAS_SMART_API_REPAIR_ALLOW_PORT_SHIFT", "false")
    scheme = "https" if web_runtime.ssl_kwargs else "http"

    compat_ports = _resolve_compat_ports(web_runtime.port)
    compat_host = (
        "127.0.0.1"
        if _env_flag("AAS_WEB_COMPAT_LOCAL_ONLY", "true")
        else _probe_host(web_runtime.host)
    )

    async def ensure_alias_server(port: int) -> None:
        if port == web_runtime.port:
            return
        existing = web_runtime.alias_tasks.get(port)
        if existing and not existing.done():
            return
        if not _is_port_free(compat_host, port):
            return
        config = uvicorn.Config(
            app,
            host=compat_host,
            port=port,
            log_level="info",
            **web_runtime.ssl_kwargs,
        )
        server = uvicorn.Server(config)
        task = asyncio.create_task(server.serve())
        web_runtime.alias_servers[port] = server
        web_runtime.alias_tasks[port] = task
        background_tasks.append(task)
        if track_task:
            track_task(task, f"Web alias {compat_host}:{port}")
        logger.info(f"API compat listener started on {compat_host}:{port}")

    for port in compat_ports:
        await ensure_alias_server(port)

    failures = 0
    compat_source = web_runtime.port
    startup_grace = max(
        0, int(os.getenv("AAS_SMART_API_REPAIR_STARTUP_GRACE", "5"))
    )
    if startup_grace:
        await asyncio.sleep(startup_grace)

    async def restart_main(reason: str) -> None:
        nonlocal failures
        failures = 0
        logger.warning(f"API self-repair: restarting web server ({reason})")
        try:
            if web_runtime.server:
                web_runtime.server.should_exit = True
        except Exception:
            pass
        if web_runtime.task and not web_runtime.task.done():
            try:
                await asyncio.wait_for(web_runtime.task, timeout=8)
            except asyncio.TimeoutError:
                web_runtime.task.cancel()

        host = web_runtime.host
        port = web_runtime.port
        probe_host = _probe_host(host)
        if not _is_port_free(probe_host, port):
            if allow_port_shift:
                fallback = _find_free_port(probe_host, port + 1, attempts=10)
                if fallback:
                    port = fallback
                else:
                    logger.warning(
                        f"API self-repair: no free port near {web_runtime.port}"
                    )
                    return
            else:
                logger.warning(
                    f"API self-repair: port {port} busy; set AAS_SMART_API_REPAIR_ALLOW_PORT_SHIFT=1 to auto-shift."
                )
                return

        config = uvicorn.Config(
            app, host=host, port=port, log_level="info", **web_runtime.ssl_kwargs
        )
        server = uvicorn.Server(config)
        task = asyncio.create_task(server.serve())
        web_runtime.server = server
        web_runtime.task = task
        web_runtime.port = port
        background_tasks.append(task)
        if track_task:
            track_task(task, f"Web server {host}:{port} (restarted)")
        update_runtime(host, port)
        logger.success(f"API self-repair: web server running on {host}:{port}")

    while True:
        try:
            probe_host = _probe_host(web_runtime.host)
            ok = await asyncio.to_thread(
                _health_probe, probe_host, web_runtime.port, scheme, timeout
            )
            if ok:
                failures = 0
            else:
                failures += 1
                if failures >= failure_threshold:
                    await restart_main("health probe failed")
            if web_runtime.port != compat_source:
                compat_ports = _resolve_compat_ports(web_runtime.port)
                compat_source = web_runtime.port
            for port in compat_ports:
                await ensure_alias_server(port)
        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.debug(f"API self-repair loop error: {exc}")
        await asyncio.sleep(interval)
