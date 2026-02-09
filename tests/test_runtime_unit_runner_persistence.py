import json
import sys
import tempfile
import time
from pathlib import Path


def _load_schema(name: str) -> dict:
    root = Path(__file__).resolve().parents[1]
    path = root / "contracts" / "schema" / name
    return json.loads(path.read_text(encoding="utf-8"))


def _validate(schema: dict, instance: dict) -> None:
    import jsonschema
    from jsonschema import validators

    Validator = validators.validator_for(schema)
    Validator.check_schema(schema)
    Validator(schema).validate(instance)


def test_runtime_unit_runner_can_reattach_by_pid():
    from plugins.local_agent_host.runtime_units import (
        RuntimeUnitRunner,
        RuntimeUnitSpec,
    )

    with tempfile.TemporaryDirectory() as temp_dir:
        base = Path(temp_dir)
        runner1 = RuntimeUnitRunner(base_dir=base)
        spec = RuntimeUnitSpec(
            unit_id="test.reattach",
            command=sys.executable,
            args=["-c", "import time; time.sleep(60)"],
            cwd=None,
            env={},
            kill_tree=True,
            job_object=False,
            capture_logs=False,
        )
        h1 = runner1.run(spec)
        assert h1.state in {"running", "exited"}
        assert h1.pid

        meta_path = base / "test.reattach" / "unit.json"
        assert meta_path.exists()
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        assert meta.get("schemaName") == "RuntimeUnitMeta"
        assert meta.get("schemaVersion") == "1.0.0"
        assert meta.get("unitId") == "test.reattach"

        schema = _load_schema("runtime-unit-meta.v1.schema.json")
        _validate(schema, meta)

        # New runner should load unit.json and see it running.
        runner2 = RuntimeUnitRunner(base_dir=base)
        st = runner2.status("test.reattach")
        assert st.pid == h1.pid
        assert st.state in {"running", "exited"}

        # Stop via the second runner (pid-based path) should not throw.
        runner2.stop("test.reattach")

        deadline = time.time() + 5
        while time.time() < deadline:
            st = runner2.status("test.reattach")
            if st.state != "running":
                break
            time.sleep(0.1)

        st = runner2.status("test.reattach")
        assert st.state in {"exited", "unknown"}
