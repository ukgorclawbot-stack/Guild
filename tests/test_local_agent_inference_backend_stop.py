import importlib
import os
import tempfile

from fastapi.testclient import TestClient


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
