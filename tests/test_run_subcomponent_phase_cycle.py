from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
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
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    class Proc:
        stdout = ""
        returncode = 0

    module._run = lambda *_args, **_kwargs: Proc()  # type: ignore[attr-defined]
    components = module._discover_components(repo_root)
    assert components[0]["source"] == "root"
    assert components[0]["name"] == "repo"


def test_write_markdown_contains_component_rows(tmp_path: Path) -> None:
    module = _load_module()
    md = tmp_path / "status.md"
    module._write_markdown(
        md,
        generated_at_utc="2026-02-25T00:00:00Z",
        components=[
            {
                "name": "AAS",
                "status": "PASS",
                "dirty_entries": 1,
                "cp6_doc": "docs/research/CP6.md",
                "next_action": "none",
                "checks": [
                    {
                        "name": "smoke",
                        "command": "python -m pytest -q tests/test_smoke.py",
                        "exit_code": 1,
                        "ok": False,
                        "failure_class": "test_failure",
                        "stdout_tail": "FAILED tests/test_smoke.py::test_x\n1 failed in 0.10s\n",
                        "stderr_tail": "",
                    }
                ],
            }
        ],
    )
    text = md.read_text(encoding="utf-8")
    assert "Subcomponent Phase Cycle Status" in text
    assert "| AAS | PASS | 1 | docs/research/CP6.md | none |" in text
    assert "Failure Class: `test_failure`" in text
    assert "Failure Excerpt: `1 failed in 0.10s`" in text


