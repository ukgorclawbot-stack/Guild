import importlib
import os
import tempfile
import time
from pathlib import Path

from fastapi.testclient import TestClient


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
