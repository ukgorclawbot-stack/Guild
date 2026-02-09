import importlib
import json
import os
import sys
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

    # Most contract schemas use file-name refs. JSON Schema resolves those
    # relative to each schema's $id, so mirror that by making every file name
    # available under every schema's base directory.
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

            schema = _load_schema("runtime-unit-status-list.v1.schema.json")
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
            if prev_allow_shell is None:
                os.environ.pop("AAS_LOCAL_AGENT_ALLOW_SHELL", None)
            else:
                os.environ["AAS_LOCAL_AGENT_ALLOW_SHELL"] = prev_allow_shell
