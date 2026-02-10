import importlib
import os
import tempfile
import time
from pathlib import Path

from fastapi.testclient import TestClient


def test_local_agent_work_packet_delegate_runtime_auto_server_creates_delegation():
    with tempfile.TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)

        prev_token = os.environ.get("AAS_LOCAL_AGENT_TOKEN")
        prev_units = os.environ.get("AAS_LOCAL_AGENT_UNITS_DIR")
        prev_packets = os.environ.get("AAS_LOCAL_AGENT_WORK_PACKETS_DIR")
        prev_allow = os.environ.get("AAS_LOCAL_AGENT_ALLOW_SHELL")

        os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
        os.environ["AAS_LOCAL_AGENT_UNITS_DIR"] = str(root / "units")
        os.environ["AAS_LOCAL_AGENT_WORK_PACKETS_DIR"] = str(root / "packets")
        os.environ["AAS_LOCAL_AGENT_ALLOW_SHELL"] = "1"

        client = None
        unit_id = None

        try:
            import plugins.local_agent_host.server as server

            importlib.reload(server)
            app = server.create_app()
            client = TestClient(app)

            create = client.post(
                "/work/packet/create",
                json={"packetId": "test.auto", "title": "Auto"},
            )
            assert create.status_code == 200

            resp = client.post(
                "/work/packet/delegate/runtime-auto",
                json={
                    "packetId": "test.auto",
                    "role": "verify",
                    "command": "cmd" if os.name == "nt" else "bash",
                    "args": ["/c", "echo ok"]
                    if os.name == "nt"
                    else ["-lc", "echo ok"],
                    "timeoutSec": 10,
                    "captureLogs": True,
                    "dryRun": False,
                },
            )
            assert resp.status_code == 200
            packet = resp.json()
            delegations = packet.get("delegations") or []
            unit_id = next(
                (
                    d.get("ref")
                    for d in delegations
                    if (d.get("ref") or "").startswith("work.verify.test.auto.")
                ),
                None,
            )
            assert unit_id
        finally:
            try:
                if client is not None and unit_id:
                    deadline = time.time() + 3
                    while time.time() < deadline:
                        st = client.get(f"/runtime/unit/status/{unit_id}")
                        if st.status_code != 200:
                            break
                        state = (st.json().get("state") or "").lower()
                        if state in {"exited", "stopped", "failed"}:
                            break
                        time.sleep(0.05)
                    try:
                        client.post("/runtime/unit/stop", json={"unitId": unit_id})
                    except Exception:
                        pass
                    time.sleep(0.2)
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
            if prev_packets is None:
                os.environ.pop("AAS_LOCAL_AGENT_WORK_PACKETS_DIR", None)
            else:
                os.environ["AAS_LOCAL_AGENT_WORK_PACKETS_DIR"] = prev_packets
            if prev_allow is None:
                os.environ.pop("AAS_LOCAL_AGENT_ALLOW_SHELL", None)
            else:
                os.environ["AAS_LOCAL_AGENT_ALLOW_SHELL"] = prev_allow
