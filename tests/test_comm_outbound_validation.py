from __future__ import annotations

import asyncio
import json


def test_outbound_validation_blocks_invalid_nats_publisher(monkeypatch):
    from core.comm.nats_publisher import NatsPublisher

    monkeypatch.setenv("AAS_COMM_VALIDATE_OUTBOUND", "true")

    publisher = NatsPublisher(
        url="nats://example.invalid:4222", subject_prefix="aas.hive"
    )
    publisher._lib_available = True
    publisher._url = "nats://example.invalid:4222"

    called = {"count": 0}

    class _Client:
        async def publish(self, _subject: str, _payload: bytes) -> None:
            called["count"] += 1

    async def _ensure() -> bool:
        publisher._client = _Client()
        return True

    publisher._ensure_client = _ensure  # type: ignore[assignment]

    bad = {"schemaName": "EventEnvelope", "schemaVersion": "1.0.0"}
    ok = asyncio.run(publisher.try_publish("m1", "demo.event", bad))
    assert ok is False
    assert called["count"] == 0


def test_outbound_validation_blocks_invalid_agent_bus(monkeypatch):
    from core.agent_gateway import AgentGateway

    monkeypatch.setenv("AAS_COMM_VALIDATE_OUTBOUND", "true")

    class _Config:
        agent_gateway_enabled = True
        agent_gateway_auto_checkin = False
        agent_queue_limit = 200
        agent_bus_url = "nats://example.invalid:4222"
        agent_bus_subject = "aas.agents"
        agent_bus_token = None

        agent_http_enabled = False
        agent_ws_enabled = False
        agent_file_enabled = False
        agent_git_enabled = False
        agent_bus_enabled = True
        agent_plugin_enabled = False

    class _Hub:
        def __init__(self):
            from core.event_bus import EventBus

            self.events = EventBus(service="test", instance_id="i1")
            self.config = _Config()
            self.collaboration = type("C", (), {"check_in": lambda *_a, **_k: "s"})()

    hub = _Hub()
    gateway = AgentGateway(hub=hub, config=hub.config)

    captured = {"count": 0}

    class _BusClient:
        async def publish(self, _subject: str, _payload: bytes) -> None:
            captured["count"] += 1

    gateway._bus_client = _BusClient()

    async def ensure_ok():
        return True

    gateway._ensure_bus_client = ensure_ok  # type: ignore[assignment]

    # Force bus publish to validate an invalid envelope.
    gateway._normalize_inbound_agent_data = lambda *_a, **_k: {  # type: ignore[assignment]
        "schemaName": "AgentEnvelope",
        "schemaVersion": "1.0.0",
        "kind": "agent",
    }

    async def run():
        await gateway.send_to_agent("agent1", payload={"x": 1}, transports=["bus"])

    asyncio.run(run())
    assert captured["count"] == 0
