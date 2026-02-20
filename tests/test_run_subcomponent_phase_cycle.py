from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path


def _load_module():
    root = Path(__file__).resolve().parents[1]
    path = root / "scripts" / "governance" / "run_subcomponent_phase_cycle.py"
    spec = importlib.util.spec_from_file_location(
        "run_subcomponent_phase_cycle",
        path,
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    original = sys.modules.get("run_subcomponent_phase_cycle")
    sys.modules["run_subcomponent_phase_cycle"] = module
    try:
        spec.loader.exec_module(module)
        return module
    finally:
        if original is None:
            sys.modules.pop("run_subcomponent_phase_cycle", None)
        else:
            sys.modules["run_subcomponent_phase_cycle"] = original


def test_discover_components_includes_root(tmp_path: Path) -> None:
    module = _load_module()
    root = tmp_path / "repo"
    root.mkdir(parents=True)
    proc_calls = []

    def fake_run(args, *, cwd):
        proc_calls.append((args, cwd))

        class Proc:
            returncode = 0
            stdout = "+0123456789abcdef AndroidApp (heads/main)\n"
            stderr = ""

        return Proc()

    module._run = fake_run  # type: ignore[attr-defined]
    comps = module._discover_components(root)
    assert comps[0]["name"] == "repo"
    assert any(c["name"] == "AndroidApp" for c in comps)
    assert proc_calls


def test_write_markdown_contains_component_rows(tmp_path: Path) -> None:
    module = _load_module()
    md = tmp_path / "status.md"
    payload = {
        "generated_at_utc": "2026-02-20T00:00:00Z",
        "components": [
            {
                "name": "AAS",
                "status": "PASS",
                "dirty_entries": 1,
                "cp6_doc": "docs/research/CP6.md",
                "next_action": "none",
                "checks": [],
            }
        ],
    }
    module._write_markdown(md, payload=payload)
    text = md.read_text(encoding="utf-8")
    assert "Subcomponent Phase Cycle Status" in text
    assert "| AAS | PASS | 1 | docs/research/CP6.md | none |" in text


def test_json_schema_fields_present_after_main(tmp_path: Path) -> None:
    module = _load_module()
    root = Path(__file__).resolve().parents[1]
    json_out = tmp_path / "phase_cycle.json"
    md_out = tmp_path / "phase_cycle.md"
    rc = module.main(
        [
            "--repo-root",
            str(root),
            "--json-out",
            str(json_out),
            "--markdown-out",
            str(md_out),
            "--skip-merlin-tests",
        ]
    )
    assert rc == 0
    payload = json.loads(json_out.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "aas.subcomponent_phase_cycle.v1"
    assert payload["phase_count"] == 3
    assert "components" in payload


def test_command_record_classifies_missing_dependency() -> None:
    module = _load_module()

    class Proc:
        returncode = 2
        stdout = ""
        stderr = "ModuleNotFoundError: No module named 'jose'"

    record = module._command_record("x", "python -m pytest", Proc())
    assert record["ok"] is False
    assert record["failure_class"] == "missing_dependency"


def test_command_record_classifies_missing_tooling() -> None:
    module = _load_module()

    class Proc:
        returncode = 127
        stdout = ""
        stderr = "/bin/sh: rg: not found"

    record = module._command_record("x", "rg -n x", Proc())
    assert record["ok"] is False
    assert record["failure_class"] == "missing_tooling"


def test_resolve_component_python_prefers_local_venv(tmp_path: Path) -> None:
    module = _load_module()
    venv_python = tmp_path / ".venv" / "bin" / "python"
    venv_python.parent.mkdir(parents=True, exist_ok=True)
    venv_python.write_text("#!/usr/bin/env python3\n", encoding="utf-8")
    resolved = module._resolve_component_python(tmp_path)
    assert resolved.replace("\\", "/").endswith(".venv/bin/python")
