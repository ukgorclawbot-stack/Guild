from __future__ import annotations

import json
from pathlib import Path

import pytest


def _load_schema(name: str) -> dict:
    root = Path(__file__).resolve().parent.parent
    path = root / "contracts" / "schema" / name
    return json.loads(path.read_text(encoding="utf-8"))


def _validate(schema: dict, instance: dict) -> None:
    import jsonschema

    validator = jsonschema.Draft7Validator(schema)
    errors = sorted(validator.iter_errors(instance), key=lambda e: e.path)
    if errors:
        msg = "\n".join([f"{list(e.path)}: {e.message}" for e in errors[:10]])
        raise AssertionError(msg)


def test_contract_schemas_exist():
    # Basic smoke: schema files load.
    for name in (
        "aas-comm-envelope.v1.schema.json",
        "hive-comm-envelope.v1.schema.json",
        "event-envelope.v1.schema.json",
        "agent-envelope.v1.schema.json",
    ):
        schema = _load_schema(name)
        assert schema.get("$schema")


def test_event_envelope_validates_against_schema():
    from core.event_bus import EventBus

    bus = EventBus(service="test", instance_id="i1")
    import asyncio

    envelope = asyncio.run(bus.publish("demo.event", {"x": 1}))
    schema = _load_schema("event-envelope.v1.schema.json")
    _validate(schema, envelope.to_dict())


def test_agent_envelope_validates_against_schema():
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
    schema = _load_schema("agent-envelope.v1.schema.json")
    _validate(schema, env.to_dict())


def test_hive_comm_envelope_validates_against_schema():
    from core.comm.envelope import HiveCommEnvelope

    env = HiveCommEnvelope.build(
        module_id="m1",
        event_type="hive.heartbeat",
        payload={"health": {"ok": True}},
        sequence=1,
        require_ack=True,
        message_id="mid",
        trace_id="tid",
    )
    schema = _load_schema("hive-comm-envelope.v1.schema.json")
    _validate(schema, env.to_dict())
