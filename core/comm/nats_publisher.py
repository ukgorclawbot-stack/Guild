from __future__ import annotations

import asyncio
import json
import os
from typing import Any, Dict, Optional, cast

from loguru import logger

from core.comm.validate import validate_outbound_or_log


def _sanitize_subject_token(value: str) -> str:
    # NATS subjects are dot-delimited tokens; keep it conservative.
    allowed = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-+")
    cleaned = "".join(ch if ch in allowed else "_" for ch in value)
    return cleaned or "_"


class NatsPublisher:
    """Minimal NATS publisher for hive envelopes.

    Uses nats-py if installed. If not installed or connection fails, publishing
    becomes a no-op (but does not crash the hub).
    """

    def __init__(
        self,
        url: Optional[str],
        subject_prefix: str = "aas.hive",
        token: Optional[str] = None,
    ) -> None:
        self._url = (url or "").strip() or None
        self._token = token
        self._subject_prefix = subject_prefix
        self._client: Optional[Any] = None
        self._lock = asyncio.Lock()
        self._lib_available = True
        self._next_connect_attempt = 0.0
        self._connect_backoff = 1.0
        self._connect_backoff_max = 30.0

    @staticmethod
    def resolve_url(config: Any = None) -> Optional[str]:
        return (
            os.getenv("AAS_NATS_URL")
            or getattr(config, "agent_bus_url", None)
            or os.getenv("AGENT_BUS_URL")
        )

    @staticmethod
    def resolve_token(config: Any = None) -> Optional[str]:
        # 1. Try config (highest priority)
        secret = getattr(config, "agent_bus_token", None)
        if secret and hasattr(secret, "get_secret_value"):
            try:
                val = secret.get_secret_value()
                if val and val != "placeholder":
                    logger.debug("🔑 Found NATS token in config")
                    return val
            except Exception:
                pass

        # 2. Try environment variable
        token = os.getenv("NATS_AUTH_TOKEN")
        if token and token != "placeholder":
            logger.debug("🔑 Found NATS token in environment")
            return token

        logger.debug("⚠️ No NATS auth token found")
        return None

    async def publish(
        self, module_id: str, event_type: str, envelope: Dict[str, Any]
    ) -> None:
        await self.try_publish(module_id, event_type, envelope)

    async def try_publish(
        self, module_id: str, event_type: str, envelope: Dict[str, Any]
    ) -> bool:
        if not validate_outbound_or_log(envelope, context="nats-publisher"):
            return False
        if not self._lib_available or not self._url:
            return False
        ok = await self._ensure_client()
        if not ok or not self._client:
            return False
        module_token = _sanitize_subject_token(str(module_id))
        event_token = ".".join(
            _sanitize_subject_token(part) for part in str(event_type).split(".")
        )
        subject = f"{self._subject_prefix}.{module_token}.{event_token}"
        payload = json.dumps(
            envelope, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")
        try:
            await self._client.publish(subject, payload)
            self._connect_backoff = 1.0
            return True
        except Exception as exc:
            logger.warning(f"NATS publish failed: {exc}")
            try:
                # Force reconnect on next attempt.
                self._client = None
            except Exception:
                pass
            now = asyncio.get_running_loop().time()
            self._next_connect_attempt = now + self._connect_backoff
            self._connect_backoff = min(
                self._connect_backoff * 2.0, self._connect_backoff_max
            )
            return False

    async def _ensure_client(self) -> bool:
        if self._client is not None:
            return True
        if not self._lib_available or not self._url:
            return False
        now = asyncio.get_running_loop().time()
        if now < self._next_connect_attempt:
            return False
        async with self._lock:
            if self._client is not None:
                return True
            now = asyncio.get_running_loop().time()
            if now < self._next_connect_attempt:
                return False
            try:
                import nats
            except ImportError:
                logger.warning("nats-py not installed; skipping hive NATS channel")
                self._lib_available = False
                return False
            try:
                nats_any: Any = cast(Any, nats)
                aio_mod = getattr(nats_any, "aio", None)
                client_mod = getattr(aio_mod, "client", None)
                client_cls = getattr(client_mod, "Client", None)
                if client_cls is None:
                    logger.warning(
                        "nats-py client unavailable; skipping hive NATS channel"
                    )
                    return False
                self._client = client_cls()
                await cast(Any, self._client).connect(
                    servers=[self._url], token=self._token
                )
                logger.info(
                    f"Hive NATS channel connected: {self._url} ({self._subject_prefix}.*)"
                )
                self._connect_backoff = 1.0
                return True
            except Exception as exc:
                logger.warning(f"Hive NATS connection failed: {exc}")
                self._client = None
                self._next_connect_attempt = now + self._connect_backoff
                self._connect_backoff = min(
                    self._connect_backoff * 2.0, self._connect_backoff_max
                )
                return False

    async def close(self) -> None:
        async with self._lock:
            if self._client is None:
                return
            try:
                await self._client.close()
            except Exception:
                pass
            self._client = None
