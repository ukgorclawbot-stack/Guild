from __future__ import annotations

import asyncio
import contextlib
import importlib
import json
import os
import time
from typing import Any, Dict, Optional, cast

from loguru import logger

from core.comm.normalize import normalize_comm_envelope
from core.comm.nats_publisher import NatsPublisher
from core.comm.validate import validate_inbound_or_log


class NatsEventBridge:
    """Bridge NATS `aas.events` into the in-process EventBus.

    Subscribes to a single subject (default: `aas.events`) and re-emits decoded
    envelopes onto `hub.events`.

    Loop prevention:
    - Re-emitted events use `source_component="nats-events-bridge"`.
    - `NatsEventSink` should skip publishing events with that component.

    Dedupe:
    - TTL cache keyed by `(topic, message_id)`.
    """

    def __init__(
        self,
        hub: Any,
        *,
        url: Optional[str] = None,
        subject: Optional[str] = None,
    ) -> None:
        self._hub = hub
        self._url = (
            url
            or os.getenv("AAS_NATS_URL")
            or NatsPublisher.resolve_url(getattr(hub, "config", None))
            or ""
        ).strip() or None
        self._token = NatsPublisher.resolve_token(getattr(hub, "config", None))
        self._subject = (subject or os.getenv("AAS_NATS_SUBJECT", "aas.events")).strip()
        self._instance_id = getattr(
            getattr(hub, "config", None), "instance_id", None
        ) or os.getenv("AAS_INSTANCE_ID")
        self._client: Optional[Any] = None
        self._sub: Optional[Any] = None
        self._running = False
        self._stop = asyncio.Event()
        self._lock = asyncio.Lock()

        self._seen: Dict[str, float] = {}
        self._seen_ttl = _read_int_env("AAS_EVENTS_NATS_DEDUPE_TTL", 300)
        self._seen_max = _read_int_env("AAS_EVENTS_NATS_DEDUPE_MAX", 8192)

    def _dedupe_key(self, topic: str, message_id: str) -> str:
        return f"{topic}:{message_id}"

    def _note_seen(self, topic: str, message_id: str) -> bool:
        now = time.time()
        key = self._dedupe_key(topic, message_id)
        prior = self._seen.get(key)
        duplicate = False
        if prior is not None:
            if self._seen_ttl <= 0 or (now - prior) <= self._seen_ttl:
                duplicate = True
        self._seen[key] = now

        if self._seen_ttl > 0:
            expired = [k for k, ts in self._seen.items() if (now - ts) > self._seen_ttl]
            for k in expired:
                self._seen.pop(k, None)

        if len(self._seen) > self._seen_max:
            sorted_items = sorted(self._seen.items(), key=lambda item: item[1])
            trim = len(self._seen) - self._seen_max
            for k, _ in sorted_items[:trim]:
                self._seen.pop(k, None)

        return duplicate

    async def start(self) -> bool:
        if self._running:
            return True
        if not self._url:
            return False
        events = getattr(self._hub, "events", None)
        if events is None:
            return False

        async with self._lock:
            if self._running:
                return True
            try:
                nats_mod: Any = importlib.import_module("nats")
                aio_mod = getattr(nats_mod, "aio", None)
                client_mod = getattr(aio_mod, "client", None)
                client_cls = getattr(client_mod, "Client", None)
                if client_cls is None:
                    raise ImportError("nats client missing")
            except Exception:
                logger.warning("nats-py not installed; events NATS bridge disabled")
                return False

            try:
                self._client = client_cls()
                await cast(Any, self._client).connect(
                    servers=[self._url], token=self._token
                )
            except Exception as exc:
                logger.warning(f"Events NATS bridge connection failed: {exc}")
                self._client = None
                return False

            async def _on_message(msg) -> None:
                try:
                    raw = msg.data.decode("utf-8")
                    payload = json.loads(raw)
                    if not isinstance(payload, dict):
                        return
                    await self.handle_inbound_payload(payload)
                except Exception as exc:
                    logger.debug(f"Events NATS bridge message handling failed: {exc}")

            try:
                self._sub = await cast(Any, self._client).subscribe(
                    self._subject, cb=_on_message
                )
            except Exception as exc:
                logger.warning(f"Events NATS bridge subscribe failed: {exc}")
                with contextlib.suppress(Exception):
                    await cast(Any, self._client).close()
                self._client = None
                self._sub = None
                return False

            self._running = True
            logger.info(f"Events NATS bridge active: {self._url} ({self._subject})")
            return True

    async def handle_inbound_payload(self, payload: Dict[str, Any]) -> bool:
        """Handle an inbound NATS message payload.

        Returns True if the message was accepted and emitted.
        """

        events = getattr(self._hub, "events", None)
        if events is None:
            return False

        normalized = normalize_comm_envelope(payload)
        if not validate_inbound_or_log(normalized, context="nats-events-bridge"):
            return False
        if _should_ignore_self(normalized, self._instance_id):
            return False

        topic = str(normalized.get("topic") or normalized.get("event_type") or "")
        message_id = str(normalized.get("message_id") or "")
        if not topic or not message_id:
            return False
        if self._note_seen(topic, message_id):
            return False

        event_type = str(
            normalized.get("event_type") or normalized.get("eventType") or topic
        )
        source_plugin = None
        src = normalized.get("source")
        if isinstance(src, dict):
            source_plugin = src.get("plugin")

        events.emit(
            event_type,
            normalized,
            source_component="nats-events-bridge",
            source_plugin=str(source_plugin) if source_plugin else None,
            trace_id=normalized.get("trace_id"),
            correlation_id=normalized.get("correlation_id"),
        )
        return True

    async def run(self) -> None:
        self._stop.clear()
        backoff = 1.0
        try:
            while not self._stop.is_set():
                if not self._running:
                    started = await self.start()
                    if not started:
                        await asyncio.sleep(min(10.0, backoff))
                        backoff = min(30.0, backoff * 2.0)
                        continue
                    backoff = 1.0
                await asyncio.sleep(1.0)
        except asyncio.CancelledError:
            pass
        finally:
            with contextlib.suppress(Exception):
                await self.stop()

    async def stop(self) -> None:
        self._stop.set()
        if not self._running:
            return
        self._running = False
        async with self._lock:
            if self._client is not None:
                with contextlib.suppress(Exception):
                    await cast(Any, self._client).close()
            self._client = None
            self._sub = None


def _read_int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except Exception:
        return default


def _should_ignore_self(normalized: Dict[str, Any], instance_id: Optional[str]) -> bool:
    if not instance_id:
        return False
    source = normalized.get("source")
    if not isinstance(source, dict):
        return False
    src_instance = source.get("instanceId") or source.get("instance_id")
    if not src_instance:
        return False
    return str(src_instance) == str(instance_id)
