from __future__ import annotations

"""NATS event sink for publishing EventEnvelope payloads."""

import asyncio
import importlib
import json
from typing import Any, cast

from loguru import logger

from core.comm.validate import validate_outbound_or_log

from core.event_bus import EventEnvelope, EventSink


class NatsEventSink(EventSink):
    """Publish events to a NATS subject."""

    def __init__(self, url: str, subject: str = "aas.events") -> None:
        self._url = url
        self._subject = subject
        self._client = None
        self._lock = asyncio.Lock()
        self._available = True

    async def publish(self, envelope: EventEnvelope) -> None:
        if not self._available:
            return
        # Prevent NATS echo loops when a NATS bridge re-emits into the event bus.
        if getattr(envelope.source, "component", None) == "nats-events-bridge":
            return

        if not validate_outbound_or_log(envelope.to_dict(), context="nats-event-sink"):
            return
        await self._ensure_client()
        if not self._client:
            return
        # `EventEnvelope.to_dict()` includes both legacy camelCase keys and the
        # universal snake_case keys (kind/topic/message_id/etc).
        payload = json.dumps(
            envelope.to_dict(), ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")
        try:
            await cast(Any, self._client).publish(self._subject, payload)
        except Exception as exc:
            logger.warning(f"NATS publish failed: {exc}")

    async def _ensure_client(self) -> None:
        if self._client is not None or not self._available:
            return
        async with self._lock:
            if self._client is not None or not self._available:
                return
            try:
                mod: Any = importlib.import_module("nats.aio.client")  # type: ignore
                client_cls = getattr(mod, "Client", None)
                if client_cls is None:
                    raise ImportError("nats client missing")
            except Exception:
                logger.warning("nats-py not installed; skipping NATS sink")
                self._available = False
                return
            try:
                self._client = client_cls()
                await cast(Any, self._client).connect(servers=[self._url])
                logger.info(f"NATS sink connected: {self._url} ({self._subject})")
            except Exception as exc:
                logger.warning(f"NATS connection failed: {exc}")
                self._available = False
