import importlib
import os
import sys
import tempfile
import time

from fastapi.testclient import TestClient


def test_local_agent_runtime_unit_list_endpoint_includes_started_unit():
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

            unit_id = "test.list"
            run = client.post(
                "/runtime/unit/run",
                json={
                    "spec": {
                        "unitId": unit_id,
                        "command": sys.executable,
                        "args": ["-c", "import time; print('x'); time.sleep(1)"],
                        "cwd": None,
                        "env": {},
                        "killTree": True,
                        "jobObject": False,
                    },
                    "timeoutSec": 10,
                    "captureLogs": False,
                    "dryRun": False,
                },
            )
            assert run.status_code == 200

            # Give the unit a moment to register.
            time.sleep(0.1)
            lst = client.get("/runtime/unit/list")
            assert lst.status_code == 200
            payload = lst.json()
            assert payload.get("schemaName") == "RuntimeUnitStatusList"
            items = payload.get("items") or []
            assert any(item.get("unitId") == unit_id for item in items)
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
