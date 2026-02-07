from __future__ import annotations

import asyncio
import json


class _Config:
    agent_gateway_enabled = True
    agent_gateway_auto_checkin = False
    agent_queue_limit = 200

    agent_http_enabled = False
    agent_ws_enabled = False
    agent_file_enabled = False
    agent_git_enabled = False
    agent_bus_enabled = True
    agent_plugin_enabled = False

    agent_bus_url = "nats://example.invalid:4222"
    agent_bus_subject = "aas.agents"
    agent_bus_token = None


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


def test_agent_bus_outbound_normalizes_comm_payload():
    from core.agent_gateway import AgentGateway

    hub = _Hub()
    gateway = AgentGateway(hub=hub, config=hub.config)

    captured = {}

    class _BusClient:
        async def publish(self, subject: str, payload: bytes) -> None:
            captured["subject"] = subject
            captured["payload"] = json.loads(payload.decode("utf-8"))

    gateway._bus_client = _BusClient()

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
        await gateway.send_to_agent(
            "agent1",
            payload=comm,
            transports=["bus"],
        )

    asyncio.run(run())

    assert captured["subject"] == "aas.agents"
    outer = captured["payload"]
    assert outer["transport"] == "bus"
    assert outer["metadata"]["egress_transport"] == "bus"
    inner = outer["payload"]
    assert inner["kind"] == "event"
    assert inner["topic"] == "demo.event"
    assert inner["trace_id"] == "trace-inner"
    assert inner["payload"] == {"x": 1}
