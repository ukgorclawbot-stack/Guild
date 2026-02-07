from __future__ import annotations


def test_agent_envelope_to_dict_has_universal_keys():
    from core.agent_gateway import AgentEnvelope

    env = AgentEnvelope(
        message_id="mid",
        timestamp="2026-02-06T00:00:00+00:00",
        source="agent1",
        target=None,
        transport="http",
        message_type="message",
        payload={"x": 1},
        metadata={},
    )

    data = env.to_dict()
    assert data["schemaName"] == "AgentEnvelope"
    assert data["kind"] == "agent"
    assert data["topic"] == "agent.message"
    assert data["message_id"] == "mid"
    assert data["emitted_utc"] == "2026-02-06T00:00:00+00:00"
    assert data["trace_id"] == "mid"
