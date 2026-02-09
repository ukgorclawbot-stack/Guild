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


def test_local_agent_can_load_stub_via_models_load():
    with tempfile.TemporaryDirectory() as temp_dir:
        temp = Path(temp_dir)
        prev_token = os.environ.get("AAS_LOCAL_AGENT_TOKEN")
        prev_units = os.environ.get("AAS_LOCAL_AGENT_UNITS_DIR")
        prev_state = os.environ.get("AAS_LOCAL_AGENT_INFERENCE_STATE_FILE")

        os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
        os.environ["AAS_LOCAL_AGENT_UNITS_DIR"] = str(temp / "units")
        os.environ["AAS_LOCAL_AGENT_INFERENCE_STATE_FILE"] = str(
            temp / "inference_state.json"
        )

        try:
            import plugins.local_agent_host.server as server

            importlib.reload(server)
            app = server.create_app()
            client = TestClient(app)

            load = client.post(
                "/inference/models/load",
                json={
                    "backendType": "stub",
                    "modelId": "stub-model",
                    "setActive": True,
                    "waitReadySec": 3,
                },
            )
            assert load.status_code == 200
            load_payload = load.json()
            assert load_payload.get("schemaName") == "InferenceBackendStatus"
            _validate(
                _load_schema("inference-backend-status.v1.schema.json"), load_payload
            )

            # Poll until /v1/models succeeds.
            deadline = time.time() + 8
            while time.time() < deadline:
                models = client.get("/v1/models")
                if models.status_code == 200:
                    data = models.json().get("data") or []
                    if any(item.get("id") == "stub-model" for item in data):
                        break
                time.sleep(0.1)
            else:
                raise AssertionError("/v1/models did not show stub-model")

            st = client.get("/inference/backend/status/stub-model")
            assert st.status_code == 200
            st_payload = st.json()
            assert st_payload.get("schemaName") == "InferenceBackendStatus"
            _validate(
                _load_schema("inference-backend-status.v1.schema.json"), st_payload
            )

            stop = client.post(
                "/inference/backend/stop",
                json={"backendId": "stub-model", "clearActiveIfMatches": True},
            )
            assert stop.status_code == 200
        finally:
            if prev_token is None:
                os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
            else:
                os.environ["AAS_LOCAL_AGENT_TOKEN"] = prev_token
            if prev_units is None:
                os.environ.pop("AAS_LOCAL_AGENT_UNITS_DIR", None)
            else:
                os.environ["AAS_LOCAL_AGENT_UNITS_DIR"] = prev_units
            if prev_state is None:
                os.environ.pop("AAS_LOCAL_AGENT_INFERENCE_STATE_FILE", None)
            else:
                os.environ["AAS_LOCAL_AGENT_INFERENCE_STATE_FILE"] = prev_state


def test_local_agent_models_load_dryrun_llama_cpp_python_server():
    with tempfile.TemporaryDirectory() as temp_dir:
        temp = Path(temp_dir)
        model_file = temp / "m.gguf"
        model_file.write_bytes(b"")

        prev_token = os.environ.get("AAS_LOCAL_AGENT_TOKEN")
        prev_roots = os.environ.get("AAS_LOCAL_AGENT_ROOTS")
        prev_units = os.environ.get("AAS_LOCAL_AGENT_UNITS_DIR")
        prev_state = os.environ.get("AAS_LOCAL_AGENT_INFERENCE_STATE_FILE")

        os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
        os.environ["AAS_LOCAL_AGENT_ROOTS"] = str(temp)
        os.environ["AAS_LOCAL_AGENT_UNITS_DIR"] = str(temp / "units")
        os.environ["AAS_LOCAL_AGENT_INFERENCE_STATE_FILE"] = str(
            temp / "inference_state.json"
        )

        try:
            import plugins.local_agent_host.server as server

            importlib.reload(server)
            app = server.create_app()
            client = TestClient(app)

            resp = client.post(
                "/inference/models/load",
                json={
                    "backendType": "llama_cpp_python_server",
                    "backendId": "dryrun",
                    "modelPath": str(model_file),
                    "port": 8099,
                    "dryRun": True,
                    "setActive": False,
                },
            )
            assert resp.status_code == 200
            payload = resp.json()
            assert payload.get("schemaName") == "InferenceBackendStatus"
            assert payload.get("openaiBaseUrl") == "http://127.0.0.1:8099/v1"
            _validate(_load_schema("inference-backend-status.v1.schema.json"), payload)
        finally:
            if prev_token is None:
                os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
            else:
                os.environ["AAS_LOCAL_AGENT_TOKEN"] = prev_token

            if prev_roots is None:
                os.environ.pop("AAS_LOCAL_AGENT_ROOTS", None)
            else:
                os.environ["AAS_LOCAL_AGENT_ROOTS"] = prev_roots

            if prev_units is None:
                os.environ.pop("AAS_LOCAL_AGENT_UNITS_DIR", None)
            else:
                os.environ["AAS_LOCAL_AGENT_UNITS_DIR"] = prev_units

            if prev_state is None:
                os.environ.pop("AAS_LOCAL_AGENT_INFERENCE_STATE_FILE", None)
            else:
                os.environ["AAS_LOCAL_AGENT_INFERENCE_STATE_FILE"] = prev_state
