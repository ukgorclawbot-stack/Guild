import importlib
import os
import sys
import tempfile
import time

from fastapi.testclient import TestClient


def test_local_agent_runtime_unit_logs_endpoint():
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

            unit_id = "test.logs"
            run = client.post(
                "/runtime/unit/run",
                json={
                    "spec": {
                        "unitId": unit_id,
                        "command": sys.executable,
                        "args": [
                            "-c",
                            "import sys; print('out'); print('err', file=sys.stderr)",
                        ],
                        "cwd": None,
                        "env": {},
                        "killTree": True,
                        "jobObject": False,
                    },
                    "timeoutSec": 10,
                    "captureLogs": True,
                    "dryRun": False,
                },
            )
            assert run.status_code == 200

            # Wait a moment for the unit to write logs.
            time.sleep(0.3)
            logs = client.get(f"/runtime/unit/logs/{unit_id}?which=both&max_bytes=8000")
            assert logs.status_code == 200
            payload = logs.json()
            assert "out" in (payload.get("stdout") or "")
            assert "err" in (payload.get("stderr") or "")
        finally:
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
