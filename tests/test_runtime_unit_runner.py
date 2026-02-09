import json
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


def test_runtime_unit_runner_lifecycle():
    from plugins.local_agent_host.runtime_units import (
        RuntimeUnitRunner,
        RuntimeUnitSpec,
    )

    with tempfile.TemporaryDirectory() as temp_dir:
        runner = RuntimeUnitRunner(base_dir=Path(temp_dir))
        spec = RuntimeUnitSpec(
            unit_id="test.sleep",
            command="python",
            args=["-c", "import time; print('start'); time.sleep(5); print('done')"],
            cwd=None,
            env={},
            kill_tree=True,
            job_object=True,
            capture_logs=True,
        )

        handle = runner.run(spec)
        assert handle.unit_id == "test.sleep"
        assert handle.state in {"running", "exited"}

        meta_path = Path(temp_dir) / "test.sleep" / "unit.json"
        assert meta_path.exists()
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        assert meta.get("schemaName") == "RuntimeUnitMeta"
        assert meta.get("schemaVersion") == "1.0.0"
        assert meta.get("unitId") == "test.sleep"
        assert isinstance(meta.get("spec"), dict)

        schema = _load_schema("runtime-unit-meta.v1.schema.json")
        _validate(schema, meta)

        # Ensure status works.
        st = runner.status("test.sleep")
        assert st.unit_id == "test.sleep"
        assert st.log_dir

        # Stop should not throw.
        runner.stop("test.sleep")

        # Allow a short time for the process to exit.
        deadline = time.time() + 3
        while time.time() < deadline:
            st = runner.status("test.sleep")
            if st.state != "running":
                break
            time.sleep(0.1)

        st = runner.status("test.sleep")
        assert st.state in {"exited", "unknown"}
