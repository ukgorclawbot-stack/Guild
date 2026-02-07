from __future__ import annotations


def test_normalize_legacy_event_envelope_adds_universal_keys():
    from core.comm.normalize import normalize_comm_envelope

    raw = {
        "schemaName": "EventEnvelope",
        "schemaVersion": "1.0.0",
        "eventType": "demo.event",
        "emittedUtc": "2026-02-06T00:00:00+00:00",
        "traceId": "t1",
        "payload": {"x": 1},
        "source": {"service": "s", "component": "c"},
    }

    normalized = normalize_comm_envelope(raw)
    assert normalized["kind"] == "event"
    assert normalized["topic"] == "demo.event"
    assert normalized["event_type"] == "demo.event"
    assert normalized["message_id"]
    assert normalized["trace_id"] == "t1"
    assert normalized["emitted_utc"] == "2026-02-06T00:00:00+00:00"
    assert normalized["payload"] == {"x": 1}
    assert normalized["eventType"] == "demo.event"
    assert normalized["traceId"] == "t1"


def test_normalize_hive_envelope_preserves_ack_fields():
    from core.comm.envelope import HiveCommEnvelope
    from core.comm.normalize import normalize_comm_envelope

    env = HiveCommEnvelope.build(
        module_id="m1",
        event_type="hive.heartbeat",
        payload={"health": {"ok": True}},
        sequence=5,
        require_ack=True,
        message_id="mid",
        trace_id="tid",
    )
    raw = env.to_dict()
    normalized = normalize_comm_envelope(raw)
    assert normalized["module_id"] == "m1"
    assert normalized["require_ack"] is True
    assert normalized["sequence"] == 5
    assert normalized["message_id"] == "mid"
    assert normalized["trace_id"] == "tid"
    assert normalized["topic"] == "hive.heartbeat"
