from __future__ import annotations

import asyncio


def test_event_bus_adopts_kind_and_topic_from_agent_envelope_payload():
    from core.agent_gateway import AgentEnvelope
    from core.event_bus import EventBus

    agent = AgentEnvelope(
        message_id="mid",
        timestamp="2026-02-06T00:00:00+00:00",
        source="agent1",
        target=None,
        transport="http",
        message_type="status",
        payload={"x": 1},
        metadata={"trace_id": "trace-1"},
    )

    bus = EventBus(service="test", instance_id="i1")
    envelope = asyncio.run(bus.publish("agent.message", agent.to_dict()))

    assert envelope.kind == "agent"
    assert envelope.topic == "agent.status"
    assert envelope.message_id == "mid"
    assert envelope.trace_id == "trace-1"
