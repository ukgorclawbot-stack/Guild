from __future__ import annotations

import os
import socket
import subprocess
import time
from pathlib import Path
from typing import Optional, Tuple
from urllib.parse import urlparse

from loguru import logger
from core.process_utils import build_subprocess_kwargs

_LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1", "0.0.0.0"}


def _normalize_url(url: str) -> str:
    if "://" not in url:
        return f"nats://{url}"
    return url


def _parse_target(url: str) -> Optional[Tuple[str, int]]:
    try:
        parsed = urlparse(_normalize_url(url))
    except Exception:
        return None
    if not parsed.hostname:
        return None
    port = parsed.port or 4222
    return parsed.hostname, port


def _can_connect(host: str, port: int, timeout: float = 0.5) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _can_bind(host: str, port: int) -> bool:
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    try:
        with socket.socket(family, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind((host, port))
        return True
    except OSError:
        return False


def _select_local_port(host: str, preferred: int) -> Optional[int]:
    fallback = int(os.getenv("AAS_NATS_FALLBACK_PORT", "4230"))
    if _can_bind(host, preferred):
        return preferred
    if fallback != preferred and _can_bind(host, fallback):
        return fallback
    return None


def _resolve_nats_url(config) -> Optional[str]:
    return (
        os.getenv("AAS_NATS_URL")
        or getattr(config, "agent_bus_url", None)
        or os.getenv("AGENT_BUS_URL")
    )


def _resolve_token(config) -> Optional[str]:
    # 1. Try config
    secret = getattr(config, "agent_bus_token", None)
    if secret and hasattr(secret, "get_secret_value"):
        try:
            val = secret.get_secret_value()
            if val and val != "placeholder":
                return val
        except Exception:
            pass

    # 2. Try environment
    token = os.getenv("NATS_AUTH_TOKEN")
    if token and token != "placeholder":
        return token

    return None


def _autostart_enabled() -> bool:
    raw = os.getenv("AAS_NATS_AUTOSTART", "true").strip().lower()
    return raw not in {"0", "false", "no", "off"}


def ensure_nats_running(config, workspace_root: Path) -> bool:
    url = _resolve_nats_url(config)
    if not url:
        return False

    target = _parse_target(url)
    if not target:
        logger.warning(f"Invalid NATS URL; skipping autostart: {url}")
        return False
    host, port = target

    if _can_connect(host, port):
        return True

    if host not in _LOCAL_HOSTS or not _autostart_enabled():
        logger.warning(
            f"NATS not reachable at {host}:{port}; autostart disabled or non-local URL."
        )
        return False

    bind_host = "127.0.0.1" if host in _LOCAL_HOSTS else host
    selected_port = _select_local_port(bind_host, port)
    if selected_port is None:
        logger.warning(f"NATS port {port} unavailable and fallback not usable.")
        return False
    if selected_port != port:
        new_url = f"nats://{host}:{selected_port}"
        try:
            config.agent_bus_url = new_url
        except Exception:
            pass
        os.environ["AGENT_BUS_URL"] = new_url
        logger.info(f"NATS port {port} unavailable; using fallback {selected_port}.")

    script = (
        workspace_root / "scripts" / "start_nats_local.ps1"
        if os.name == "nt"
        else workspace_root / "scripts" / "start_nats_local.sh"
    )
    if not script.exists():
        logger.warning(f"NATS autostart script not found: {script}")
        return False

    logger.info(f"Attempting to start local NATS for {url}")
    env = os.environ.copy()
    token = _resolve_token(config)
    if token:
        env["NATS_AUTH_TOKEN"] = token
    env["NATS_PORT"] = str(selected_port)
    env.setdefault("NATS_HTTP_PORT", str(selected_port + 4000))

    try:
        subprocess_kwargs = build_subprocess_kwargs(detached=False)
        if os.name == "nt":
            cmd = [
                "powershell",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(script),
            ]
        else:
            cmd = ["bash", str(script)]
        subprocess.run(
            cmd,
            cwd=str(workspace_root),
            env=env,
            check=False,
            timeout=20,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess_kwargs["creationflags"],
            start_new_session=subprocess_kwargs["start_new_session"],
        )
    except Exception as exc:
        logger.warning(f"NATS autostart failed: {exc}")
        return False

    for _ in range(12):
        if _can_connect(host, port, timeout=0.25):
            return True
        time.sleep(0.25)
    logger.warning(f"NATS did not start within timeout at {host}:{port}")
    return False
