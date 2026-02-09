import importlib
import json
import os
import sys
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient


def _load_schema(name: str) -> dict:
    root = Path(__file__).resolve().parents[1]
    path = root / "contracts" / "schema" / name
    return json.loads(path.read_text(encoding="utf-8"))


def _validate(schema: dict, instance: dict) -> None:
    import jsonschema
    from jsonschema import validators

    Validator = validators.validator_for(schema)
    Validator.check_schema(schema)
    Validator(schema).validate(instance)


def test_local_agent_persists_inference_state_file_with_schema_fields():
    with tempfile.TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        state_path = root / "inference_state.json"
        units_dir = root / "units"

        prev_token = os.environ.get("AAS_LOCAL_AGENT_TOKEN")
        prev_units = os.environ.get("AAS_LOCAL_AGENT_UNITS_DIR")
        prev_state = os.environ.get("AAS_LOCAL_AGENT_INFERENCE_STATE_FILE")
        prev_allow_shell = os.environ.get("AAS_LOCAL_AGENT_ALLOW_SHELL")

        os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
        os.environ["AAS_LOCAL_AGENT_UNITS_DIR"] = str(units_dir)
        os.environ["AAS_LOCAL_AGENT_INFERENCE_STATE_FILE"] = str(state_path)
        os.environ["AAS_LOCAL_AGENT_ALLOW_SHELL"] = "1"

        unit_id = "test.inference.state"
        client = None
        try:
            import plugins.local_agent_host.server as server

            importlib.reload(server)
            app = server.create_app()
            client = TestClient(app)

            run = client.post(
                "/inference/backend/run",
                json={
                    "backendId": "x",
                    "openaiBaseUrl": "http://127.0.0.1:12345/v1",
                    "unitSpec": {
                        "unitId": unit_id,
                        "command": sys.executable,
                        "args": ["-c", "import time; time.sleep(0.5)"],
                        "cwd": None,
                        "env": {},
                        "killTree": True,
                        "jobObject": False,
                    },
                    "timeoutSec": 10,
                    "captureLogs": False,
                    "dryRun": False,
                    "setActive": True,
                    "openaiHeaders": {"Authorization": "secret-should-not-persist"},
                },
            )
            assert run.status_code == 200

            assert state_path.exists()
            payload = json.loads(state_path.read_text(encoding="utf-8"))
            assert payload.get("schemaName") == "LocalAgentInferenceState"
            assert payload.get("schemaVersion") == "1.0.0"
            assert isinstance(payload.get("generatedUtc"), str)
            assert payload.get("activeBackendId") == "x"

            backends = payload.get("backends") or {}
            assert isinstance(backends, dict)
            assert "x" in backends
            rec = backends["x"]
            assert rec.get("unitId") == unit_id
            assert rec.get("openaiBaseUrl") == "http://127.0.0.1:12345/v1"
            assert "openaiHeaders" not in rec

            schema = _load_schema("local-agent-inference-state.v1.schema.json")
            _validate(schema, payload)
        finally:
            try:
                if client is not None:
                    client.post("/runtime/unit/stop", json={"unitId": unit_id})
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
            if prev_state is None:
                os.environ.pop("AAS_LOCAL_AGENT_INFERENCE_STATE_FILE", None)
            else:
                os.environ["AAS_LOCAL_AGENT_INFERENCE_STATE_FILE"] = prev_state
            if prev_allow_shell is None:
                os.environ.pop("AAS_LOCAL_AGENT_ALLOW_SHELL", None)
            else:
                os.environ["AAS_LOCAL_AGENT_ALLOW_SHELL"] = prev_allow_shell
