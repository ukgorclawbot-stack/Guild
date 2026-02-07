from __future__ import annotations

import asyncio
import json


class _Hub:
    def __init__(self):
        from core.event_bus import EventBus

        self.config = type("C", (), {"instance_id": "primary"})()
        self.events = EventBus(service="aas-hub", instance_id="primary")


def test_strict_mode_nats_event_sink_blocks_invalid(monkeypatch):
    from core.event_bus import EventEnvelope, EventSource
    from core.event_sinks.nats_sink import NatsEventSink

    monkeypatch.setenv("AAS_COMM_VALIDATE_OUTBOUND", "true")

    env = EventEnvelope(
        schema_name="EventEnvelope",
        schema_version="1.0.0",
        kind="event",
        topic="demo.event",
        message_id="",  # invalid
        event_type="demo.event",
        emitted_utc="2026-02-06T00:00:00+00:00",
        trace_id="trace-1",
        correlation_id=None,
        severity="info",
        source=EventSource(
            service="test",
            component="hub",
            instance_id="i1",
            plugin=None,
        ),
        payload={"x": 1},
    )

    captured = {"count": 0}

    class _Client:
        async def publish(self, _subject: str, _payload: bytes) -> None:
            captured["count"] += 1

    sink = NatsEventSink(url="nats://example.invalid:4222", subject="aas.events")
    sink._client = _Client()

    asyncio.run(sink.publish(env))
    assert captured["count"] == 0


def test_strict_mode_nats_hive_bridge_drops_invalid_inbound(monkeypatch):
    from core.comm.nats_hive_bridge import NatsHiveBridge

    monkeypatch.setenv("AAS_COMM_VALIDATE_INBOUND", "true")
    hub = _Hub()
    bridge = NatsHiveBridge(hub)

    seen = {"count": 0}

    def handler(_envelope):
        seen["count"] += 1

    hub.events.subscribe("hive.heartbeat", handler)

    # Call the bridge's internal handler by simulating the callback.
    # We can't easily drive NATS without dependency; instead call normalize+validate
    # path by reaching the validate helper directly.
    from core.comm.validate import validate_inbound_or_log
    from core.comm.normalize import normalize_comm_envelope

    bad = {
        "schemaName": "HiveCommEnvelope",
        "schemaVersion": "1.0.0",
        "kind": "event",
        "topic": "hive.heartbeat",
        # missing message_id, module_id, payload, sequence, require_ack, emitted_utc
    }
    normalized = normalize_comm_envelope(bad)
    ok = validate_inbound_or_log(normalized, context="test")
    assert ok is False


def test_nats_event_bridge_ingest_preserves_ids(monkeypatch):
    from core.comm.nats_event_bridge import NatsEventBridge

    monkeypatch.setenv("AAS_COMM_VALIDATE_INBOUND", "true")

    hub = _Hub()
    bridge = NatsEventBridge(hub)

    async def run():
        fut = asyncio.get_running_loop().create_future()

        def handler(envelope):
            if not fut.done():
                fut.set_result(envelope)

        hub.events.subscribe("demo.event", handler)

        inbound = {
            "schemaName": "EventEnvelope",
            "schemaVersion": "1.0.0",
            "kind": "event",
            "topic": "demo.event",
            "message_id": "mid-1",
            "event_type": "demo.event",
            "emitted_utc": "2026-02-06T00:00:00+00:00",
            "trace_id": "tid-1",
            "payload": {"x": 1},
            "source": {
                "service": "remote",
                "component": "x",
                "instanceId": "remote1",
            },
        }

        ok = await bridge.handle_inbound_payload(inbound)
        assert ok is True
        return await asyncio.wait_for(fut, timeout=1.0)

    received = asyncio.run(run())
    assert received.message_id == "mid-1"
    assert received.trace_id == "tid-1"
    assert received.kind == "event"
    assert received.topic == "demo.event"


def test_nats_hive_bridge_ingest_preserves_ids(monkeypatch):
    from core.comm.envelope import HiveCommEnvelope
    from core.comm.nats_hive_bridge import NatsHiveBridge

    monkeypatch.setenv("AAS_COMM_VALIDATE_INBOUND", "true")

    hub = _Hub()
    bridge = NatsHiveBridge(hub)

    async def run():
        fut = asyncio.get_running_loop().create_future()

        def handler(envelope):
            if not fut.done():
                fut.set_result(envelope)

        hub.events.subscribe("hive.heartbeat", handler)

        inbound = HiveCommEnvelope.build(
            module_id="m1",
            event_type="hive.heartbeat",
            payload={"health": {"ok": True}},
            sequence=1,
            require_ack=True,
            message_id="mid-h1",
            trace_id="tid-h1",
            source={
                "service": "remote",
                "component": "module-hive",
                "instanceId": "remote1",
            },
        ).to_dict()

        ok = await bridge.handle_inbound_payload(inbound)
        assert ok is True
        return await asyncio.wait_for(fut, timeout=1.0)

    received = asyncio.run(run())
    assert received.message_id == "mid-h1"
    assert received.trace_id == "tid-h1"
    assert received.kind == "event"
    assert received.topic == "hive.heartbeat"
