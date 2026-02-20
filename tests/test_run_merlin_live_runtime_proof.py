from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


def _load_module():
    root = Path(__file__).resolve().parents[1]
    path = root / "scripts" / "governance" / "run_merlin_live_runtime_proof.py"
    spec = importlib.util.spec_from_file_location("run_merlin_live_runtime_proof", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    original = sys.modules.get("run_merlin_live_runtime_proof")
    sys.modules["run_merlin_live_runtime_proof"] = module
    try:
        spec.loader.exec_module(module)
        return module
    finally:
        if original is None:
            sys.modules.pop("run_merlin_live_runtime_proof", None)
        else:
            sys.modules["run_merlin_live_runtime_proof"] = original


def test_build_operation_envelope_has_required_shape() -> None:
    module = _load_module()
    envelope = module._build_operation_envelope(
        "merlin.research.manager.session.create",
        {"objective": "o"},
        "create",
    )
    assert envelope["schema_name"] == "AAS.OperationEnvelope"
    assert envelope["operation"]["name"] == "merlin.research.manager.session.create"
    assert envelope["payload"]["objective"] == "o"
    assert envelope["operation"]["idempotency_key"].startswith("create-")


def test_extract_error_code_from_operation_payload() -> None:
    module = _load_module()
    code = module._extract_error_code(
        {"payload": {"error": {"code": "VALIDATION_ERROR"}}}
    )
    assert code == "VALIDATION_ERROR"


def test_required_research_ops_present_detection() -> None:
    module = _load_module()
    capabilities = {
        "capabilities": [
            {"name": "merlin.research.manager.session.create"},
            {"name": "merlin.research.manager.sessions.list"},
            {"name": "merlin.research.manager.session.get"},
            {"name": "merlin.research.manager.session.signal.add"},
            {"name": "merlin.research.manager.brief.get"},
        ]
    }
    assert module._required_research_ops_present(capabilities) is True

    missing = {
        "capabilities": [
            {"name": "merlin.research.manager.session.create"},
            {"name": "merlin.research.manager.session.get"},
        ]
    }
    assert module._required_research_ops_present(missing) is False


def test_build_merlin_launch_command_uses_server_entrypoint() -> None:
    module = _load_module()
    command = module._build_merlin_launch_command(["python-custom"])
    assert isinstance(command, list)
    assert len(command) == 2
    assert command[0] == "python-custom"
    assert command[1] == "merlin_api_server.py"


def test_select_managed_python_command_prefers_first_probe_success(
    tmp_path: Path,
) -> None:
    module = _load_module()
    original_probe = module._probe_merlin_runtime_python
    original_os_name = module.os.name
    merlin_dir = tmp_path / "Merlin"
    merlin_dir.mkdir(parents=True, exist_ok=True)
    try:
        module.os.name = "nt"

        def fake_probe(command: list[str], *, merlin_dir: Path) -> bool:
            return command == ["py", "-3.12"]

        setattr(module, "_probe_merlin_runtime_python", fake_probe)
        selected = module._select_managed_python_command(
            merlin_dir=merlin_dir,
            override_executable=None,
        )
        assert selected == ["py", "-3.12"]
    finally:
        setattr(module, "_probe_merlin_runtime_python", original_probe)
        module.os.name = original_os_name


def test_select_managed_python_command_prefers_repo_venv_candidate(
    tmp_path: Path,
) -> None:
    module = _load_module()
    original_probe = module._probe_merlin_runtime_python
    calls: list[list[str]] = []

    merlin_dir = tmp_path / "Merlin"
    venv_python = tmp_path / ".venv_wsl" / "bin" / "python"
    merlin_dir.mkdir(parents=True, exist_ok=True)
    venv_python.parent.mkdir(parents=True, exist_ok=True)
    venv_python.write_text("", encoding="utf-8")

    try:
        def fake_probe(command: list[str], *, merlin_dir: Path) -> bool:
            calls.append(command)
            return True

        setattr(module, "_probe_merlin_runtime_python", fake_probe)
        selected = module._select_managed_python_command(
            merlin_dir=merlin_dir,
            override_executable=None,
        )
        assert selected == [str(venv_python)]
        assert calls[0] == [str(venv_python)]
    finally:
        setattr(module, "_probe_merlin_runtime_python", original_probe)


def test_select_managed_python_command_skips_inaccessible_venv_candidate(
    tmp_path: Path,
    monkeypatch,
) -> None:
    module = _load_module()
    original_probe = module._probe_merlin_runtime_python
    calls: list[list[str]] = []

    merlin_dir = tmp_path / "Merlin"
    good_venv_python = tmp_path / ".venv" / "bin" / "python"
    merlin_dir.mkdir(parents=True, exist_ok=True)
    good_venv_python.parent.mkdir(parents=True, exist_ok=True)
    good_venv_python.write_text("", encoding="utf-8")

    path_cls = type(tmp_path)
    original_exists = path_cls.exists

    def fake_exists(path_obj: Path) -> bool:
        normalized = str(path_obj).replace("\\", "/")
        if normalized.endswith("/.venv_wsl/bin/python"):
            raise OSError(1920, "inaccessible path")
        return bool(original_exists(path_obj))

    monkeypatch.setattr(path_cls, "exists", fake_exists, raising=True)

    try:
        def fake_probe(command: list[str], *, merlin_dir: Path) -> bool:
            calls.append(command)
            return True

        setattr(module, "_probe_merlin_runtime_python", fake_probe)
        selected = module._select_managed_python_command(
            merlin_dir=merlin_dir,
            override_executable=None,
        )
        assert selected == [str(good_venv_python)]
        assert calls[0] == [str(good_venv_python)]
    finally:
        setattr(module, "_probe_merlin_runtime_python", original_probe)
