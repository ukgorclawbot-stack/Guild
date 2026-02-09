import importlib
import json
import os
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient


def _load_schema(name: str) -> dict:
    root = Path(__file__).resolve().parents[1]
    path = root / "contracts" / "schema" / name
    return json.loads(path.read_text(encoding="utf-8"))


def _schema_store() -> dict:
    root = Path(__file__).resolve().parents[1]
    schema_dir = root / "contracts" / "schema"

    schemas: dict[str, dict] = {}
    for p in schema_dir.glob("*.schema.json"):
        try:
            schemas[p.name] = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue

    store: dict[str, dict] = {}
    for filename, schema in schemas.items():
        store[str(schema_dir / filename)] = schema
        store[(schema_dir / filename).as_uri()] = schema
        sid = schema.get("$id")
        if isinstance(sid, str) and sid.strip():
            store[sid.strip()] = schema

    for schema in schemas.values():
        sid = schema.get("$id")
        if not isinstance(sid, str) or not sid.strip():
            continue
        base_dir = sid.strip().rsplit("/", 1)[0] + "/"
        for filename, target in schemas.items():
            store[base_dir + filename] = target

    return store


def _validate(schema: dict, instance: dict) -> None:
    import jsonschema
    from jsonschema import validators

    Validator = validators.validator_for(schema)
    Validator.check_schema(schema)
    resolver = jsonschema.RefResolver.from_schema(schema, store=_schema_store())
    Validator(schema, resolver=resolver).validate(instance)


def test_local_agent_work_packet_create_get_list_and_note():
    with tempfile.TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)

        prev_token = os.environ.get("AAS_LOCAL_AGENT_TOKEN")
        prev_units = os.environ.get("AAS_LOCAL_AGENT_UNITS_DIR")
        prev_packets = os.environ.get("AAS_LOCAL_AGENT_WORK_PACKETS_DIR")

        os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
        os.environ["AAS_LOCAL_AGENT_UNITS_DIR"] = str(root / "units")
        os.environ["AAS_LOCAL_AGENT_WORK_PACKETS_DIR"] = str(root / "packets")

        try:
            import plugins.local_agent_host.server as server

            importlib.reload(server)
            app = server.create_app()
            client = TestClient(app)

            create = client.post(
                "/work/packet/create",
                json={
                    "packetId": "test.packet",
                    "title": "Test Packet",
                    "goal": "Validate packet plumbing",
                    "constraints": ["micro-batches"],
                    "verifyCommands": ["pytest -q"],
                },
            )
            assert create.status_code == 200
            packet = create.json()
            assert packet.get("schemaName") == "WorkPacket"
            assert packet.get("packetId") == "test.packet"
            assert isinstance(packet.get("notes"), list)

            get = client.get("/work/packet/get/test.packet")
            assert get.status_code == 200
            packet2 = get.json()
            assert packet2.get("packetId") == "test.packet"

            note = client.post(
                "/work/packet/note",
                json={"packetId": "test.packet", "author": "test", "text": "hello"},
            )
            assert note.status_code == 200
            packet3 = note.json()
            notes = packet3.get("notes") or []
            assert any(n.get("text") == "hello" for n in notes)

            state = client.post(
                "/work/packet/state",
                json={
                    "packetId": "test.packet",
                    "state": "in_progress",
                    "author": "test",
                    "note": "starting",
                },
            )
            assert state.status_code == 200
            packet4 = state.json()
            assert packet4.get("state") == "in_progress"
            notes2 = packet4.get("notes") or []
            assert any(n.get("text") == "starting" for n in notes2)

            adv = client.post(
                "/work/packet/advance",
                json={
                    "packetId": "test.packet",
                    "phase": "research",
                    "author": "test",
                    "text": "checked schemas",
                },
            )
            assert adv.status_code == 200
            packet5 = adv.json()
            notes3 = packet5.get("notes") or []
            assert any(
                (n.get("text") or "").startswith("[phase:research]") for n in notes3
            )

            lst = client.get("/work/packet/list")
            assert lst.status_code == 200
            payload = lst.json()
            assert payload.get("schemaName") == "WorkPacketListResult"
            items = payload.get("items") or []
            assert any(it.get("packetId") == "test.packet" for it in items)

            schema = _load_schema("work-packet-list-result.v1.schema.json")
            _validate(schema, payload)
        finally:
            if prev_token is None:
                os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
            else:
                os.environ["AAS_LOCAL_AGENT_TOKEN"] = prev_token
            if prev_units is None:
                os.environ.pop("AAS_LOCAL_AGENT_UNITS_DIR", None)
            else:
                os.environ["AAS_LOCAL_AGENT_UNITS_DIR"] = prev_units
            if prev_packets is None:
                os.environ.pop("AAS_LOCAL_AGENT_WORK_PACKETS_DIR", None)
            else:
                os.environ["AAS_LOCAL_AGENT_WORK_PACKETS_DIR"] = prev_packets
