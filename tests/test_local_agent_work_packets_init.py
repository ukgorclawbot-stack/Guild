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


def test_local_agent_work_packet_init_preset_fast_sets_verify_commands():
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

            resp = client.post(
                "/work/packet/init",
                json={
                    "packetId": "test.init",
                    "title": "Init",
                    "preset": "fast",
                },
            )
            assert resp.status_code == 200
            packet = resp.json()
            assert packet.get("schemaName") == "WorkPacket"
            assert packet.get("packetId") == "test.init"
            verify = packet.get("verifyCommands") or []
            assert verify
            assert any("validate-contracts.ps1" in v for v in verify) or os.name != "nt"

            ext = packet.get("extensions") or {}
            assert ext.get("initPreset") == "fast"
            assert ext.get("initVerifySource") == "preset"
            assert isinstance(ext.get("initPresetVerifyCommandsSha256"), str)

            schema = _load_schema("work-packet.v1.schema.json")
            _validate(schema, packet)

            resp2 = client.post(
                "/work/packet/init",
                json={
                    "packetId": "test.init2",
                    "title": "Init2",
                    "preset": "fast",
                    "verifyCommands": ["echo ok"],
                },
            )
            assert resp2.status_code == 200
            packet2 = resp2.json()
            ext2 = packet2.get("extensions") or {}
            assert ext2.get("initPreset") == "fast"
            assert ext2.get("initVerifySource") == "explicit"
            assert "initPresetVerifyCommandsSha256" not in ext2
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
