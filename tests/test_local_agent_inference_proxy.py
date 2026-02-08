import importlib
import json
import os
import tempfile
import time
import urllib.request

from fastapi.testclient import TestClient


def test_local_agent_can_proxy_to_stub_backend():
    with tempfile.TemporaryDirectory() as temp_dir:
        prev_token = os.environ.get("AAS_LOCAL_AGENT_TOKEN")
        prev_lm_key = os.environ.get("LMSTUDIO_API_KEY")
        os.environ["AAS_LOCAL_AGENT_UNITS_DIR"] = temp_dir
        os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
        os.environ["LMSTUDIO_API_KEY"] = "secret-should-not-forward"

        unit_id = "inference.stub.t"
        client = None
        try:
            import plugins.local_agent_host.server as server

            importlib.reload(server)
            app = server.create_app()
            client = TestClient(app)

            run = client.post(
                "/inference/backend/run-stub",
                json={
                    "backendId": "t",
                    "modelId": "stub-model",
                    "setActive": True,
                },
            )
            assert run.status_code == 200
            run_payload = run.json()
            openai_base_url = run_payload.get("openaiBaseUrl")
            assert isinstance(openai_base_url, str) and openai_base_url.endswith("/v1")
            debug_base = openai_base_url.rsplit("/v1", 1)[0]

            # Poll until /v1/models succeeds (it proxies to the active backend).
            deadline = time.time() + 8
            last_status = None
            while time.time() < deadline:
                resp = client.get("/v1/models")
                last_status = resp.status_code
                if resp.status_code == 200:
                    payload = resp.json()
                    assert payload.get("object") == "list"
                    data = payload.get("data") or []
                    assert any(item.get("id") == "stub-model" for item in data)
                    break
                time.sleep(0.1)
            else:
                raise AssertionError(f"/v1/models never succeeded (last={last_status})")

            req = urllib.request.Request(debug_base + "/debug/last_auth", method="GET")
            with urllib.request.urlopen(req, timeout=2) as resp:
                raw = resp.read().decode("utf-8")
            dbg = json.loads(raw)
            assert dbg.get("authorization") in {None, ""}
        finally:
            try:
                # Best-effort stop if it was started.
                if client is not None:
                    client.post("/runtime/unit/stop", json={"unitId": unit_id})
            except Exception:
                pass
            if prev_token is None:
                os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
            else:
                os.environ["AAS_LOCAL_AGENT_TOKEN"] = prev_token
            if prev_lm_key is None:
                os.environ.pop("LMSTUDIO_API_KEY", None)
            else:
                os.environ["LMSTUDIO_API_KEY"] = prev_lm_key
