from __future__ import annotations


def test_event_envelope_has_universal_fields():
    from core.event_bus import EventBus

    bus = EventBus(service="test", instance_id="i1")

    # Use publish (async) to get the envelope object.
    import asyncio

    envelope = asyncio.run(bus.publish("demo.event", {"x": 1}))
    payload = envelope.to_dict()

    # Universal keys
    assert payload["kind"] == "event"
    assert payload["topic"] == "demo.event"
    assert payload["message_id"]
    assert payload["emitted_utc"]
    assert payload["trace_id"]
    assert payload["payload"] == {"x": 1}

    # Legacy keys still present
    assert payload["schemaName"] == "EventEnvelope"
    assert payload["eventType"] == "demo.event"
    assert payload["emittedUtc"]
    assert payload["traceId"]
