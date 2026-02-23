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


def test_run_validation_include_examples_resolves_aas_local_ref(tmp_path: Path) -> None:
    outer_schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://aas.local/contracts/outer/v1",
        "type": "object",
        "required": ["schemaName", "schemaVersion", "child"],
        "properties": {
            "schemaName": {"const": "Outer"},
            "schemaVersion": {"const": "1.0.0"},
            "child": {"$ref": "https://aas.local/contracts/outer/inner.v1.schema.json"},
        },
        "additionalProperties": False,
    }
    inner_schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://aas.local/contracts/inner/v1",
        "type": "object",
        "required": ["name"],
        "properties": {"name": {"type": "string", "minLength": 1}},
        "additionalProperties": False,
    }
    example = {"schemaName": "Outer", "schemaVersion": "1.0.0", "child": {"name": "ok"}}

    _write_json(tmp_path / "contracts" / "schema" / "outer.v1.schema.json", outer_schema)
    _write_json(tmp_path / "contracts" / "schema" / "inner.v1.schema.json", inner_schema)
    _write_json(tmp_path / "contracts" / "examples" / "outer.v1.example.json", example)

    exit_code = run_validation(
        repo_root=tmp_path,
        include_examples=True,
        include_samples=False,
        schema_glob="contracts/schema/**/*.json",
    )

    assert exit_code == 0


def test_run_validation_unresolved_ref_reports_failure_without_crashing(tmp_path: Path) -> None:
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://aas.local/contracts/broken/v1",
        "type": "object",
        "required": ["schemaName", "schemaVersion", "child"],
        "properties": {
            "schemaName": {"const": "Broken"},
            "schemaVersion": {"const": "1.0.0"},
            "child": {"$ref": "https://aas.local/contracts/broken/missing.v1.schema.json"},
        },
        "additionalProperties": False,
    }
    sample = {"schemaName": "Broken", "schemaVersion": "1.0.0", "child": {}}

    _write_json(tmp_path / "contracts" / "schema" / "broken.v1.schema.json", schema)
    _write_json(tmp_path / "contracts" / "examples" / "broken.v1.sample.json", sample)

    exit_code = run_validation(
        repo_root=tmp_path,
        include_examples=False,
        include_samples=True,
        schema_glob="contracts/schema/**/*.json",
    )

    assert exit_code == 1


def test_run_validation_default_scope_ignores_example_failures(tmp_path: Path) -> None:
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://aas.local/contracts/scope/v1",
        "type": "object",
        "required": ["schemaName", "schemaVersion", "value"],
        "properties": {
            "schemaName": {"const": "Scope"},
            "schemaVersion": {"const": "1.0.0"},
            "value": {"type": "integer", "minimum": 1},
        },
        "additionalProperties": False,
    }
    valid_sample = {"schemaName": "Scope", "schemaVersion": "1.0.0", "value": 2}
    invalid_example = {"schemaName": "Scope", "schemaVersion": "1.0.0", "value": 0}

    _write_json(tmp_path / "contracts" / "schema" / "scope.v1.schema.json", schema)
    _write_json(tmp_path / "contracts" / "examples" / "scope.v1.sample.json", valid_sample)
    _write_json(tmp_path / "contracts" / "examples" / "scope.v1.example.json", invalid_example)

    sample_only = run_validation(
        repo_root=tmp_path,
        include_examples=False,
        include_samples=True,
        schema_glob="contracts/schema/**/*.json",
    )
    with_examples = run_validation(
        repo_root=tmp_path,
        include_examples=True,
        include_samples=True,
        schema_glob="contracts/schema/**/*.json",
    )

    assert sample_only == 0
    assert with_examples == 1
