import importlib
import json
import os
import socket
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


def _free_port() -> int:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    _, port = sock.getsockname()
    sock.close()
    return int(port)


def test_local_agent_bootstrap_plan_only():
    with tempfile.TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        (root / "nomic-embed-text-v1.5.Q4_K_M.gguf").write_bytes(b"x")
        (root / "Ministral-3-3B-Instruct-2512-Q4_K_M.gguf").write_bytes(b"y")

        prev_token = os.environ.get("AAS_LOCAL_AGENT_TOKEN")
        prev_roots = os.environ.get("AAS_LOCAL_AGENT_ROOTS")
        prev_units = os.environ.get("AAS_LOCAL_AGENT_UNITS_DIR")
        prev_state = os.environ.get("AAS_LOCAL_AGENT_INFERENCE_STATE_FILE")
        prev_allow_shell = os.environ.get("AAS_LOCAL_AGENT_ALLOW_SHELL")

        os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
        repo_root = Path(__file__).resolve().parents[1]
        os.environ["AAS_LOCAL_AGENT_ROOTS"] = str(root) + "," + str(repo_root)
        os.environ["AAS_LOCAL_AGENT_UNITS_DIR"] = str(root / "units")
        os.environ["AAS_LOCAL_AGENT_INFERENCE_STATE_FILE"] = str(
            root / "inference_state.json"
        )
        os.environ["AAS_LOCAL_AGENT_ALLOW_SHELL"] = "1"

        try:
            import plugins.local_agent_host.server as server

            importlib.reload(server)
            app = server.create_app()
            client = TestClient(app)

            resp = client.post(
                "/inference/models/bootstrap",
                json={
                    "purpose": "both",
                    "prefer": "small",
                    "roots": [str(root)],
                    "extensions": [".gguf"],
                    "apply": False,
                    "backendTypeOverride": "stub",
                    "autoPort": True,
                },
            )
            assert resp.status_code == 200
            payload = resp.json()
            assert payload.get("schemaName") == "InferenceModelsBootstrapResult"
            plan = payload.get("plan") or []
            assert len(plan) == 2
            assert all(item.get("dryRun") is True for item in plan)

            schema = _load_schema("inference-models-bootstrap-result.v1.schema.json")
            _validate(schema, payload)
        finally:
            if prev_token is None:
                os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
            else:
                os.environ["AAS_LOCAL_AGENT_TOKEN"] = prev_token
            if prev_roots is None:
                os.environ.pop("AAS_LOCAL_AGENT_ROOTS", None)
            else:
                os.environ["AAS_LOCAL_AGENT_ROOTS"] = prev_roots
            if prev_units is None:
                os.environ.pop("AAS_LOCAL_AGENT_UNITS_DIR", None)
            else:
                os.environ["AAS_LOCAL_AGENT_UNITS_DIR"] = prev_units
            if prev_state is None:
                os.environ.pop("AAS_LOCAL_AGENT_INFERENCE_STATE_FILE", None)
            else:
                os.environ["AAS_LOCAL_AGENT_INFERENCE_STATE_FILE"] = prev_state
            if prev_allow_shell is None:
                os.environ.pop("AAS_LOCAL_AGENT_ALLOW_SHELL", None)
            else:
                os.environ["AAS_LOCAL_AGENT_ALLOW_SHELL"] = prev_allow_shell


def test_local_agent_bootstrap_apply_and_rollback_on_failure():
    with tempfile.TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        (root / "nomic-embed-text-v1.5.Q4_K_M.gguf").write_bytes(b"x")
        (root / "Ministral-3-3B-Instruct-2512-Q4_K_M.gguf").write_bytes(b"y")

        prev_token = os.environ.get("AAS_LOCAL_AGENT_TOKEN")
        prev_roots = os.environ.get("AAS_LOCAL_AGENT_ROOTS")
        prev_units = os.environ.get("AAS_LOCAL_AGENT_UNITS_DIR")
        prev_state = os.environ.get("AAS_LOCAL_AGENT_INFERENCE_STATE_FILE")
        prev_allow_shell = os.environ.get("AAS_LOCAL_AGENT_ALLOW_SHELL")

        os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
        repo_root = Path(__file__).resolve().parents[1]
        os.environ["AAS_LOCAL_AGENT_ROOTS"] = str(root) + "," + str(repo_root)
        os.environ["AAS_LOCAL_AGENT_UNITS_DIR"] = str(root / "units")
        os.environ["AAS_LOCAL_AGENT_INFERENCE_STATE_FILE"] = str(
            root / "inference_state.json"
        )
        os.environ["AAS_LOCAL_AGENT_ALLOW_SHELL"] = "1"

        # Make chat port busy to force a failure on the second load.
        busy_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        busy_sock.bind(("127.0.0.1", 0))
        busy_sock.listen(1)
        _, busy_port = busy_sock.getsockname()
        emb_port = _free_port()

        try:
            import plugins.local_agent_host.server as server

            importlib.reload(server)
            app = server.create_app()
            client = TestClient(app)

            resp = client.post(
                "/inference/models/bootstrap",
                json={
                    "purpose": "both",
                    "prefer": "small",
                    "roots": [str(root)],
                    "extensions": [".gguf"],
                    "apply": True,
                    "rollbackOnFailure": True,
                    "backendTypeOverride": "stub",
                    "autoPort": False,
                    "embeddingsPort": int(emb_port),
                    "chatPort": int(busy_port),
                    "waitReadySec": 1,
                },
            )
            assert resp.status_code == 502

            # Registry should be empty after rollback.
            backends = client.get("/inference/backend/list")
            assert backends.status_code == 200
            items = backends.json().get("items") or []
            assert items == []

            active = client.get("/inference/active")
            assert active.status_code == 200
            assert active.json().get("active_openai_base_url") is None
        finally:
            busy_sock.close()
            if prev_token is None:
                os.environ.pop("AAS_LOCAL_AGENT_TOKEN", None)
            else:
                os.environ["AAS_LOCAL_AGENT_TOKEN"] = prev_token
            if prev_roots is None:
                os.environ.pop("AAS_LOCAL_AGENT_ROOTS", None)
            else:
                os.environ["AAS_LOCAL_AGENT_ROOTS"] = prev_roots
            if prev_units is None:
                os.environ.pop("AAS_LOCAL_AGENT_UNITS_DIR", None)
            else:
                os.environ["AAS_LOCAL_AGENT_UNITS_DIR"] = prev_units
            if prev_state is None:
                os.environ.pop("AAS_LOCAL_AGENT_INFERENCE_STATE_FILE", None)
            else:
                os.environ["AAS_LOCAL_AGENT_INFERENCE_STATE_FILE"] = prev_state
            if prev_allow_shell is None:
                os.environ.pop("AAS_LOCAL_AGENT_ALLOW_SHELL", None)
            else:
                os.environ["AAS_LOCAL_AGENT_ALLOW_SHELL"] = prev_allow_shell
