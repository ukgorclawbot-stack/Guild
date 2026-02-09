import importlib
import os
import sys
import tempfile
import time

from fastapi.testclient import TestClient


def test_local_agent_inference_backend_logs_endpoint():
    with tempfile.TemporaryDirectory() as temp_dir:
        prev_token = os.environ.get("AAS_LOCAL_AGENT_TOKEN")
        prev_units = os.environ.get("AAS_LOCAL_AGENT_UNITS_DIR")
        prev_allow_shell = os.environ.get("AAS_LOCAL_AGENT_ALLOW_SHELL")

        os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
        os.environ["AAS_LOCAL_AGENT_UNITS_DIR"] = temp_dir
        os.environ["AAS_LOCAL_AGENT_ALLOW_SHELL"] = "1"

        try:
            import plugins.local_agent_host.server as server

            importlib.reload(server)
            app = server.create_app()
            client = TestClient(app)

            backend_id = "b"
            unit_id = "inference.test.logs"
            run = client.post(
                "/inference/backend/run",
                json={
                    "backendId": backend_id,
                    "openaiBaseUrl": "http://127.0.0.1:9/v1",
                    "unitSpec": {
                        "unitId": unit_id,
                        "command": sys.executable,
                        "args": [
                            "-c",
                            "import sys, time; print('out', flush=True); print('err', file=sys.stderr, flush=True); time.sleep(2)",
                        ],
                        "cwd": None,
                        "env": {},
                        "killTree": True,
                        "jobObject": False,
                    },
                    "timeoutSec": 10,
                    "captureLogs": True,
                    "dryRun": False,
                    "setActive": False,
                },
            )
            assert run.status_code == 200

            time.sleep(0.3)
            logs = client.get(
                f"/inference/backend/logs/{backend_id}?which=both&max_bytes=8000"
            )
            assert logs.status_code == 200
            payload = logs.json()
            assert payload.get("backendId") == backend_id
            assert "out" in (payload.get("stdout") or "")
            assert "err" in (payload.get("stderr") or "")
        finally:
            try:
                if "client" in locals():
                    client.post(
                        "/inference/backend/stop",
                        json={"backendId": backend_id, "clearActiveIfMatches": True},
                    )
                    client.post(
                        "/inference/backend/remove",
                        json={"backendId": backend_id, "clearActiveIfMatches": True},
                    )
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
            if prev_allow_shell is None:
                os.environ.pop("AAS_LOCAL_AGENT_ALLOW_SHELL", None)
            else:
                os.environ["AAS_LOCAL_AGENT_ALLOW_SHELL"] = prev_allow_shell
