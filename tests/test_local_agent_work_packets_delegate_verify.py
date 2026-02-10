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


def test_local_agent_work_packet_delegate_runtime_and_verify():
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

        unit_id = "wp.test.delegate.1"
        verify_units: list[str] = []
        client = None

        try:
            import plugins.local_agent_host.server as server

            importlib.reload(server)
            app = server.create_app()
            client = TestClient(app)

            create = client.post(
                "/work/packet/create",
                json={"packetId": "test.delegate", "title": "Delegate"},
            )
            assert create.status_code == 200

            delegate = client.post(
                "/work/packet/delegate/runtime",
                json={
                    "packetId": "test.delegate",
                    "spec": {
                        "unitId": unit_id,
                        "command": "cmd" if os.name == "nt" else "bash",
                        "args": ["/c", "echo hi"]
                        if os.name == "nt"
                        else ["-lc", "echo hi"],
                        "cwd": None,
                        "env": {},
                        "killTree": True,
                        "jobObject": True,
                    },
                    "captureLogs": True,
                    "timeoutSec": 10,
                    "delegationExtensions": {"role": "delegate"},
                    "note": "delegated",
                },
            )
            assert delegate.status_code == 200
            packet = delegate.json()
            delegations = packet.get("delegations") or []
            assert any(d.get("ref") == unit_id for d in delegations)

            st = client.get(f"/runtime/unit/status/{unit_id}")
            assert st.status_code == 200

            verify = client.post(
                "/work/packet/verify",
                json={
                    "packetId": "test.delegate",
                    "commands": [
                        "echo verify" if os.name == "nt" else "echo verify",
                    ],
                    "timeoutSec": 10,
                },
            )
            assert verify.status_code == 200
            packet2 = verify.json()
            delegations2 = packet2.get("delegations") or []
            verify_units = [
                d.get("ref")
                for d in delegations2
                if (d.get("extensions") or {}).get("role") == "verify"
            ]
            assert verify_units

            # Give the verify unit a moment to emit logs.
            time.sleep(0.2)
            logs = client.get(
                f"/runtime/unit/logs/{verify_units[-1]}?which=stdout&max_bytes=8000"
            )
            assert logs.status_code in {200, 404}

            status = client.get("/work/packet/status/test.delegate")
            assert status.status_code == 200
            status_payload = status.json()
            assert status_payload.get("schemaName") == "WorkPacketStatusResult"
            ds = status_payload.get("delegations") or []
            assert any(item.get("ref") == unit_id for item in ds)

            schema = _load_schema("work-packet-status-result.v1.schema.json")
            _validate(schema, status_payload)

            status_v = client.get("/work/packet/status/test.delegate?role=verify")
            assert status_v.status_code == 200
            payload_v = status_v.json()
            ds_v = payload_v.get("delegations") or []
            assert ds_v
            assert all(
                (d.get("extensions") or {}).get("role") == "verify" for d in ds_v
            )

            status_latest = client.get(
                "/work/packet/status/test.delegate?role=verify&runId=latest"
            )
            assert status_latest.status_code == 200
            payload_latest = status_latest.json()
            ds_latest = payload_latest.get("delegations") or []
            assert ds_latest

            logs_v = client.get(
                "/work/packet/logs/test.delegate?role=verify&which=stdout&max_bytes=8000"
            )
            assert logs_v.status_code == 200
            lp = logs_v.json()
            assert lp.get("schemaName") == "WorkPacketLogsResult"
            items = lp.get("items") or []
            assert items
            assert all(isinstance(it.get("stdout"), str) for it in items)

        finally:
            try:
                if client is not None:
                    deadline = time.time() + 3
                    for uid in [unit_id, *verify_units]:
                        if not uid:
                            continue
                        while time.time() < deadline:
                            st = client.get(f"/runtime/unit/status/{uid}")
                            if st.status_code != 200:
                                break
                            state = (st.json().get("state") or "").lower()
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


def test_local_agent_work_packet_delegate_verify_uses_packet_verify_commands():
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
        delegated_ids: list[str] = []

        def _wait_and_stop(uid: str) -> None:
            if client is None:
                return
            deadline = time.time() + 3
            while time.time() < deadline:
                st = client.get(f"/runtime/unit/status/{uid}")
                if st.status_code != 200:
                    return
                state = (st.json().get("state") or "").lower()
                if state in {"exited", "stopped", "failed"}:
                    break
                time.sleep(0.05)
            try:
                client.post("/runtime/unit/stop", json={"unitId": uid})
            except Exception:
                pass

        try:
            import plugins.local_agent_host.server as server

            importlib.reload(server)
            app = server.create_app()
            client = TestClient(app)

            create = client.post(
                "/work/packet/create",
                json={
                    "packetId": "test.dv",
                    "title": "DV",
                    "verifyCommands": ["echo verify"],
                },
            )
            assert create.status_code == 200

            dv = client.post(
                "/work/packet/delegate/verify",
                json={"packetId": "test.dv", "timeoutSec": 10},
            )
            assert dv.status_code == 200
            packet = dv.json()
            delegations = packet.get("delegations") or []
            assert any(
                (d.get("extensions") or {}).get("role") == "verify" for d in delegations
            )
            delegated_ids = [
                d.get("ref")
                for d in delegations
                if (d.get("extensions") or {}).get("role") == "verify"
            ]
        finally:
            try:
                if client is not None:
                    for uid in delegated_ids:
                        if uid:
                            _wait_and_stop(uid)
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
