import importlib
import os
import socket
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient


def test_local_agent_models_load_rolls_back_when_port_busy():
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

        # Bind a local port to force backend startup failure.
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.bind(("127.0.0.1", 0))
        sock.listen(1)
        _, port = sock.getsockname()

        try:
            import plugins.local_agent_host.server as server

            importlib.reload(server)
            app = server.create_app()
            client = TestClient(app)

            resp = client.post(
                "/inference/models/load",
                json={
                    "backendType": "stub",
                    "backendId": "busy-port",
                    "modelId": "stub-model",
                    "port": int(port),
                    "waitReadySec": 1,
                    "setActive": True,
                },
            )
            assert resp.status_code == 502

            # Backend should not remain registered.
            st = client.get("/inference/backend/status/busy-port")
            assert st.status_code == 404

            active = client.get("/inference/active")
            assert active.status_code == 200
            active_payload = active.json()
            assert active_payload.get("active_openai_base_url") is None
        finally:
            sock.close()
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
