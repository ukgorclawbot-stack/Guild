from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path


def _load_module():
    root = Path(__file__).resolve().parents[1]
    path = root / "scripts" / "governance" / "validate_ownership_map.py"
    spec = importlib.util.spec_from_file_location("validate_ownership_map", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    original = sys.modules.get("validate_ownership_map")
    sys.modules["validate_ownership_map"] = module
    try:
        spec.loader.exec_module(module)  # type: ignore[assignment]
    finally:
        if original is None:
            sys.modules.pop("validate_ownership_map", None)
        else:
            sys.modules["validate_ownership_map"] = original
    return module


def test_is_non_empty_string() -> None:
    module = _load_module()
    assert module._is_non_empty_string("hello") is True
    assert module._is_non_empty_string(" ") is False
    assert module._is_non_empty_string("") is False
    assert module._is_non_empty_string(None) is False
    assert module._is_non_empty_string(123) is False


def test_evaluate_missing_file(tmp_path: Path) -> None:
    module = _load_module()
    missing_path = tmp_path / "does_not_exist.json"
    result = module.evaluate(tmp_path, missing_path)
    assert result["ok"] is False
    assert any("ownership_map_missing" in err for err in result["errors"])


def test_evaluate_invalid_json(tmp_path: Path) -> None:
    module = _load_module()
    invalid_path = tmp_path / "invalid.json"
    invalid_path.write_text("{not-json", encoding="utf-8")
    result = module.evaluate(tmp_path, invalid_path)
    assert result["ok"] is False
    assert any("ownership_map_invalid_json" in err for err in result["errors"])


def test_evaluate_missing_top_level_keys(tmp_path: Path) -> None:
    module = _load_module()
    map_path = tmp_path / "map.json"
    map_path.write_text("{}", encoding="utf-8")
    result = module.evaluate(tmp_path, map_path)
    assert result["ok"] is False
    assert any("missing_top_level_key:owners" in err for err in result["errors"])
    assert result["checks"]["top_level_keys"] is False


def test_evaluate_invalid_principles(tmp_path: Path) -> None:
    module = _load_module()
    map_path = tmp_path / "map.json"
    payload = {
        "schema_version": "1.0",
        "generated_utc": "2026-02-25T00:00:00Z",
        "description": "desc",
        "principles": [""],
        "owners": {"core": {"label": "c", "responsibility": "r"}},
        "surfaces": {},
        "write_policies": {"w1": {"allowed_roles": ["r1"]}},
        "exceptions": [],
        "enforcement_plan": {},
        "planned_validators": [],
    }
    map_path.write_text(json.dumps(payload), encoding="utf-8")
    result = module.evaluate(tmp_path, map_path)
    assert result["ok"] is False
    assert "principles:all_entries_must_be_non_empty_strings" in result["errors"]


def test_evaluate_invalid_owners(tmp_path: Path) -> None:
    module = _load_module()
    map_path = tmp_path / "map.json"
    payload = {
        "schema_version": "1.0",
        "generated_utc": "2026-02-25T00:00:00Z",
        "description": "desc",
        "principles": ["p1"],
        "owners": {"core": {"label": ""}},
        "surfaces": {},
        "write_policies": {"w1": {"allowed_roles": ["r1"]}},
        "exceptions": [],
        "enforcement_plan": {},
        "planned_validators": [],
    }
    map_path.write_text(json.dumps(payload), encoding="utf-8")
    result = module.evaluate(tmp_path, map_path)
    assert result["ok"] is False
    assert "owners.core.label:expected_non_empty_string" in result["errors"]
    assert "owners.core.responsibility:expected_non_empty_string" in result["errors"]


def test_evaluate_invalid_write_policies(tmp_path: Path) -> None:
    module = _load_module()
    map_path = tmp_path / "map.json"
    payload = {
        "schema_version": "1.0",
        "generated_utc": "2026-02-25T00:00:00Z",
        "description": "desc",
        "principles": ["p1"],
        "owners": {"core": {"label": "c", "responsibility": "r"}},
        "surfaces": {},
        "write_policies": {"w1": {"allowed_roles": [], "required_metadata": [""]}},
        "exceptions": [],
        "enforcement_plan": {},
        "planned_validators": [],
    }
    map_path.write_text(json.dumps(payload), encoding="utf-8")
    result = module.evaluate(tmp_path, map_path)
    assert result["ok"] is False
    assert (
        "write_policies.w1.allowed_roles:expected_non_empty_array" in result["errors"]
    )
    assert (
        "write_policies.w1.required_metadata:expected_array_of_non_empty_strings"
        in result["errors"]
    )


def test_evaluate_valid_payload(tmp_path: Path) -> None:
    module = _load_module()
    map_path = tmp_path / "map.json"
    payload = {
        "schema_version": "1.0",
        "generated_utc": "2026-02-25T00:00:00Z",
        "description": "desc",
        "principles": ["p1"],
        "owners": {"core": {"label": "c", "responsibility": "r"}},
        "surfaces": [
            {
                "id": "s1",
                "path_globs": ["path1"],
                "owner": "core",
                "classification": "canonical",
                "write_policy": "w1",
            }
        ],
        "write_policies": {"w1": {"allowed_roles": ["r1"]}},
        "exceptions": {"requirements": ["req1"]},
        "enforcement_plan": {
            "phase_1": "warn_only",
            "phase_2": "fail_new_violations",
            "phase_3": "fail_all_violations",
        },
        "planned_validators": ["scripts/some_validator.py"],
    }
    map_path.write_text(json.dumps(payload), encoding="utf-8")
    result = module.evaluate(tmp_path, map_path)
    assert result["ok"] is True
    assert result["errors"] == []
    assert result["checks"]["top_level_keys"] is True
    assert result["checks"]["owners"] is True
    assert result["checks"]["write_policies"] is True
