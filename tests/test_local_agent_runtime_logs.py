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
            run_payload = run.json()
            assert run_payload.get("schemaName") == "RuntimeUnitStatus"
            _validate(_load_schema("runtime-unit-status.v1.schema.json"), run_payload)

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
