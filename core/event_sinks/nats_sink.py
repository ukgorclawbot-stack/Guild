from __future__ import annotations

"""NATS event sink for publishing EventEnvelope payloads."""

import asyncio
import json

from loguru import logger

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
        await self._ensure_client()
        if not self._client:
            return
        payload = json.dumps(envelope.to_dict()).encode("utf-8")
        try:
            await self._client.publish(self._subject, payload)
        except Exception as exc:
            logger.warning(f"NATS publish failed: {exc}")

    async def _ensure_client(self) -> None:
        if self._client is not None or not self._available:
            return
        async with self._lock:
            if self._client is not None or not self._available:
                return
            try:
                import nats
            except ImportError:
                logger.warning("nats-py not installed; skipping NATS sink")
                self._available = False
                return
            try:
                self._client = nats.aio.client.Client()
                await self._client.connect(servers=[self._url])
                logger.info(f"NATS sink connected: {self._url} ({self._subject})")
            except Exception as exc:
                logger.warning(f"NATS connection failed: {exc}")
                self._available = False
