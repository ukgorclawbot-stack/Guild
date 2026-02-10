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


def test_local_agent_work_packet_logs_validates_against_schema():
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
        unit_id = None
        try:
            import plugins.local_agent_host.server as server

            importlib.reload(server)
            app = server.create_app()
            client = TestClient(app)

            create = client.post(
                "/work/packet/create",
                json={"packetId": "test.logs", "title": "Logs"},
            )
            assert create.status_code == 200

            # Delegate a short-lived unit so log files exist.
            unit_id = "wp.test.logs.1"
            dr = client.post(
                "/work/packet/delegate/runtime",
                json={
                    "packetId": "test.logs",
                    "spec": {
                        "unitId": unit_id,
                        "command": "cmd" if os.name == "nt" else "bash",
                        "args": ["/c", "echo ok"]
                        if os.name == "nt"
                        else ["-lc", "echo ok"],
                        "cwd": None,
                        "env": {},
                        "killTree": True,
                        "jobObject": True,
                    },
                    "timeoutSec": 10,
                    "captureLogs": True,
                    "dryRun": False,
                    "delegationExtensions": {"role": "task"},
                },
            )
            assert dr.status_code == 200

            # Allow a moment for log capture to flush.
            time.sleep(0.2)
            resp = client.get(
                "/work/packet/logs/test.logs?role=task&which=both&max_bytes=8000"
            )
            assert resp.status_code == 200
            payload = resp.json()
            assert payload.get("schemaName") == "WorkPacketLogsResult"
            schema = _load_schema("work-packet-logs-result.v1.schema.json")
            _validate(schema, payload)
        finally:
            try:
                if client is not None and unit_id:
                    deadline = time.time() + 3
                    while time.time() < deadline:
                        st = client.get(f"/runtime/unit/status/{unit_id}")
                        if st.status_code != 200:
                            break
                        state = (st.json().get("state") or "").lower()
                        if state in {"exited", "stopped", "failed"}:
                            break
                        time.sleep(0.05)
                    try:
                        client.post("/runtime/unit/stop", json={"unitId": unit_id})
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
