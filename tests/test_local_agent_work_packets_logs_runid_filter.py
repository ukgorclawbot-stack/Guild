import importlib
import os
import tempfile
import time
from pathlib import Path

from fastapi.testclient import TestClient


def test_local_agent_work_packet_logs_can_filter_by_runid():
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
        unit_ids: list[str] = []
        try:
            import plugins.local_agent_host.server as server

            importlib.reload(server)
            app = server.create_app()
            client = TestClient(app)

            create = client.post(
                "/work/packet/create",
                json={"packetId": "test.runid", "title": "RunId"},
            )
            assert create.status_code == 200

            v1 = client.post(
                "/work/packet/verify",
                json={
                    "packetId": "test.runid",
                    "commands": ["echo one"],
                    "timeoutSec": 10,
                },
            )
            assert v1.status_code == 200
            p1 = v1.json()
            vs1 = [
                d
                for d in (p1.get("delegations") or [])
                if (d.get("extensions") or {}).get("role") == "verify"
            ]
            assert vs1
            run1 = (vs1[0].get("extensions") or {}).get("runId")
            assert isinstance(run1, str) and run1
            unit_ids.extend([d.get("ref") for d in vs1 if d.get("ref")])

            v2 = client.post(
                "/work/packet/verify",
                json={
                    "packetId": "test.runid",
                    "commands": ["echo two"],
                    "timeoutSec": 10,
                },
            )
            assert v2.status_code == 200
            p2 = v2.json()
            vs2 = [
                d
                for d in (p2.get("delegations") or [])
                if (d.get("extensions") or {}).get("role") == "verify"
            ]
            assert vs2
            run2 = (vs2[-1].get("extensions") or {}).get("runId")
            assert isinstance(run2, str) and run2 and run2 != run1
            unit_ids.extend([d.get("ref") for d in vs2 if d.get("ref")])

            time.sleep(0.2)
            logs1 = client.get(
                f"/work/packet/logs/test.runid?role=verify&runId={run1}&which=stdout&max_bytes=8000"
            )
            assert logs1.status_code == 200
            payload1 = logs1.json()
            items1 = payload1.get("items") or []
            assert items1
            assert all(
                (it.get("extensions") or {}).get("runId") == run1 for it in items1
            )

            logs2 = client.get(
                f"/work/packet/logs/test.runid?role=verify&runId={run2}&which=stdout&max_bytes=8000"
            )
            assert logs2.status_code == 200
            payload2 = logs2.json()
            items2 = payload2.get("items") or []
            assert items2
            assert all(
                (it.get("extensions") or {}).get("runId") == run2 for it in items2
            )

            logs_latest = client.get(
                "/work/packet/logs/test.runid?role=verify&runId=latest&which=stdout&max_bytes=8000"
            )
            assert logs_latest.status_code == 200
            payload_latest = logs_latest.json()
            assert payload_latest.get("runId") == run2
            items_latest = payload_latest.get("items") or []
            assert items_latest
            assert all(
                (it.get("extensions") or {}).get("runId") == run2 for it in items_latest
            )
        finally:
            try:
                if client is not None:
                    deadline = time.time() + 3
                    for uid in unit_ids:
                        if not uid:
                            continue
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
