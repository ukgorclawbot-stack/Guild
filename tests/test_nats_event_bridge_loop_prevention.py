from __future__ import annotations

import asyncio


def test_nats_sink_skips_events_bridge_component():
    from core.event_bus import EventBus
    from core.event_sinks.nats_sink import NatsEventSink

    bus = EventBus(service="test", instance_id="i1")
    import asyncio as _asyncio

    envelope = _asyncio.run(
        bus.publish(
            "demo.event",
            {"x": 1},
            source_component="nats-events-bridge",
        )
    )

    captured = {"count": 0}

    class _Client:
        async def publish(self, _subject: str, _payload: bytes) -> None:
            captured["count"] += 1

    sink = NatsEventSink(url="nats://example.invalid:4222", subject="aas.events")
    sink._client = _Client()
    asyncio.run(sink.publish(envelope))
    assert captured["count"] == 0
