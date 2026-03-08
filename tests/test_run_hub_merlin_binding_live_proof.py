from __future__ import annotations

import importlib.util
import shutil
import sys
from pathlib import Path


def _load_module():
    root = Path(__file__).resolve().parents[1]
    path = (
        root / "scripts" / "governance" / "run_hub_merlin_binding_live_proof.py"
    )
    spec = importlib.util.spec_from_file_location(
        "run_hub_merlin_binding_live_proof", path
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    original = sys.modules.get("run_hub_merlin_binding_live_proof")
    sys.modules["run_hub_merlin_binding_live_proof"] = module
    try:
        spec.loader.exec_module(module)
        return module
    finally:
        if original is None:
            sys.modules.pop("run_hub_merlin_binding_live_proof", None)
        else:
            sys.modules["run_hub_merlin_binding_live_proof"] = original


def test_select_hub_python_command_prefers_repo_venv(tmp_path: Path) -> None:
    module = _load_module()
    venv_python = tmp_path / ".venv_wsl" / "bin" / "python"
    venv_python.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(sys.executable, venv_python)
    venv_python.chmod(0o755)

    selected = module._select_hub_python_command(
        repo_root=tmp_path,
        override_executable=None,
    )
    assert selected == str(venv_python)


def test_select_hub_python_command_respects_override(tmp_path: Path) -> None:
    module = _load_module()
    selected = module._select_hub_python_command(
        repo_root=tmp_path,
        override_executable="/custom/python",
    )
    assert selected == "/custom/python"


def test_select_hub_python_command_skips_inaccessible_venv_candidate(
    tmp_path: Path,
    monkeypatch,
) -> None:
    module = _load_module()
    good_venv_python = tmp_path / ".venv" / "bin" / "python"
    good_venv_python.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(sys.executable, good_venv_python)
    good_venv_python.chmod(0o755)

    path_cls = type(tmp_path)
    original_exists = path_cls.exists

    def fake_exists(path_obj: Path) -> bool:
        normalized = str(path_obj).replace("\\", "/")
        if normalized.endswith("/.venv_wsl/bin/python"):
            raise OSError(1920, "inaccessible path")
        return bool(original_exists(path_obj))

    monkeypatch.setattr(path_cls, "exists", fake_exists, raising=True)

    selected = module._select_hub_python_command(
        repo_root=tmp_path,
        override_executable=None,
    )
    assert selected == str(good_venv_python)


def test_operation_error_code_extraction() -> None:
    module = _load_module()
    code = module._operation_error_code(
        {"data": {"payload": {"error": {"code": "VALIDATION_ERROR"}}}}
    )
    assert code == "VALIDATION_ERROR"
    assert module._operation_error_code({"data": {"payload": {}}}) is None


def test_extract_session_id_from_create_result() -> None:
    module = _load_module()
    session_id = module._extract_session_id(
        {"data": {"payload": {"session": {"session_id": "abc123"}}}}
    )
    assert session_id == "abc123"
    assert module._extract_session_id({"data": {"payload": {}}}) is None
