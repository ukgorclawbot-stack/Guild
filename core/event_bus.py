from __future__ import annotations

"""Event bus utilities for publishing and broadcasting structured events."""

import asyncio
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Iterable, List, Optional
import uuid

from loguru import logger

from core.comm.normalize import normalize_comm_envelope


def _looks_like_envelope_dict(payload: Dict[str, Any]) -> bool:
    # Comm envelopes.
    if any(
        key in payload
        for key in (
            "schemaName",
            "schemaVersion",
            "eventType",
            "event_type",
            "topic",
            "traceId",
            "trace_id",
            "emittedUtc",
            "emitted_utc",
            "correlationId",
            "correlation_id",
        )
    ):
        return True

    # Agent gateway envelopes.
    if (
        "message_id" in payload
        and "timestamp" in payload
        and ("source" in payload or "from" in payload)
        and ("message_type" in payload or "type" in payload)
    ):
        return True
    return False


@dataclass(frozen=True)
class EventSource:
    """Identifies the source of an event emission."""

    service: str
    component: str
    instance_id: Optional[str] = None
    plugin: Optional[str] = None


@dataclass(frozen=True)
class EventEnvelope:
    """Structured event payload with trace and source metadata."""

    schema_name: str
    schema_version: str
    kind: str
    topic: str
    message_id: str
    event_type: str
    emitted_utc: str
    trace_id: str
    correlation_id: Optional[str]
    severity: str
    source: EventSource
    payload: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        # Provide both legacy (camelCase) and universal (snake_case) keys.
        return {
            "schemaName": self.schema_name,
            "schemaVersion": self.schema_version,
            "kind": self.kind,
            "topic": self.topic,
            "message_id": self.message_id,
            "event_type": self.event_type,
            "emitted_utc": self.emitted_utc,
            "trace_id": self.trace_id,
            "correlation_id": self.correlation_id,
            "eventType": self.event_type,
            "emittedUtc": self.emitted_utc,
            "traceId": self.trace_id,
            "correlationId": self.correlation_id,
            "severity": self.severity,
            "source": {
                "service": self.source.service,
                "component": self.source.component,
                "instanceId": self.source.instance_id,
                "plugin": self.source.plugin,
            },
            "payload": self.payload,
        }


class EventSink:
    """Base class for sinks that consume EventEnvelope payloads."""

    async def publish(self, envelope: EventEnvelope) -> None:
        raise NotImplementedError


class WebSocketEventSink(EventSink):
    """Event sink that broadcasts payloads to a WebSocket manager."""

    def __init__(self, ws_manager: Optional[Any] = None):
        self._ws_manager = ws_manager

    def set_ws_manager(self, ws_manager: Optional[Any]) -> None:
        self._ws_manager = ws_manager

    async def publish(self, envelope: EventEnvelope) -> None:
        if not self._ws_manager:
            return
        message = {
            "schemaName": envelope.schema_name,
            "schemaVersion": envelope.schema_version,
            "kind": envelope.kind,
            "topic": envelope.topic,
            "message_id": envelope.message_id,
            "plugin": envelope.source.plugin or envelope.source.component,
            "event_type": envelope.event_type,
            "data": envelope.payload,
            "timestamp": envelope.emitted_utc,
            "emitted_utc": envelope.emitted_utc,
            "trace_id": envelope.trace_id,
            "correlation_id": envelope.correlation_id,
        }
        await self._ws_manager.broadcast(message)


