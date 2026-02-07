from __future__ import annotations


def test_nats_event_bridge_ignores_self_instance_id():
    from core.comm.nats_event_bridge import _should_ignore_self

    normalized = {
        "schemaName": "EventEnvelope",
        "schemaVersion": "1.0.0",
        "kind": "event",
        "topic": "demo.event",
        "message_id": "mid",
        "emitted_utc": "2026-02-06T00:00:00+00:00",
        "trace_id": "tid",
        "payload": {"x": 1},
        "source": {"service": "aas-hub", "component": "hub", "instanceId": "primary"},
    }
    assert _should_ignore_self(normalized, "primary") is True
    assert _should_ignore_self(normalized, "other") is False
