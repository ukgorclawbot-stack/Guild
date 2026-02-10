import importlib
import json
import os
import tempfile
import time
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


def test_local_agent_work_packet_status_runid_latest_filters_verify_delegations():
    with tempfile.TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)

        prev_token = os.environ.get("AAS_LOCAL_AGENT_TOKEN")
        prev_units = os.environ.get("AAS_LOCAL_AGENT_UNITS_DIR")
        prev_packets = os.environ.get("AAS_LOCAL_AGENT_WORK_PACKETS_DIR")
        prev_allow = os.environ.get("AAS_LOCAL_AGENT_ALLOW_SHELL")

        os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
        os.environ["AAS_LOCAL_AGENT_UNITS_DIR"] = str(root / "units")
        os.environ["AAS_LOCAL_AGENT_WORK_PACKETS_DIR"] = str(root / "packets")
        os.environ["AAS_LOCAL_AGENT_ALLOW_SHELL"] = "1"

        client = None
        unit_ids: list[str] = []
        try:
            import plugins.local_agent_host.server as server

            importlib.reload(server)
            app = server.create_app()
            client = TestClient(app)

            create = client.post(
                "/work/packet/create",
                json={"packetId": "test.status.latest", "title": "Status"},
            )
            assert create.status_code == 200

            v1 = client.post(
                "/work/packet/verify",
                json={
                    "packetId": "test.status.latest",
                    "commands": ["echo one"],
                    "timeoutSec": 10,
                },
            )
            assert v1.status_code == 200
            p1 = v1.json()
            dels1 = [
                d
                for d in (p1.get("delegations") or [])
                if (d.get("extensions") or {}).get("role") == "verify"
            ]
            assert dels1
            run1 = (dels1[-1].get("extensions") or {}).get("runId")
            assert isinstance(run1, str) and run1
            unit_ids.extend([d.get("ref") for d in dels1 if d.get("ref")])

            v2 = client.post(
                "/work/packet/verify",
                json={
                    "packetId": "test.status.latest",
                    "commands": ["echo two"],
                    "timeoutSec": 10,
                },
            )
            assert v2.status_code == 200
            p2 = v2.json()
            dels2 = [
                d
                for d in (p2.get("delegations") or [])
                if (d.get("extensions") or {}).get("role") == "verify"
            ]
            assert dels2
            run2 = (dels2[-1].get("extensions") or {}).get("runId")
            assert isinstance(run2, str) and run2 and run2 != run1
            unit_ids.extend([d.get("ref") for d in dels2 if d.get("ref")])

            time.sleep(0.2)
            st = client.get(
                "/work/packet/status/test.status.latest?role=verify&runId=latest"
            )
            assert st.status_code == 200
            payload = st.json()
            assert payload.get("schemaName") == "WorkPacketStatusResult"
            assert payload.get("role") == "verify"
            assert payload.get("runId") == run2
            schema = _load_schema("work-packet-status-result.v1.schema.json")
            _validate(schema, payload)

            items = payload.get("delegations") or []
            assert items
            assert all(
                (it.get("extensions") or {}).get("role") == "verify" for it in items
            )
            assert all(
                (it.get("extensions") or {}).get("runId") == run2 for it in items
            )
        finally:
            try:
                if client is not None:
                    deadline = time.time() + 3
                    for uid in unit_ids:
                        if not uid:
                            continue
                        while time.time() < deadline:
                            rst = client.get(f"/runtime/unit/status/{uid}")
                            if rst.status_code != 200:
                                break
                            state = (rst.json().get("state") or "").lower()
                            if state in {"exited", "stopped", "failed"}:
                                break
                            time.sleep(0.05)
                        try:
                            client.post("/runtime/unit/stop", json={"unitId": uid})
                        except Exception:
                            pass
                    time.sleep(0.2)
            except Exception:
                pass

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
            if prev_allow is None:
                os.environ.pop("AAS_LOCAL_AGENT_ALLOW_SHELL", None)
            else:
                os.environ["AAS_LOCAL_AGENT_ALLOW_SHELL"] = prev_allow
