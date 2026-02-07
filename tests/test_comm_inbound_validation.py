from __future__ import annotations


def test_validate_inbound_or_log_accepts_event_envelope():
    from core.comm.validate import validate_inbound_or_log
    from core.event_bus import EventBus

    import asyncio

    bus = EventBus(service="test", instance_id="i1")
    env = asyncio.run(bus.publish("demo.event", {"x": 1}))

    assert validate_inbound_or_log(env.to_dict(), context="test") is True


def test_validate_envelope_rejects_missing_required_fields(monkeypatch):
    from core.comm.validate import validate_envelope

    bad = {"schemaName": "EventEnvelope", "schemaVersion": "1.0.0"}
    ok, err = validate_envelope(bad)
    assert ok is False
    assert err
