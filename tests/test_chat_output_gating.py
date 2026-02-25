import importlib
import json
import os
import tempfile
import time
from pathlib import Path

from fastapi.testclient import TestClient


def _load_schema(name: str) -> dict:
    root = Path(__file__).resolve().parents[1]
    path = root / "contracts" / "schema" / name
    return json.loads(path.read_text(encoding="utf-8"))


def _schema_store() -> dict:
    root = Path(__file__).resolve().parents[1]
    schema_dir = root / "contracts" / "schema"

    schemas: dict[str, dict] = {}
    for p in schema_dir.glob("*.schema.json"):
        try:
            schemas[p.name] = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue

    store: dict[str, dict] = {}
    for filename, schema in schemas.items():
        store[str(schema_dir / filename)] = schema
        store[(schema_dir / filename).as_uri()] = schema
        sid = schema.get("$id")
        if isinstance(sid, str) and sid.strip():
            store[sid.strip()] = schema

    for schema in schemas.values():
        sid = schema.get("$id")
        if not isinstance(sid, str) or not sid.strip():
            continue
        base_dir = sid.strip().rsplit("/", 1)[0] + "/"
        for filename, target in schemas.items():
            store[base_dir + filename] = target

    return store


def _validate(schema: dict, instance: dict) -> None:
    import jsonschema
    from jsonschema import validators

    Validator = validators.validator_for(schema)
    Validator.check_schema(schema)
    resolver = jsonschema.RefResolver.from_schema(schema, store=_schema_store())
    Validator(schema, resolver=resolver).validate(instance)


def test_work_packet_chat_terminal_completes_and_validates_schema() -> None:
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
        try:
            import plugins.local_agent_host.server as server

            importlib.reload(server)
            app = server.create_app()
            client = TestClient(app)

            create = client.post(
                "/work/packet/create",
                json={"packetId": "test.chat.ok", "title": "chat terminal"},
            )
            assert create.status_code == 200

            verify = client.post(
                "/work/packet/verify",
                json={"packetId": "test.chat.ok", "commands": ["echo ok"]},
            )
            assert verify.status_code == 200

            deadline = time.time() + 5
            payload = None
            while time.time() < deadline:
                resp = client.post(
                    "/work/packet/chat-terminal",
                    json={
                        "packetId": "test.chat.ok",
                        "role": "verify",
                        "runId": "latest",
                        "maxPolls": 5,
                        "pollSec": 0.05,
                    },
                )
                assert resp.status_code == 200
                payload = resp.json()
                if payload.get("outcome") == "complete":
                    break
                time.sleep(0.05)

            assert payload is not None
            assert payload.get("outcome") == "complete"
            assert payload.get("terminal") is True
            schema = _load_schema("work-packet-chat-terminal-result.v1.schema.json")
            _validate(schema, payload)
        finally:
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


def test_work_packet_chat_terminal_timeout_cancels_when_enabled() -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
        root = Path(temp_dir)
        prev_token = os.environ.get("AAS_LOCAL_AGENT_TOKEN")
        prev_packets = os.environ.get("AAS_LOCAL_AGENT_WORK_PACKETS_DIR")

        os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
        os.environ["AAS_LOCAL_AGENT_WORK_PACKETS_DIR"] = str(root / "packets")

        try:
            import plugins.local_agent_host.server as server

            importlib.reload(server)
            app = server.create_app()
            client = TestClient(app)

            create = client.post(
                "/work/packet/create",
                json={"packetId": "test.chat.timeout", "title": "chat timeout"},
            )
            assert create.status_code == 200

            resp = client.post(
                "/work/packet/chat-terminal",
                json={
                    "packetId": "test.chat.timeout",
                    "role": "verify",
                    "runId": "latest",
                    "maxPolls": 1,
                    "pollSec": 0.01,
                    "cancelOnTimeout": True,
                },
            )
            assert resp.status_code == 200
            payload = resp.json()
            assert payload.get("timeoutReached") is True
            assert payload.get("outcome") == "cancelled"
            assert payload.get("terminal") is True
        finally:
            if prev_token is None:
                os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
            else:
                os.environ["AAS_LOCAL_AGENT_TOKEN"] = prev_token
            if prev_packets is None:
                os.environ.pop("AAS_LOCAL_AGENT_WORK_PACKETS_DIR", None)
            else:
                os.environ["AAS_LOCAL_AGENT_WORK_PACKETS_DIR"] = prev_packets


