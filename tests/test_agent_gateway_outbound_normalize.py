from __future__ import annotations

import asyncio
import json
from pathlib import Path


class _Config:
    agent_gateway_enabled = True
    agent_gateway_auto_checkin = False
    agent_queue_limit = 200

    agent_http_enabled = False
    agent_ws_enabled = True
    agent_file_enabled = True
    agent_git_enabled = False
    agent_bus_enabled = False
    agent_plugin_enabled = False

    agent_mailbox_root = ""
    agent_git_mailbox_root = ""
    agent_poll_interval = 1


class _Collab:
    def heartbeat(self, _session_id: str) -> None:
        return None

    def check_in(self, *_args, **_kwargs):
        return "s1"


class _Hub:
    def __init__(self, mailbox_root: str):
        from core.event_bus import EventBus

        self.events = EventBus(service="test", instance_id="i1")
        self.config = _Config()
        self.config.agent_mailbox_root = mailbox_root
        self.collaboration = _Collab()


def test_agent_gateway_ws_outbound_normalizes_comm_payload(tmp_path: Path):
    from core.agent_gateway import AgentGateway

    hub = _Hub(mailbox_root=str(tmp_path))
    gateway = AgentGateway(hub=hub, config=hub.config)

    class _WS:
        def __init__(self) -> None:
            self.sent = []

        async def send_text(self, text: str) -> None:
            self.sent.append(json.loads(text))

    state = gateway._get_state("agent1")
    ws = _WS()
    state.ws = ws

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
        await gateway.send_to_agent("agent1", payload=comm, transports=["ws"])
        await asyncio.sleep(0)

    asyncio.run(run())
    assert ws.sent
    outer = ws.sent[-1]
    assert outer["transport"] == "ws"
    assert outer["metadata"]["egress_transport"] == "ws"
    inner = outer["payload"]
    assert inner["kind"] == "event"
    assert inner["topic"] == "demo.event"
    assert inner["trace_id"] == "trace-inner"


def test_agent_gateway_file_outbound_normalizes_comm_payload(tmp_path: Path):
    from core.agent_gateway import AgentGateway

    hub = _Hub(mailbox_root=str(tmp_path))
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
        await gateway.send_to_agent("agent1", payload=comm, transports=["file"])

    asyncio.run(run())

    inbox = tmp_path / "agent1" / "inbox"
    files = list(inbox.glob("*.json"))
    assert files
    raw = json.loads(files[0].read_text(encoding="utf-8"))
    assert raw["transport"] == "file"
    assert raw["metadata"]["egress_transport"] == "file"
    inner = raw["payload"]
    assert inner["kind"] == "event"
    assert inner["topic"] == "demo.event"
    assert inner["trace_id"] == "trace-inner"
