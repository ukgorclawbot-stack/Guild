from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


def _load_module():
    root = Path(__file__).resolve().parents[1]
    path = root / "scripts" / "governance" / "run_subcomponent_cycle_audit.py"
    spec = importlib.util.spec_from_file_location(
        "run_subcomponent_cycle_audit",
        path,
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    original = sys.modules.get("run_subcomponent_cycle_audit")
    sys.modules["run_subcomponent_cycle_audit"] = module
    try:
        spec.loader.exec_module(module)
        return module
    finally:
        if original is None:
            sys.modules.pop("run_subcomponent_cycle_audit", None)
        else:
            sys.modules["run_subcomponent_cycle_audit"] = original


def test_parse_submodule_status_extracts_paths(tmp_path: Path) -> None:
    module = _load_module()
    repo_root = tmp_path
    output = (
        "+4d0db0902cb12e3257cbe26eb4f0bbe627cca9ca AndroidApp (heads/main)\n"
        " b58d314fe65b713d7e5497fc382b853b5058afba guild (heads/main)\n"
    )
    refs = module.parse_submodule_status(output, repo_root)
    assert len(refs) == 2
    assert refs[0].name == "AndroidApp"
    assert refs[0].path == repo_root / "AndroidApp"
    assert refs[0].git_state == "+"
    assert refs[1].name == "guild"
    assert refs[1].git_state == " "


def test_risk_lines_from_doc_extracts_bullets(tmp_path: Path) -> None:
    module = _load_module()
    path = tmp_path / "status.md"
    path.write_text(
        "# Sample\n\n"
        "RISKS_AND_NEXT_PASS\n"
        "1. Keep scheduler cadence healthy.\n"
        "- Validate overlap lock on periodic runs.\n"
        "* Confirm report-only mode still emits artifact.\n"
        "\n"
        "## Another Section\n",
        encoding="utf-8",
    )
    lines = module._risk_lines_from_doc(path, 4)
    assert len(lines) == 3
    assert lines[0] == "Keep scheduler cadence healthy."
    assert lines[1] == "Validate overlap lock on periodic runs."
    assert lines[2] == "Confirm report-only mode still emits artifact."

