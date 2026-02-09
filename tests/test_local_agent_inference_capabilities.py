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


def _validate(schema: dict, instance: dict) -> None:
    from jsonschema import validators

    Validator = validators.validator_for(schema)
    Validator.check_schema(schema)
    Validator(schema).validate(instance)


def test_local_agent_inference_capabilities_endpoint():
    with tempfile.TemporaryDirectory() as temp_dir:
        prev_token = os.environ.get("AAS_LOCAL_AGENT_TOKEN")
        prev_units = os.environ.get("AAS_LOCAL_AGENT_UNITS_DIR")
        os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
        os.environ["AAS_LOCAL_AGENT_UNITS_DIR"] = temp_dir

        try:
            import plugins.local_agent_host.server as server

            importlib.reload(server)
            app = server.create_app()
            client = TestClient(app)

            resp = client.get("/inference/capabilities")
            assert resp.status_code == 200
            data = resp.json()
            assert data.get("schemaName") == "InferenceCapabilities"
            caps = data.get("capabilities") or {}
            assert caps.get("stub") is True
            assert isinstance(caps.get("llamaCppPythonServer"), bool)
            assert isinstance(caps.get("llamaCppServer"), bool)

            schema = _load_schema("inference-capabilities.v1.schema.json")
            _validate(schema, data)
        finally:
            if prev_token is None:
                os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
            else:
                os.environ["AAS_LOCAL_AGENT_TOKEN"] = prev_token
            if prev_units is None:
                os.environ.pop("AAS_LOCAL_AGENT_UNITS_DIR", None)
            else:
                os.environ["AAS_LOCAL_AGENT_UNITS_DIR"] = prev_units
