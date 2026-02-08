import importlib
import os
import tempfile
import time
from pathlib import Path

from fastapi.testclient import TestClient


def test_local_agent_persists_inference_backend_registry_across_reload():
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

            run = client.post(
                "/inference/backend/run-stub",
                json={"backendId": "p", "modelId": "stub-model", "setActive": True},
            )
            assert run.status_code == 200
            assert (temp / "inference_state.json").exists()

            # Wait until proxy responds.
            deadline = time.time() + 8
            while time.time() < deadline:
                models = client.get("/v1/models")
                if models.status_code == 200:
                    break
                time.sleep(0.1)
            assert client.get("/v1/models").status_code == 200

            # Reload the module (simulates a host restart within-process).
            importlib.reload(server)
            app2 = server.create_app()
            client2 = TestClient(app2)

            st = client2.get("/inference/backend/status/p")
            assert st.status_code == 200
            assert st.json().get("openaiBaseUrl")

            models2 = client2.get("/v1/models")
            assert models2.status_code == 200
            data = models2.json().get("data") or []
            assert any(item.get("id") == "stub-model" for item in data)

            # Stop + remove backend using the reloaded host.
            stop = client2.post(
                "/inference/backend/stop",
                json={"backendId": "p", "clearActiveIfMatches": True},
            )
            assert stop.status_code == 200
            remove = client2.post(
                "/inference/backend/remove",
                json={"backendId": "p", "clearActiveIfMatches": True},
            )
            assert remove.status_code == 200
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
