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


def test_agent_gateway_preserves_message_id_in_event_bus_envelope():
    from core.agent_gateway import AgentGateway

    hub = _Hub()
    gateway = AgentGateway(hub=hub, config=hub.config)

    seen = {}

    def handler(envelope):
        seen["message_id"] = envelope.message_id

    hub.events.subscribe("agent.message", handler)

    async def run():
        await gateway.receive_from_agent(
            {
                "message_id": "agent-mid-1",
                "timestamp": "2026-02-06T00:00:00+00:00",
                "source": "agent1",
                "message_type": "message",
                "payload": {"x": 1},
            },
            transport="http",
            agent_id="agent1",
        )
        # Let emit task run.
        await asyncio.sleep(0)

    asyncio.run(run())
    assert seen.get("message_id") == "agent-mid-1"


def test_agent_gateway_uses_inner_envelope_trace_id():
    from core.agent_gateway import AgentGateway

    hub = _Hub()
    gateway = AgentGateway(hub=hub, config=hub.config)

    seen = {}

    def handler(envelope):
        seen["trace_id"] = envelope.trace_id

    hub.events.subscribe("agent.message", handler)

    async def run():
        await gateway.receive_from_agent(
            {
                "message_id": "agent-mid-2",
                "timestamp": "2026-02-06T00:00:00+00:00",
                "source": "agent2",
                "message_type": "message",
                "payload": {
                    "schemaName": "EventEnvelope",
                    "schemaVersion": "1.0.0",
                    "eventType": "demo.event",
                    "emittedUtc": "2026-02-06T00:00:00+00:00",
                    "traceId": "trace-inner",
                    "payload": {"y": 2},
                },
            },
            transport="http",
            agent_id="agent2",
        )
        await asyncio.sleep(0)

    asyncio.run(run())
    assert seen.get("trace_id") == "trace-inner"
