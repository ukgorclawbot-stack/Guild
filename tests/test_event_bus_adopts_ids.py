from __future__ import annotations

import asyncio


def test_event_bus_adopts_hive_message_id_and_trace_id():
    from core.comm.envelope import HiveCommEnvelope
    from core.event_bus import EventBus

    hive = HiveCommEnvelope.build(
        module_id="m1",
        event_type="hive.heartbeat",
        payload={"health": {"ok": True}},
        sequence=1,
        require_ack=True,
        message_id="mid-1",
        trace_id="tid-1",
    ).to_dict()

    bus = EventBus(service="test", instance_id="i1")
    envelope = asyncio.run(bus.publish("hive.heartbeat", hive))
    assert envelope.message_id == "mid-1"
    assert envelope.trace_id == "tid-1"


def test_event_bus_does_not_adopt_random_domain_message_id():
    from core.event_bus import EventBus

    payload = {"message_id": "domain-mid", "x": 1}
    bus = EventBus(service="test", instance_id="i1")
    envelope = asyncio.run(bus.publish("demo.event", payload))
    assert envelope.message_id != "domain-mid"