def test_json_schema_fields_present_after_main(tmp_path: Path) -> None:
    module = _load_module()
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    json_out = tmp_path / "status.json"
    md_out = tmp_path / "status.md"

    class Proc:
        stdout = ""
        returncode = 0

    module._run = lambda *_args, **_kwargs: Proc()  # type: ignore[attr-defined]
    sys.argv = [
        "run_subcomponent_phase_cycle.py",
        "--repo-root",
        str(repo_root),
        "--json-out",
        str(json_out),
        "--markdown-out",
        str(md_out),
    ]
    module.main()
    payload = json.loads(json_out.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "aas.subcomponent_phase_cycle.v1"
    assert payload["phase_count"] == 3
    assert payload["options"]["run_live_merlin_probe"] is False
    assert payload["runtime_context"]["merlin_live_runtime"]["reason"] == "disabled"
    assert (
        payload["runtime_context"]["merlin_live_runtime"]["merlin_runtime_available"]
        is False
    )
    assert "artifact" in payload["runtime_context"]["merlin_live_runtime"]
    assert "components" in payload


def test_command_record_classifies_missing_dependency() -> None:
    module = _load_module()

    class Proc:
        returncode = 1
        stdout = ""
        stderr = "ModuleNotFoundError: No module named 'jose'"

    record = module._command_record("x", "y", Proc())
    assert record["ok"] is False
    assert record["failure_class"] == "missing_dependency"


def test_command_record_classifies_missing_tooling() -> None:
    module = _load_module()

    class Proc:
        returncode = 1
        stdout = ""
        stderr = "python: command not found"

    record = module._command_record("x", "y", Proc())
    assert record["ok"] is False
    assert record["failure_class"] == "missing_tooling"


def test_command_record_classifies_pytest_test_failure_first() -> None:
    module = _load_module()

    class Proc:
        returncode = 1
        stdout = "FAILED tests/test_x.py::test_y\n1 failed in 0.12s\n"
        stderr = "ModuleNotFoundError: No module named 'jose'"

    record = module._command_record("x", "python -m pytest", Proc())
    assert record["ok"] is False
    assert record["failure_class"] == "test_failure"


def test_command_record_classifies_timeout() -> None:
    module = _load_module()

    class Proc:
        returncode = 124
        stdout = ""
        stderr = "command timed out after 3.0 seconds"

    record = module._command_record("x", "python -m pytest -q tests/test_x.py", Proc())
    assert record["ok"] is False
    assert record["failure_class"] == "timeout"


def test_resolve_component_python_prefers_local_venv(tmp_path: Path) -> None:
    module = _load_module()
    if os.name == "nt":
        venv_python = tmp_path / ".venv" / "Scripts" / "python.exe"
    else:
        venv_python = tmp_path / ".venv" / "bin" / "python"
    venv_python.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(sys.executable, venv_python)
    if os.name != "nt":
        venv_python.chmod(0o755)
    resolved = module._resolve_component_python(tmp_path)
    assert Path(resolved).resolve() == venv_python.resolve()


def test_build_parser_accepts_live_merlin_probe_flag() -> None:
    module = _load_module()
    parser = module._build_parser()
    args = parser.parse_args(["--run-live-merlin-probe", "--command-timeout-seconds", "15"])
    assert args.run_live_merlin_probe is True
    assert args.command_timeout_seconds == 15


def test_run_returns_timeout_completed_process() -> None:
    module = _load_module()
    original_run = module.subprocess.run
    original_timeout = module.RUN_TIMEOUT_SECONDS

    def fake_run(*_args, **kwargs):
        raise subprocess.TimeoutExpired(
            cmd=kwargs.get("args", ["python"]),
            timeout=kwargs.get("timeout", 1),
            output="partial-out",
            stderr="partial-err",
        )

    module.subprocess.run = fake_run  # type: ignore[assignment]
    module.RUN_TIMEOUT_SECONDS = 1.0
    try:
        proc = module._run(["python", "-V"], cwd=Path("."))
    finally:
        module.subprocess.run = original_run  # type: ignore[assignment]
        module.RUN_TIMEOUT_SECONDS = original_timeout

    assert proc.returncode == 124
    assert "command timed out after" in (proc.stderr or "")


def test_build_component_status_runs_live_merlin_probe_for_root(tmp_path: Path) -> None:
    module = _load_module()
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    (repo_root / "docs" / "research").mkdir(parents=True)
    (repo_root / "docs" / "research" / "CHIMERA_V2_CP6_TEST.md").write_text("# CP6\n")

    calls: list[list[str]] = []

    class Proc:
        def __init__(self, stdout="", returncode=0):
            self.stdout = stdout
            self.returncode = returncode
            self.stderr = ""

    def fake_run(args, *, cwd):
        del cwd
        calls.append(args)
        if args[:3] == ["git", "rev-parse", "--abbrev-ref"]:
            return Proc(stdout="main\n")
        if args[:3] == ["git", "rev-parse", "--short"]:
            return Proc(stdout="abc123\n")
        if args[:2] == ["git", "status"]:
            return Proc(stdout="")
        return Proc(stdout="ok\n")

    module._run = fake_run  # type: ignore[attr-defined]
    status = module._build_component_status(
        repo_root,
        {"name": "repo", "path": str(repo_root), "source": "root"},
        run_merlin_tests=False,
        run_consumer_smoke=False,
        run_live_merlin_probe=True,
    )
    assert status["status"] == "PASS"
    check_names = [item.get("name") for item in status["checks"]]
    assert "merlin_live_runtime_proof" in check_names
    assert any("run_merlin_live_runtime_proof.py" in " ".join(cmd) for cmd in calls)


def test_build_component_status_skips_live_merlin_probe_when_disabled(
    tmp_path: Path,
) -> None:
    module = _load_module()
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    (repo_root / "docs" / "research").mkdir(parents=True)
    (repo_root / "docs" / "research" / "CHIMERA_V2_CP6_TEST.md").write_text("# CP6\n")

    class Proc:
        def __init__(self, stdout="", returncode=0):
            self.stdout = stdout
            self.returncode = returncode
            self.stderr = ""

    def fake_run(args, *, cwd):
        del cwd
        if args[:3] == ["git", "rev-parse", "--abbrev-ref"]:
            return Proc(stdout="main\n")
        if args[:3] == ["git", "rev-parse", "--short"]:
            return Proc(stdout="abc123\n")
        if args[:2] == ["git", "status"]:
            return Proc(stdout="")
        return Proc(stdout="ok\n")

    module._run = fake_run  # type: ignore[attr-defined]
    status = module._build_component_status(
        repo_root,
        {"name": "repo", "path": str(repo_root), "source": "root"},
        run_merlin_tests=False,
        run_consumer_smoke=False,
        run_live_merlin_probe=False,
    )
    check_names = [item.get("name") for item in status["checks"]]
    assert "merlin_live_runtime_proof" not in check_names


def test_build_component_status_marks_blocked_env_for_missing_dependency_merlin_test(
    tmp_path: Path,
) -> None:
    module = _load_module()
    repo_root = tmp_path / "repo"
    merlin_root = repo_root / "Merlin"
    docs = merlin_root / "docs" / "research"
    tests_dir = merlin_root / "tests"
    docs.mkdir(parents=True, exist_ok=True)
    tests_dir.mkdir(parents=True, exist_ok=True)
    (docs / "CHIMERA_V2_CP6_TEST.md").write_text("# CP6\n", encoding="utf-8")
    (tests_dir / "test_merlin_research_manager.py").write_text(
        "def test_stub():\n    assert True\n", encoding="utf-8"
    )

    class Proc:
        def __init__(self, returncode: int = 0, stdout: str = "", stderr: str = ""):
            self.returncode = returncode
            self.stdout = stdout
            self.stderr = stderr

    def fake_run(args, *, cwd):
        del cwd
        if args[:3] == ["git", "rev-parse", "--abbrev-ref"]:
            return Proc(stdout="main\n")
        if args[:3] == ["git", "rev-parse", "--short"]:
            return Proc(stdout="abc123\n")
        if args[:2] == ["git", "status"]:
            return Proc(stdout="")
        if "-m" in args and "pytest" in args:
            return Proc(
                returncode=2, stderr="ModuleNotFoundError: No module named 'jose'"
            )
        return Proc(stdout="ok\n")

    module._run = fake_run  # type: ignore[attr-defined]
    status = module._build_component_status(
        repo_root,
        {"name": "Merlin", "path": str(merlin_root), "source": "submodule"},
        run_merlin_tests=True,
        run_consumer_smoke=False,
        run_live_merlin_probe=False,
    )
    assert status["status"] == "BLOCKED_ENV"


def test_build_component_status_marks_blocked_for_true_test_failure_merlin_test(
    tmp_path: Path,
) -> None:
    module = _load_module()
    repo_root = tmp_path / "repo"
    merlin_root = repo_root / "Merlin"
    docs = merlin_root / "docs" / "research"
    tests_dir = merlin_root / "tests"
    docs.mkdir(parents=True, exist_ok=True)
    tests_dir.mkdir(parents=True, exist_ok=True)
    (docs / "CHIMERA_V2_CP6_TEST.md").write_text("# CP6\n", encoding="utf-8")
    (tests_dir / "test_merlin_research_manager.py").write_text(
        "def test_stub():\n    assert True\n", encoding="utf-8"
    )

    class Proc:
        def __init__(self, returncode: int = 0, stdout: str = "", stderr: str = ""):
            self.returncode = returncode
            self.stdout = stdout
            self.stderr = stderr

    def fake_run(args, *, cwd):
        del cwd
        if args[:3] == ["git", "rev-parse", "--abbrev-ref"]:
            return Proc(stdout="main\n")
        if args[:3] == ["git", "rev-parse", "--short"]:
            return Proc(stdout="abc123\n")
        if args[:2] == ["git", "status"]:
            return Proc(stdout="")
        if "-m" in args and "pytest" in args:
            return Proc(
                returncode=1,
                stdout="FAILED tests/test_merlin_research_manager.py::test_stub\n1 failed in 0.20s\n",
                stderr="ModuleNotFoundError: No module named 'jose'",
            )
        return Proc(stdout="ok\n")

    module._run = fake_run  # type: ignore[attr-defined]
    status = module._build_component_status(
        repo_root,
        {"name": "Merlin", "path": str(merlin_root), "source": "submodule"},
        run_merlin_tests=True,
        run_consumer_smoke=False,
        run_live_merlin_probe=False,
    )
    assert status["status"] == "BLOCKED"


def test_normalize_risk_lines_filters_python_and_merlin_offline_text() -> None:
    module = _load_module()
    lines = [
        "Environment mismatch risk: python binary is unavailable; local verification requires `python3`.",
        "Local Merlin capabilities endpoint is currently offline from this repo context.",
        "General backend contract risk remains.",
    ]
    normalized = module._normalize_risk_lines(
        lines,
        python_alias_available=True,
        merlin_runtime_available=True,
    )
    assert normalized == ["General backend contract risk remains."]


def test_normalize_risk_lines_keeps_offline_text_when_runtime_not_available() -> None:
    module = _load_module()
    lines = [
        "Local Merlin capabilities endpoint is currently offline from this repo context.",
        "Next pass: stabilize local Merlin process availability.",
    ]
    normalized = module._normalize_risk_lines(
        lines,
        python_alias_available=True,
        merlin_runtime_available=False,
    )
    assert normalized == lines


def test_main_propagates_runtime_availability_after_root_live_probe(
    tmp_path: Path,
) -> None:
    module = _load_module()
    repo_root = tmp_path / "repo"
    repo_root.mkdir(parents=True)
    (repo_root / "guild").mkdir(parents=True)
    json_out = tmp_path / "phase_cycle.json"
    md_out = tmp_path / "phase_cycle.md"

    module._discover_components = lambda _root: [  # type: ignore[attr-defined]
        {"name": "repo", "path": str(repo_root), "source": "root"},
        {"name": "guild", "path": str(repo_root / "guild"), "source": "submodule"},
    ]
    module._load_merlin_live_runtime_proof_metadata = lambda _root: {  # type: ignore[attr-defined]
        "artifact": str(
            repo_root
            / "artifacts"
            / "diagnostics"
            / "merlin_live_runtime_proof_latest.json"
        ),
        "generated_at_utc": "2026-02-22T02:12:05Z",
    }

    calls: list[tuple[str, bool]] = []

    def fake_build_component_status(
        _repo_root,
        component,
        run_merlin_tests,
        run_consumer_smoke,
        run_live_merlin_probe,
        python_alias_available=None,
        merlin_runtime_available=False,
    ):
        del (
            run_merlin_tests,
            run_consumer_smoke,
            run_live_merlin_probe,
            python_alias_available,
        )
        name = component["name"]
        calls.append((name, bool(merlin_runtime_available)))
        checks = []
        if name == "repo":
            checks.append(
                {"name": "merlin_live_runtime_proof", "ok": True, "exit_code": 0}
            )
        return {
            "name": name,
            "path": component["path"],
            "source": "root" if name == "repo" else "submodule",
            "git_state": " ",
            "branch": "main",
            "head": "abc123",
            "dirty_entries": 0,
            "cp6_doc": "docs/research/CHIMERA_V2_CP6_TEST.md",
            "risk_lines": [],
            "checks": checks,
            "status": "PASS",
            "next_action": "none",
        }

    module._build_component_status = fake_build_component_status  # type: ignore[attr-defined]
    rc = module.main(
        [
            "--repo-root",
            str(repo_root),
            "--json-out",
            str(json_out),
            "--markdown-out",
            str(md_out),
            "--skip-merlin-tests",
            "--run-live-merlin-probe",
        ]
    )
    assert rc == 0
    assert calls == [("repo", False), ("guild", True)]
    payload = json.loads(json_out.read_text(encoding="utf-8"))
    assert payload["runtime_context"]["merlin_live_runtime"]["available"] is True
    assert (
        payload["runtime_context"]["merlin_live_runtime"]["merlin_runtime_available"]
        is True
    )
    assert (
        payload["runtime_context"]["merlin_live_runtime"]["availability_basis"]
        == "live_probe"
    )
    assert payload["runtime_context"]["merlin_live_runtime"]["reason"] == "ok"
    assert (
        payload["runtime_context"]["merlin_live_runtime"]["generated_at_utc"]
        == "2026-02-22T02:12:05Z"
    )
    md_text = md_out.read_text(encoding="utf-8")
    assert "Merlin Live Runtime Context" in md_text
    assert "basis=live_probe" in md_text
    assert "generated_at_utc=2026-02-22T02:12:05Z" in md_text


def test_derive_merlin_runtime_context_probe_failed() -> None:
    module = _load_module()
    root_status = {
        "checks": [
            {
                "name": "merlin_live_runtime_proof",
                "ok": False,
                "exit_code": 2,
                "failure_class": "command_failed",
            }
        ]
    }
    ctx = module._derive_merlin_runtime_context(
        root_status=root_status,
        run_live_merlin_probe=True,
    )
    assert ctx["available"] is False
    assert ctx["merlin_runtime_available"] is False
    assert ctx["reason"] == "probe_failed"
    assert ctx["exit_code"] == 2


def test_derive_merlin_runtime_context_has_contract_keys_when_disabled() -> None:
    module = _load_module()
    ctx = module._derive_merlin_runtime_context(
        root_status=None,
        run_live_merlin_probe=False,
        metadata={
            "artifact": "/tmp/merlin_live_runtime_proof_latest.json",
            "generated_at_utc": "2026-02-22T03:17:57Z",
        },
    )
    assert set(ctx.keys()) == {
        "available",
        "merlin_runtime_available",
        "availability_basis",
        "reason",
        "exit_code",
        "failure_class",
        "artifact",
        "generated_at_utc",
    }
    assert ctx["available"] is False
    assert ctx["merlin_runtime_available"] is False
    assert ctx["availability_basis"] == "probe_disabled"
    assert ctx["reason"] == "disabled"


def test_load_merlin_live_runtime_proof_metadata_reads_generated_at(
    tmp_path: Path,
) -> None:
    module = _load_module()
    artifact = (
        tmp_path / "artifacts" / "diagnostics" / "merlin_live_runtime_proof_latest.json"
    )
    artifact.parent.mkdir(parents=True, exist_ok=True)
    artifact.write_text(
        json.dumps({"generated_at_utc": "2026-02-22T02:22:22Z"}),
        encoding="utf-8",
    )
    metadata = module._load_merlin_live_runtime_proof_metadata(tmp_path)
    assert (
        Path(metadata["artifact"])
        .as_posix()
        .endswith("artifacts/diagnostics/merlin_live_runtime_proof_latest.json")
    )
    assert metadata["generated_at_utc"] == "2026-02-22T02:22:22Z"
