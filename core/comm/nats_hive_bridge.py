from __future__ import annotations

import asyncio
import contextlib
import json
import os
import time
from typing import Any, Dict, Optional, Tuple, cast

from loguru import logger

from core.comm.envelope import HiveCommEnvelope
from core.comm.nats_publisher import NatsPublisher
from core.comm.normalize import normalize_comm_envelope
from core.comm.validate import validate_inbound_or_log


class NatsHiveBridge:
    """Bridge between NATS hive subjects and the in-process event bus.

    Inbound:
    - Subscribe to `AAS_HIVE_NATS_SUBJECT` (default: `aas.hive.>`) and re-emit the
      decoded payload onto `hub.events`.

    Outbound:
    - Subscribe to local `hive.ack` events and publish them to NATS so remote
      senders can observe ACKs.

    Dedupe:
    - Uses a TTL cache keyed by `(event_type, message_id)`.
    """

    def __init__(
        self,
        hub: Any,
        *,
        url: Optional[str] = None,
        subject_prefix: Optional[str] = None,
        publisher: Optional[NatsPublisher] = None,
    ) -> None:
        self._hub = hub
        self._url = (
            url or NatsPublisher.resolve_url(getattr(hub, "config", None)) or ""
        ).strip() or None
        self._token = NatsPublisher.resolve_token(getattr(hub, "config", None))
        self._subject_prefix = (
            subject_prefix
            or os.getenv("AAS_HIVE_NATS_SUBJECT", "aas.hive").strip()
            or "aas.hive"
        )
        self._subject = (
            f"{self._subject_prefix}.>"
            if not self._subject_prefix.endswith(">")
            else self._subject_prefix
        )
        self._client: Optional[Any] = None
        self._sub: Optional[Any] = None
        self._running = False
        self._stop = asyncio.Event()
        self._lock = asyncio.Lock()

        self._seen: Dict[str, float] = {}
        self._seen_ttl = self._read_int_env("AAS_HIVE_NATS_DEDUPE_TTL", 300)
        self._seen_max = self._read_int_env("AAS_HIVE_NATS_DEDUPE_MAX", 4096)

        self._publisher = publisher or NatsPublisher(
            self._url, subject_prefix=self._subject_prefix, token=self._token
        )
        self._instance_id = getattr(
            getattr(hub, "config", None), "instance_id", None
        ) or os.getenv("AAS_INSTANCE_ID")
        self._local_ack_handler = None

    @staticmethod
    def _read_int_env(name: str, default: int) -> int:
        raw = os.getenv(name)
        if raw is None:
            return default
        try:
            return int(raw)
        except Exception:
            return default

    @staticmethod
    def _dedupe_key(event_type: str, message_id: str) -> str:
        return f"{event_type}:{message_id}"

    def _note_seen(self, event_type: str, message_id: str) -> bool:
        now = time.time()
        key = self._dedupe_key(event_type, message_id)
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

    def _extract_event_type_and_message_id(
        self, payload: Dict[str, Any]
    ) -> Tuple[Optional[str], Optional[str]]:
        event_type = payload.get("event_type") or payload.get("topic")
        message_id = payload.get("message_id")
        if event_type is not None:
            event_type = str(event_type)
        if message_id is not None:
            message_id = str(message_id)
        return event_type or None, message_id or None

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
                import nats
            except ImportError:
                logger.warning("nats-py not installed; hive NATS bridge disabled")
                return False

            try:
                nats_any: Any = cast(Any, nats)
                self._client = nats_any.aio.client.Client()  # type: ignore[attr-defined]
                await cast(Any, self._client).connect(
                    servers=[self._url], token=self._token
                )
            except Exception as exc:
                logger.warning(f"Hive NATS bridge connection failed: {exc}")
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
                    logger.debug(f"Hive NATS bridge message handling failed: {exc}")

            try:
                self._sub = await cast(Any, self._client).subscribe(
                    self._subject, cb=_on_message
                )
            except Exception as exc:
                logger.warning(f"Hive NATS bridge subscribe failed: {exc}")
                with contextlib.suppress(Exception):
                    await self._client.close()  # type: ignore[union-attr]
                self._client = None
                self._sub = None
                return False

            # Publish local ACKs to NATS.
            def _on_local_ack(envelope: Any) -> None:
                try:
                    if getattr(envelope, "event_type", "") != "hive.ack":
                        return
                    source = getattr(envelope, "source", None)
                    if (
                        source is not None
                        and getattr(source, "component", None) == "nats-bridge"
                    ):
                        return
                    payload = getattr(envelope, "payload", None)
                    if not isinstance(payload, dict):
                        return
                    message_id = payload.get("message_id")
                    if not message_id:
                        return
                    module_id = payload.get("module_id") or "unknown"
                    sequence_raw = payload.get("sequence")
                    try:
                        sequence = int(sequence_raw) if sequence_raw is not None else 0
                    except Exception:
                        sequence = 0
                    env = HiveCommEnvelope.build(
                        module_id=str(module_id),
                        event_type="hive.ack",
                        payload=payload,
                        sequence=sequence,
                        require_ack=False,
                        message_id=str(message_id),
                        source={
                            "service": "aas-hub",
                            "component": "module-hive",
                            "instanceId": self._instance_id,
                        },
                    )
                    # Avoid immediately re-processing our own ACKs.
                    self._note_seen("hive.ack", str(message_id))
                    asyncio.create_task(
                        self._publisher.publish(
                            str(module_id), "hive.ack", env.to_dict()
                        )
                    )
                except Exception:
                    return

            self._local_ack_handler = _on_local_ack
            events.subscribe("hive.ack", _on_local_ack)

            self._running = True
            logger.info(f"Hive NATS bridge active: {self._url} ({self._subject})")
            return True

    async def handle_inbound_payload(self, payload: Dict[str, Any]) -> bool:
        """Handle an inbound hive payload.

        Returns True if accepted and emitted.
        """

        events = getattr(self._hub, "events", None)
        if events is None:
            return False

        normalized = normalize_comm_envelope(payload)
        if not validate_inbound_or_log(normalized, context="nats-hive-bridge"):
            return False
        if _should_ignore_self(normalized, self._instance_id):
            return False

        event_type, message_id = self._extract_event_type_and_message_id(normalized)
        if not event_type or not message_id:
            return False
        if self._note_seen(event_type, message_id):
            return False

        module_id = normalized.get("module_id")
        events.emit(
            event_type,
            normalized,
            source_component="nats-bridge",
            source_plugin=str(module_id) if module_id else None,
            trace_id=normalized.get("trace_id"),
            correlation_id=normalized.get("correlation_id"),
        )
        return True

    async def run(self) -> None:
        self._stop.clear()
        try:
            backoff = 1.0
            while not self._stop.is_set():
                if not self._running:
                    started = await self.start()
                    if not started:
                        await asyncio.sleep(min(10.0, backoff))
                        backoff = min(30.0, backoff * 2.0)
                        continue
                    backoff = 1.0
                else:
                    client = self._client
                    if client is not None:
                        is_closed = getattr(client, "is_closed", None)
                        closed_val = (
                            is_closed() if callable(is_closed) else bool(is_closed)
                        )
                        if is_closed is not None and closed_val:
                            await self.stop()
                            continue
                        is_connected = getattr(client, "is_connected", None)
                        connected_val = (
                            is_connected()
                            if callable(is_connected)
                            else bool(is_connected)
                        )
                        if is_connected is not None and not connected_val:
                            await self.stop()
                            continue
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
        events = getattr(self._hub, "events", None)
        if events is not None and self._local_ack_handler is not None:
            unsubscribe = getattr(events, "unsubscribe", None)
            if callable(unsubscribe):
                with contextlib.suppress(Exception):
                    unsubscribe("hive.ack", self._local_ack_handler)
        self._local_ack_handler = None
        async with self._lock:
            if self._client is not None:
                try:
                    await self._client.close()
                except Exception:
                    pass
            self._client = None
            self._sub = None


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
