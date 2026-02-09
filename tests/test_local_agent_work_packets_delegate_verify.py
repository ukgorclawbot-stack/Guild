import importlib
import os
import tempfile
import time
from pathlib import Path

from fastapi.testclient import TestClient


def test_local_agent_work_packet_delegate_runtime_and_verify():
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

        unit_id = "wp.test.delegate.1"
        verify_units: list[str] = []
        client = None

        try:
            import plugins.local_agent_host.server as server

            importlib.reload(server)
            app = server.create_app()
            client = TestClient(app)

            create = client.post(
                "/work/packet/create",
                json={"packetId": "test.delegate", "title": "Delegate"},
            )
            assert create.status_code == 200

            delegate = client.post(
                "/work/packet/delegate/runtime",
                json={
                    "packetId": "test.delegate",
                    "spec": {
                        "unitId": unit_id,
                        "command": "cmd" if os.name == "nt" else "bash",
                        "args": ["/c", "echo hi"]
                        if os.name == "nt"
                        else ["-lc", "echo hi"],
                        "cwd": None,
                        "env": {},
                        "killTree": True,
                        "jobObject": True,
                    },
                    "captureLogs": True,
                    "timeoutSec": 10,
                    "delegationExtensions": {"role": "delegate"},
                    "note": "delegated",
                },
            )
            assert delegate.status_code == 200
            packet = delegate.json()
            delegations = packet.get("delegations") or []
            assert any(d.get("ref") == unit_id for d in delegations)

            st = client.get(f"/runtime/unit/status/{unit_id}")
            assert st.status_code == 200

            verify = client.post(
                "/work/packet/verify",
                json={
                    "packetId": "test.delegate",
                    "commands": [
                        "echo verify" if os.name == "nt" else "echo verify",
                    ],
                    "timeoutSec": 10,
                },
            )
            assert verify.status_code == 200
            packet2 = verify.json()
            delegations2 = packet2.get("delegations") or []
            verify_units = [
                d.get("ref")
                for d in delegations2
                if (d.get("extensions") or {}).get("role") == "verify"
            ]
            assert verify_units

            # Give the verify unit a moment to emit logs.
            time.sleep(0.2)
            logs = client.get(
                f"/runtime/unit/logs/{verify_units[-1]}?which=stdout&max_bytes=8000"
            )
            assert logs.status_code in {200, 404}

            status = client.get("/work/packet/status/test.delegate")
            assert status.status_code == 200
            status_payload = status.json()
            assert status_payload.get("schemaName") == "WorkPacketStatusResult"
            ds = status_payload.get("delegations") or []
            assert any(item.get("ref") == unit_id for item in ds)
        finally:
            try:
                if "client" in locals() and client is not None:
                    deadline = time.time() + 3
                    for uid in [unit_id, *verify_units]:
                        if not uid:
                            continue
                        # Wait briefly for completion so log handles close.
                        while time.time() < deadline:
                            st = client.get(f"/runtime/unit/status/{uid}")
                            if st.status_code != 200:
                                break
                            state = (st.json().get("state") or "").lower()
                            if state in {"exited", "stopped", "failed"}:
                                break
                            time.sleep(0.05)
                        try:
                            client.post("/runtime/unit/stop", json={"unitId": uid})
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
