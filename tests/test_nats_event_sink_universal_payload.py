from __future__ import annotations


def test_nats_event_sink_payload_includes_universal_keys():
    import asyncio
    import json

    from core.event_bus import EventBus
    from core.event_sinks.nats_sink import NatsEventSink

    bus = EventBus(service="test", instance_id="i1")
    envelope = asyncio.run(bus.publish("demo.event", {"x": 1}))

    captured = {}

    class _Client:
        async def publish(self, subject: str, payload: bytes) -> None:
            captured["subject"] = subject
            captured["payload"] = payload

    sink = NatsEventSink(url="nats://example.invalid:4222", subject="aas.events")
    # Avoid real network / nats-py dependency.
    sink._client = _Client()

    asyncio.run(sink.publish(envelope))

    body = json.loads(captured["payload"].decode("utf-8"))
    assert body["kind"] == "event"
    assert body["topic"] == "demo.event"
    assert body["message_id"]
    assert body["trace_id"]
    assert body["emitted_utc"]
    assert body["payload"] == {"x": 1}

    # Legacy keys still present.
    assert body["eventType"] == "demo.event"
    assert body["traceId"]
