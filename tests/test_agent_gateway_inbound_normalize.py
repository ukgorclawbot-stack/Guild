from __future__ import annotations

import asyncio


class _Config:
    agent_gateway_enabled = True
    agent_gateway_auto_checkin = False
    agent_queue_limit = 200


class _Collab:
    def heartbeat(self, _session_id: str) -> None:
        return None

    def check_in(self, *_args, **_kwargs):
        return "s1"


class _Hub:
    def __init__(self):
        from core.event_bus import EventBus

        self.events = EventBus(service="test", instance_id="i1")
        self.config = _Config()
        self.collaboration = _Collab()


def test_agent_gateway_wraps_comm_envelope_and_preserves_timestamp_and_id():
    from core.agent_gateway import AgentGateway

    hub = _Hub()
    gateway = AgentGateway(hub=hub, config=hub.config)

    comm = {
        "schemaName": "EventEnvelope",
        "schemaVersion": "1.0.0",
        "eventType": "demo.event",
        "emittedUtc": "2026-02-06T00:00:00+00:00",
        "traceId": "trace-inner",
        "payload": {"x": 1},
        "source": {"service": "s", "component": "c"},
    }

    async def run():
        env = await gateway.receive_from_agent(
            comm, transport="file", agent_id="agent1"
        )
        return env

    env = asyncio.run(run())
    assert env.message_id == "trace-inner"
    assert env.timestamp == "2026-02-06T00:00:00+00:00"
    assert env.payload.get("trace_id") == "trace-inner"
