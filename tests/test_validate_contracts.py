from __future__ import annotations

import json
from pathlib import Path

from scripts.validate_contracts import run_validation


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def test_run_validation_fails_on_invalid_sample_fixture(tmp_path: Path) -> None:
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://aas.local/contracts/demo/v1",
        "type": "object",
        "required": ["schemaName", "schemaVersion", "value"],
        "properties": {
            "schemaName": {"const": "Demo"},
            "schemaVersion": {"const": "1.0.0"},
            "value": {"type": "integer", "minimum": 1},
        },
        "additionalProperties": False,
    }
    sample = {"schemaName": "Demo", "schemaVersion": "1.0.0", "value": 0}

    _write_json(tmp_path / "contracts" / "schema" / "demo.v1.schema.json", schema)
    _write_json(tmp_path / "contracts" / "examples" / "demo.v1.sample.json", sample)

    exit_code = run_validation(
        repo_root=tmp_path,
        include_examples=False,
        include_samples=True,
        schema_glob="contracts/schema/**/*.json",
    )

    assert exit_code == 1