class EventBus:
    """In-process event bus with optional WebSocket and NATS fan-out."""

    def __init__(self, service: str = "aas-hub", instance_id: Optional[str] = None):
        self._service = service
        self._instance_id = instance_id
        self._subscribers: Dict[str, List[Callable[[EventEnvelope], Any]]] = {}
        self._sinks: List[EventSink] = []
        self._ws_sink: Optional[WebSocketEventSink] = None
        self._nats_sink: Optional[EventSink] = None

    def add_sink(self, sink: EventSink) -> None:
        self._sinks.append(sink)

    def set_ws_manager(self, ws_manager: Optional[Any]) -> None:
        if self._ws_sink is None:
            self._ws_sink = WebSocketEventSink(ws_manager)
            self.add_sink(self._ws_sink)
        else:
            self._ws_sink.set_ws_manager(ws_manager)

    def configure_nats(
        self, url: Optional[str] = None, subject: Optional[str] = None
    ) -> None:
        if self._nats_sink is not None:
            return
        nats_url = url or os.getenv("AAS_NATS_URL")
        if not nats_url:
            return
        nats_subject = subject or os.getenv("AAS_NATS_SUBJECT", "aas.events")
        try:
            from core.event_sinks.nats_sink import NatsEventSink
        except Exception as exc:
            logger.warning(f"NATS sink unavailable: {exc}")
            return
        self._nats_sink = NatsEventSink(nats_url, nats_subject)
        self.add_sink(self._nats_sink)

    def subscribe(
        self, event_type: str, handler: Callable[[EventEnvelope], Any]
    ) -> None:
        self._subscribers.setdefault(event_type, []).append(handler)

    def unsubscribe(
        self, event_type: str, handler: Callable[[EventEnvelope], Any]
    ) -> None:
        handlers = self._subscribers.get(event_type, [])
        if handler in handlers:
            handlers.remove(handler)

    async def publish(
        self,
        event_type: str,
        payload: Dict[str, Any],
        *,
        source_component: str = "hub",
        source_plugin: Optional[str] = None,
        severity: str = "info",
        trace_id: Optional[str] = None,
        correlation_id: Optional[str] = None,
    ) -> EventEnvelope:
        message_id: Optional[str] = None
        emitted_utc: Optional[str] = None
        inferred_trace_id: Optional[str] = None
        inferred_correlation_id: Optional[str] = None
        inferred_kind: Optional[str] = None
        inferred_topic: Optional[str] = None
        if isinstance(payload, dict) and _looks_like_envelope_dict(payload):
            normalized = normalize_comm_envelope(payload)
            inferred_kind = normalized.get("kind")
            inferred_topic = normalized.get("topic")
            # Only adopt message_id when caller provided one (or it's a declared envelope).
            if any(key in payload for key in ("schemaName", "message_id", "messageId")):
                message_id = str(normalized.get("message_id") or "") or None
            emitted_utc = str(normalized.get("emitted_utc") or "") or None
            inferred_trace_id = str(normalized.get("trace_id") or "") or None
            inferred_correlation_id = (
                str(normalized.get("correlation_id"))
                if normalized.get("correlation_id") is not None
                else None
            )

        if not message_id:
            message_id = str(uuid.uuid4())
        if not emitted_utc:
            emitted_utc = datetime.now(timezone.utc).isoformat()
        if trace_id is None:
            trace_id = inferred_trace_id
        if correlation_id is None:
            correlation_id = inferred_correlation_id

        envelope = EventEnvelope(
            schema_name="EventEnvelope",
            schema_version="1.0.0",
            kind=str(inferred_kind or "event"),
            topic=str(inferred_topic or event_type),
            message_id=message_id,
            event_type=event_type,
            emitted_utc=emitted_utc,
            trace_id=trace_id or str(uuid.uuid4()),
            correlation_id=correlation_id,
            severity=severity,
            source=EventSource(
                service=self._service,
                component=source_component,
                instance_id=self._instance_id,
                plugin=source_plugin,
            ),
            payload=payload,
        )

        logger.debug(f"Event {event_type} trace_id={envelope.trace_id}")
        await self._dispatch(envelope)
        return envelope

    def emit(
        self,
        event_type: str,
        payload: Dict[str, Any],
        *,
        source_component: str = "hub",
        source_plugin: Optional[str] = None,
        severity: str = "info",
        trace_id: Optional[str] = None,
        correlation_id: Optional[str] = None,
    ) -> None:
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            asyncio.run(
                self.publish(
                    event_type,
                    payload,
                    source_component=source_component,
                    source_plugin=source_plugin,
                    severity=severity,
                    trace_id=trace_id,
                    correlation_id=correlation_id,
                )
            )
            return

        loop.create_task(
            self.publish(
                event_type,
                payload,
                source_component=source_component,
                source_plugin=source_plugin,
                severity=severity,
                trace_id=trace_id,
                correlation_id=correlation_id,
            )
        )

    async def _dispatch(self, envelope: EventEnvelope) -> None:
        for handler in self._iter_handlers(envelope.event_type):
            try:
                result = handler(envelope)
                if asyncio.iscoroutine(result):
                    await result
            except Exception as exc:
                logger.warning(f"Event handler failed for {envelope.event_type}: {exc}")

        for sink in self._sinks:
            try:
                await sink.publish(envelope)
            except Exception as exc:
                logger.warning(f"Event sink failed for {envelope.event_type}: {exc}")

    def _iter_handlers(
        self, event_type: str
    ) -> Iterable[Callable[[EventEnvelope], Any]]:
        for handler in self._subscribers.get(event_type, []):
            yield handler
        for handler in self._subscribers.get("*", []):
            yield handler
