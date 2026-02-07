from __future__ import annotations


def test_nats_hive_bridge_ignore_self_instance_id():
    from core.comm.nats_hive_bridge import _should_ignore_self

    normalized = {
        "schemaName": "HiveCommEnvelope",
        "schemaVersion": "1.0.0",
        "kind": "event",
        "topic": "hive.heartbeat",
        "message_id": "mid",
        "module_id": "m1",
        "event_type": "hive.heartbeat",
        "payload": {"health": {"ok": True}},
        "sequence": 1,
        "require_ack": True,
        "emitted_utc": "2026-02-06T00:00:00+00:00",
        "trace_id": "tid",
        "source": {
            "service": "aas-hub",
            "component": "module-hive",
            "instanceId": "primary",
        },
    }

    assert _should_ignore_self(normalized, "primary") is True
    assert _should_ignore_self(normalized, "other") is False
