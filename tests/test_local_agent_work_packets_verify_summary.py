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


def test_local_agent_work_packet_verify_summary_validates_and_reports_overall():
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
                json={"packetId": "test.sum", "title": "Summary"},
            )
            assert create.status_code == 200

            v = client.post(
                "/work/packet/verify",
                json={
                    "packetId": "test.sum",
                    "commands": ["echo ok"],
                    "timeoutSec": 10,
                },
            )
            assert v.status_code == 200
            packet = v.json()
            dels = [
                d
                for d in (packet.get("delegations") or [])
                if (d.get("extensions") or {}).get("role") == "verify"
            ]
            unit_ids.extend([d.get("ref") for d in dels if d.get("ref")])

            time.sleep(0.2)
            resp = client.get("/work/packet/verify-summary/test.sum")
            assert resp.status_code == 200
            payload = resp.json()
            assert payload.get("schemaName") == "WorkPacketVerifySummaryResult"
            schema = _load_schema("work-packet-verify-summary-result.v1.schema.json")
            _validate(schema, payload)

            latest = client.get("/work/packet/verify-summary/test.sum?runId=latest")
            assert latest.status_code == 200
            payload_latest = latest.json()
            assert payload_latest.get("schemaName") == "WorkPacketVerifySummaryResult"
            _validate(schema, payload_latest)

            overall = payload.get("overall")
            assert overall in {"running", "passed", "failed", "unknown", "empty"}
            totals = payload.get("totals") or {}
            assert totals.get("total", 0) >= 1

            resp_logs = client.get(
                "/work/packet/verify-summary/test.sum?includeLogs=true&which=stderr&max_bytes=8000"
            )
            assert resp_logs.status_code == 200
            payload_logs = resp_logs.json()
            assert payload_logs.get("schemaName") == "WorkPacketVerifySummaryResult"
            items = payload_logs.get("items") or []
            assert items
            ext0 = items[0].get("extensions") or {}
            # stderrTail may be empty, but must be a string when present.
            if "stderrTail" in ext0:
                assert isinstance(ext0.get("stderrTail"), str)
        finally:
            try:
                if client is not None:
                    deadline = time.time() + 3
                    for uid in unit_ids:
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


def test_local_agent_work_packet_verify_summary_failed_only_filters_items():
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
                json={"packetId": "test.failonly", "title": "FailOnly"},
            )
            assert create.status_code == 200

            bad = "exit /b 2" if os.name == "nt" else "exit 2"
            v = client.post(
                "/work/packet/verify",
                json={
                    "packetId": "test.failonly",
                    "commands": ["echo ok", bad],
                    "timeoutSec": 10,
                },
            )
            assert v.status_code == 200
            packet = v.json()
            dels = [
                d
                for d in (packet.get("delegations") or [])
                if (d.get("extensions") or {}).get("role") == "verify"
            ]
            unit_ids.extend([d.get("ref") for d in dels if d.get("ref")])

            # Wait briefly for the failing command to exit.
            deadline = time.time() + 3
            while time.time() < deadline:
                s = client.get(
                    "/work/packet/verify-summary/test.failonly?failedOnly=true"
                )
                if s.status_code != 200:
                    break
                payload = s.json()
                if payload.get("overall") in {"passed", "failed", "unknown", "empty"}:
                    break
                time.sleep(0.05)

            resp = client.get(
                "/work/packet/verify-summary/test.failonly?failedOnly=true&includeLogs=true&which=stderr&max_bytes=8000"
            )
            assert resp.status_code == 200
            payload = resp.json()
            assert payload.get("schemaName") == "WorkPacketVerifySummaryResult"

            items = payload.get("items") or []
            assert items
            for it in items:
                st = it.get("unitStatus") or {}
                state = (st.get("state") or "").lower()
                exit_code = st.get("exitCode")
                is_fail = state == "failed" or (
                    state in {"exited", "stopped"}
                    and exit_code is not None
                    and int(exit_code) != 0
                )
                assert is_fail
        finally:
            try:
                if client is not None:
                    deadline = time.time() + 3
                    for uid in unit_ids:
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
