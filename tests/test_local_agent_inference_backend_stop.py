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


def test_local_agent_can_stop_and_remove_backend():
    with tempfile.TemporaryDirectory() as temp_dir:
        prev_token = os.environ.get("AAS_LOCAL_AGENT_TOKEN")
        os.environ["AAS_LOCAL_AGENT_UNITS_DIR"] = temp_dir
        os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)

        try:
            import plugins.local_agent_host.server as server

            importlib.reload(server)
            app = server.create_app()
            client = TestClient(app)

            run = client.post(
                "/inference/backend/run-stub",
                json={"backendId": "x", "modelId": "stub-model", "setActive": True},
            )
            assert run.status_code == 200
            run_payload = run.json()
            assert run_payload.get("schemaName") == "InferenceBackendStatus"
            _validate(
                _load_schema("inference-backend-status.v1.schema.json"), run_payload
            )

            lst = client.get("/inference/backend/list")
            assert lst.status_code == 200
            lst_payload = lst.json()
            assert lst_payload.get("schemaName") == "InferenceBackendStatusList"
            _validate(
                _load_schema("inference-backend-status-list.v1.schema.json"),
                lst_payload,
            )

            active = client.get("/inference/active")
            assert active.status_code == 200
            assert active.json().get("active_openai_base_url")

            stop = client.post(
                "/inference/backend/stop",
                json={"backendId": "x", "clearActiveIfMatches": True},
            )
            assert stop.status_code == 200

            active2 = client.get("/inference/active")
            assert active2.status_code == 200
            assert active2.json().get("active_openai_base_url") is None

            remove = client.post(
                "/inference/backend/remove",
                json={"backendId": "x", "clearActiveIfMatches": True},
            )
            assert remove.status_code == 200

            status = client.get("/inference/backend/status/x")
            assert status.status_code == 404
        finally:
            if prev_token is None:
                os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
            else:
                os.environ["AAS_LOCAL_AGENT_TOKEN"] = prev_token