def test_work_packet_chat_terminal_cancel_token_path() -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
        root = Path(temp_dir)
        cancel_file = root / "cancel.token"
        cancel_file.write_text("cancel", encoding="utf-8")

        prev_token = os.environ.get("AAS_LOCAL_AGENT_TOKEN")
        prev_packets = os.environ.get("AAS_LOCAL_AGENT_WORK_PACKETS_DIR")

        os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
        os.environ["AAS_LOCAL_AGENT_WORK_PACKETS_DIR"] = str(root / "packets")

        try:
            import plugins.local_agent_host.server as server

            importlib.reload(server)
            app = server.create_app()
            client = TestClient(app)

            create = client.post(
                "/work/packet/create",
                json={"packetId": "test.chat.cancel", "title": "chat cancel"},
            )
            assert create.status_code == 200

            resp = client.post(
                "/work/packet/chat-terminal",
                json={
                    "packetId": "test.chat.cancel",
                    "cancelTokenPath": str(cancel_file),
                    "maxPolls": 5,
                    "pollSec": 0.01,
                },
            )
            assert resp.status_code == 200
            payload = resp.json()
            assert payload.get("outcome") == "cancelled"
            assert payload.get("terminal") is True
        finally:
            if prev_token is None:
                os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
            else:
                os.environ["AAS_LOCAL_AGENT_TOKEN"] = prev_token
            if prev_packets is None:
                os.environ.pop("AAS_LOCAL_AGENT_WORK_PACKETS_DIR", None)
            else:
                os.environ["AAS_LOCAL_AGENT_WORK_PACKETS_DIR"] = prev_packets


def test_work_packet_chat_terminal_auto_soft_block_plan_tool_absence() -> None:
    with tempfile.TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        prev_token = os.environ.get("AAS_LOCAL_AGENT_TOKEN")
        prev_packets = os.environ.get("AAS_LOCAL_AGENT_WORK_PACKETS_DIR")
        prev_allow = os.environ.get("AAS_LOCAL_AGENT_ALLOW_SHELL")

        os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
        os.environ["AAS_LOCAL_AGENT_WORK_PACKETS_DIR"] = str(root / "packets")
        os.environ["AAS_LOCAL_AGENT_ALLOW_SHELL"] = "1"

        try:
            import plugins.local_agent_host.server as server

            importlib.reload(server)
            app = server.create_app()
            client = TestClient(app)

            create = client.post(
                "/work/packet/create",
                json={"packetId": "test.chat.plan", "title": "chat plan"},
            )
            assert create.status_code == 200

            bad = "exit /b 2" if os.name == "nt" else "exit 2"
            verify = client.post(
                "/work/packet/verify",
                json={"packetId": "test.chat.plan", "commands": [bad]},
            )
            assert verify.status_code == 200

            deadline = time.time() + 5
            while time.time() < deadline:
                summary = client.get("/work/packet/verify-summary/test.chat.plan")
                assert summary.status_code == 200
                if (summary.json().get("overall") or "").lower() == "failed":
                    break
                time.sleep(0.05)

            resp = client.post(
                "/work/packet/chat-terminal",
                json={
                    "packetId": "test.chat.plan",
                    "maxPolls": 1,
                    "pollSec": 0.01,
                    "cancelOnTimeout": False,
                    "externalUnblockRequired": True,
                    "unblockInputs": ["rg.exe command not found"],
                },
            )
            assert resp.status_code == 200
            payload = resp.json()

            extensions = payload.get("extensions") or {}
            plan = extensions.get("stepBackPlan") or {}
            assert plan.get("source") == "playbook"
            assert plan.get("planId") == "tool_absence"
            assert plan.get("inferred") is True
            assert int(plan.get("commandCount") or 0) >= 1

            actions = payload.get("stepBackActions") or []
            assert len(actions) >= 1
        finally:
            if prev_token is None:
                os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
            else:
                os.environ["AAS_LOCAL_AGENT_TOKEN"] = prev_token
            if prev_packets is None:
                os.environ.pop("AAS_LOCAL_AGENT_WORK_PACKETS_DIR", None)
            else:
                os.environ["AAS_LOCAL_AGENT_WORK_PACKETS_DIR"] = prev_packets
            if prev_allow is None:
                os.environ.pop("AAS_LOCAL_AGENT_ALLOW_SHELL", None)
            else:
                os.environ["AAS_LOCAL_AGENT_ALLOW_SHELL"] = prev_allow
