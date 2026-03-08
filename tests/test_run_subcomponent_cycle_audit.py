from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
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


def test_run_returns_timeout_completed_process() -> None:
    module = _load_module()
    original_run = module.subprocess.run
    original_timeout = module.RUN_TIMEOUT_SECONDS

    def fake_run(*_args, **kwargs):
        raise subprocess.TimeoutExpired(
            cmd=kwargs.get("args", ["git"]),
            timeout=kwargs.get("timeout", 1),
            output="partial-out",
            stderr="partial-err",
        )

    module.subprocess.run = fake_run  # type: ignore[assignment]
    module.RUN_TIMEOUT_SECONDS = 1.0
    try:
        proc = module._run(["git", "status"], cwd=Path("."))
    finally:
        module.subprocess.run = original_run  # type: ignore[assignment]
        module.RUN_TIMEOUT_SECONDS = original_timeout

    assert proc.returncode == 124
    assert "command timed out after" in (proc.stderr or "")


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


def test_probe_merlin_endpoint_now_invalid_url() -> None:
    module = _load_module()
    probe = module._probe_merlin_endpoint_now("not-a-url")
    assert probe["reachable_now"] is False
    assert probe["error"] == "url_invalid"
    assert probe["target"] == ""


def test_probe_merlin_endpoint_now_success(monkeypatch) -> None:
    module = _load_module()

    class _Sock:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    monkeypatch.setattr(
        module.socket,
        "create_connection",
        lambda *_args, **_kwargs: _Sock(),
    )
    probe = module._probe_merlin_endpoint_now(
        "http://127.0.0.1:8001/merlin/operations/capabilities"
    )
    assert probe["reachable_now"] is True
    assert probe["target"] == "127.0.0.1:8001"
    assert probe["error"] == ""


def test_infer_merlin_runtime_available_true_for_successful_live_proof(
    tmp_path: Path,
) -> None:
    module = _load_module()
    artifact = (
        tmp_path / "artifacts" / "diagnostics" / "merlin_live_runtime_proof_latest.json"
    )
    artifact.parent.mkdir(parents=True, exist_ok=True)
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    artifact.write_text(
        json.dumps(
            {
                "generated_at_utc": now_utc,
                "checks": {
                    "health": {"ok": True},
                    "capabilities": {"status_code": 200},
                    "success_flow": {
                        "create_http_status": 200,
                        "signal_http_status": 200,
                        "brief_http_status": 200,
                    },
                },
            }
        ),
        encoding="utf-8",
    )
    assert module._infer_merlin_runtime_available(tmp_path) is True


def test_infer_merlin_runtime_available_false_for_missing_or_invalid_artifact(
    tmp_path: Path,
) -> None:
    module = _load_module()
    assert module._infer_merlin_runtime_available(tmp_path) is False

    artifact = (
        tmp_path / "artifacts" / "diagnostics" / "merlin_live_runtime_proof_latest.json"
    )
    artifact.parent.mkdir(parents=True, exist_ok=True)
    artifact.write_text("{not-json", encoding="utf-8")
    assert module._infer_merlin_runtime_available(tmp_path) is False


def test_infer_merlin_runtime_available_false_for_stale_or_missing_timestamp(
    tmp_path: Path,
) -> None:
    module = _load_module()
    artifact = (
        tmp_path / "artifacts" / "diagnostics" / "merlin_live_runtime_proof_latest.json"
    )
    artifact.parent.mkdir(parents=True, exist_ok=True)

    stale_utc = (datetime.now(timezone.utc) - timedelta(hours=48)).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    base_checks = {
        "health": {"ok": True},
        "capabilities": {"status_code": 200},
        "success_flow": {
            "create_http_status": 200,
            "signal_http_status": 200,
            "brief_http_status": 200,
        },
    }

    artifact.write_text(
        json.dumps({"generated_at_utc": stale_utc, "checks": base_checks}),
        encoding="utf-8",
    )
    assert module._infer_merlin_runtime_available(tmp_path) is False

    artifact.write_text(json.dumps({"checks": base_checks}), encoding="utf-8")
    assert module._infer_merlin_runtime_available(tmp_path) is False


def test_infer_merlin_runtime_available_false_for_future_timestamp(
    tmp_path: Path,
) -> None:
    module = _load_module()
    artifact = (
        tmp_path / "artifacts" / "diagnostics" / "merlin_live_runtime_proof_latest.json"
    )
    artifact.parent.mkdir(parents=True, exist_ok=True)
    future_utc = (datetime.now(timezone.utc) + timedelta(minutes=30)).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    artifact.write_text(
        json.dumps(
            {
                "generated_at_utc": future_utc,
                "checks": {
                    "health": {"ok": True},
                    "capabilities": {"status_code": 200},
                    "success_flow": {
                        "create_http_status": 200,
                        "signal_http_status": 200,
                        "brief_http_status": 200,
                    },
                },
            }
        ),
        encoding="utf-8",
    )
    assert module._infer_merlin_runtime_available(tmp_path) is False


def test_infer_merlin_runtime_available_respects_max_age_override(
    tmp_path: Path,
    monkeypatch,
) -> None:
    module = _load_module()
    artifact = (
        tmp_path / "artifacts" / "diagnostics" / "merlin_live_runtime_proof_latest.json"
    )
    artifact.parent.mkdir(parents=True, exist_ok=True)
    old_utc = (datetime.now(timezone.utc) - timedelta(hours=48)).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    payload = {
        "generated_at_utc": old_utc,
        "checks": {
            "health": {"ok": True},
            "capabilities": {"status_code": 200},
            "success_flow": {
                "create_http_status": 200,
                "signal_http_status": 200,
                "brief_http_status": 200,
            },
        },
    }
    artifact.write_text(json.dumps(payload), encoding="utf-8")

    assert module._infer_merlin_runtime_available(tmp_path) is False

    monkeypatch.setenv("AAS_MERLIN_LIVE_PROOF_MAX_AGE_HOURS", "72")
    assert module._infer_merlin_runtime_available(tmp_path) is True


def test_merlin_live_proof_max_age_hours_invalid_values_fallback(monkeypatch) -> None:
    module = _load_module()
    monkeypatch.setenv("AAS_MERLIN_LIVE_PROOF_MAX_AGE_HOURS", "not-a-number")
    assert module._merlin_live_proof_max_age_hours() == 6.0
    monkeypatch.setenv("AAS_MERLIN_LIVE_PROOF_MAX_AGE_HOURS", "-5")
    assert module._merlin_live_proof_max_age_hours() == 6.0


def test_infer_merlin_runtime_context_reports_reason_for_stale_artifact(
    tmp_path: Path,
) -> None:
    module = _load_module()
    artifact = (
        tmp_path / "artifacts" / "diagnostics" / "merlin_live_runtime_proof_latest.json"
    )
    artifact.parent.mkdir(parents=True, exist_ok=True)
    stale_utc = (datetime.now(timezone.utc) - timedelta(hours=48)).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    artifact.write_text(
        json.dumps(
            {
                "generated_at_utc": stale_utc,
                "checks": {
                    "health": {"ok": True},
                    "capabilities": {"status_code": 200},
                    "success_flow": {
                        "create_http_status": 200,
                        "signal_http_status": 200,
                        "brief_http_status": 200,
                    },
                },
            }
        ),
        encoding="utf-8",
    )
    context = module._infer_merlin_runtime_context(tmp_path)
    assert context["available"] is False
    assert context["merlin_runtime_available"] is False
    assert context["reason"] == "artifact_stale"
    assert context["generated_at_utc"] == stale_utc


def test_infer_merlin_runtime_context_has_contract_keys(tmp_path: Path) -> None:
    module = _load_module()
    context = module._infer_merlin_runtime_context(tmp_path)
    assert set(context.keys()) == {
        "available",
        "merlin_runtime_available",
        "availability_basis",
        "reason",
        "artifact",
        "generated_at_utc",
        "max_age_hours",
        "endpoint_reachable_now",
        "endpoint_probe_target",
        "endpoint_probe_error",
        "endpoint_probe_checked_at_utc",
    }
    assert context["available"] is False
    assert context["merlin_runtime_available"] is False
    assert context["availability_basis"] == "fresh_artifact_checks"
    assert context["reason"] == "artifact_missing"
    assert isinstance(context["endpoint_reachable_now"], bool)
    assert isinstance(context["endpoint_probe_target"], str)
    assert isinstance(context["endpoint_probe_error"], str)
    assert isinstance(context["endpoint_probe_checked_at_utc"], str)


def test_main_writes_runtime_context_to_json_and_markdown(tmp_path: Path) -> None:
    module = _load_module()
    root = tmp_path / "repo"
    root.mkdir(parents=True)
    json_out = tmp_path / "audit.json"
    md_out = tmp_path / "audit.md"

    module._build_components = lambda _root: []  # type: ignore[attr-defined]
    module._infer_merlin_runtime_context = lambda _root: {  # type: ignore[attr-defined]
        "available": True,
        "merlin_runtime_available": True,
        "availability_basis": "fresh_artifact_checks",
        "reason": "ok",
        "artifact": str(
            root / "artifacts" / "diagnostics" / "merlin_live_runtime_proof_latest.json"
        ),
        "generated_at_utc": "2026-02-21T18:31:02Z",
        "max_age_hours": 6.0,
        "endpoint_reachable_now": False,
        "endpoint_probe_target": "127.0.0.1:8001",
        "endpoint_probe_error": "ConnectionRefusedError",
        "endpoint_probe_checked_at_utc": "2026-02-21T18:31:03Z",
    }

    rc = module.main(
        [
            "--repo-root",
            str(root),
            "--json-out",
            str(json_out),
            "--markdown-out",
            str(md_out),
        ]
    )
    assert rc == 0
    payload = json.loads(json_out.read_text(encoding="utf-8"))
    runtime_context = payload["runtime_context"]
    assert payload["runtime_blocked_component_count"] == 0
    assert payload["runtime_blocked_components"] == []
    assert runtime_context["python_alias_available"] in (True, False)
    assert runtime_context["merlin_live_runtime"]["available"] is True
    assert runtime_context["merlin_live_runtime"]["merlin_runtime_available"] is True
    assert (
        runtime_context["merlin_live_runtime"]["availability_basis"]
        == "fresh_artifact_checks"
    )
    assert runtime_context["merlin_live_runtime"]["endpoint_reachable_now"] is False
    assert runtime_context["merlin_live_runtime"]["reason"] == "ok"
    md_text = md_out.read_text(encoding="utf-8")
    assert "Merlin Live Runtime Context" in md_text
    assert "available=True" in md_text
    assert "basis=fresh_artifact_checks" in md_text
    assert "endpoint_now=False" in md_text
    assert "Runtime Blockers Now: count=0 components=-" in md_text


def test_main_fail_on_runtime_blocked_returns_nonzero(tmp_path: Path) -> None:
    module = _load_module()
    root = tmp_path / "repo"
    root.mkdir(parents=True)
    json_out = tmp_path / "audit.json"
    md_out = tmp_path / "audit.md"

    component = module.ComponentRef(
        name="Maelstrom",
        path=root / "Maelstrom",
        source="submodule",
        git_state=" ",
    )
    module._build_components = lambda _root: [component]  # type: ignore[attr-defined]
    module._infer_merlin_runtime_context = lambda _root: {  # type: ignore[attr-defined]
        "available": True,
        "merlin_runtime_available": True,
        "availability_basis": "fresh_artifact_checks",
        "reason": "ok",
        "artifact": str(
            root / "artifacts" / "diagnostics" / "merlin_live_runtime_proof_latest.json"
        ),
        "generated_at_utc": "2026-02-21T18:31:02Z",
        "max_age_hours": 6.0,
        "endpoint_reachable_now": False,
        "endpoint_probe_target": "127.0.0.1:8001",
        "endpoint_probe_error": "ConnectionRefusedError",
        "endpoint_probe_checked_at_utc": "2026-02-21T18:31:03Z",
    }
    module._collect_component = lambda *_args, **_kwargs: {  # type: ignore[attr-defined]
        "name": "Maelstrom",
        "path": str(root / "Maelstrom"),
        "source": "submodule",
        "git_state": " ",
        "branch": "main",
        "head": "abcd123",
        "dirty_entries": 0,
        "todo_like_hits": 0,
        "next_pass_hits": 0,
        "latest_cp6_doc": None,
        "risk_lines": [
            "Local Merlin capabilities endpoint is currently offline from this repo context."
        ],
        "merlin_runtime_blocked_now": True,
        "runtime_context": {
            "merlin_runtime_available": True,
            "availability_basis": "fresh_artifact_checks",
            "endpoint_reachable_now": False,
        },
        "priority_breakdown": {
            "dirty_entries": 0,
            "todo_like_bucket": 0,
            "next_pass_bucket": 0,
            "risk_lines_bonus": 10,
            "runtime_blocked_bonus": 15,
        },
        "priority_reasons": ["risk_lines_present", "runtime_blocked_now"],
        "cycle_priority": 15,
    }

    rc = module.main(
        [
            "--repo-root",
            str(root),
            "--json-out",
            str(json_out),
            "--markdown-out",
            str(md_out),
            "--fail-on-runtime-blocked",
        ]
    )
    assert rc == 2
    payload = json.loads(json_out.read_text(encoding="utf-8"))
    assert payload["runtime_blocked_component_count"] == 1
    assert payload["runtime_blocked_components"] == ["Maelstrom"]
    assert payload["prioritized_queue"][0]["merlin_runtime_blocked_now"] is True
    md_text = md_out.read_text(encoding="utf-8")
    assert "Runtime Blockers Now: count=1 components=Maelstrom" in md_text


def test_collect_component_filters_stale_offline_risk_when_merlin_live(
    tmp_path: Path,
) -> None:
    module = _load_module()
    cp6 = tmp_path / "docs" / "research" / "CHIMERA_V2_CP6_TEST.md"
    cp6.parent.mkdir(parents=True, exist_ok=True)
    cp6.write_text(
        "# CP6\n\n"
        "RISKS_AND_NEXT_PASS\n"
        "- Local Merlin capabilities endpoint is currently offline from this repo context.\n"
        "- Keep deterministic fallback mapping active.\n",
        encoding="utf-8",
    )

    module._git_read = lambda *_args, **_kwargs: ""  # type: ignore[attr-defined]
    module._rg_line_count = lambda *_args, **_kwargs: 0  # type: ignore[attr-defined]
    module._latest_cp6_doc = lambda _path: cp6  # type: ignore[attr-defined]

    component = module.ComponentRef(
        name="Maelstrom",
        path=tmp_path,
        source="submodule",
        git_state=" ",
    )
    payload = module._collect_component(
        component,
        python_alias_available=True,
        merlin_runtime_available=True,
        merlin_runtime_basis="live_probe",
    )
    assert payload["risk_lines"] == ["Keep deterministic fallback mapping active."]


def test_collect_component_filters_offline_risk_when_runtime_is_artifact_based(
    tmp_path: Path,
) -> None:
    module = _load_module()
    cp6 = tmp_path / "docs" / "research" / "CHIMERA_V2_CP6_TEST.md"
    cp6.parent.mkdir(parents=True, exist_ok=True)
    cp6.write_text(
        "# CP6\n\n"
        "RISKS_AND_NEXT_PASS\n"
        "- Local Merlin capabilities endpoint is currently offline from this repo context.\n"
        "- Keep deterministic fallback mapping active.\n",
        encoding="utf-8",
    )

    module._git_read = lambda *_args, **_kwargs: ""  # type: ignore[attr-defined]
    module._rg_line_count = lambda *_args, **_kwargs: 0  # type: ignore[attr-defined]
    module._latest_cp6_doc = lambda _path: cp6  # type: ignore[attr-defined]

    component = module.ComponentRef(
        name="Maelstrom",
        path=tmp_path,
        source="submodule",
        git_state=" ",
    )
    payload = module._collect_component(
        component,
        python_alias_available=True,
        merlin_runtime_available=True,
        merlin_runtime_basis="fresh_artifact_checks",
    )
    assert payload["risk_lines"] == ["Keep deterministic fallback mapping active."]


def test_collect_component_filters_offline_risk_when_endpoint_currently_reachable(
    tmp_path: Path,
) -> None:
    module = _load_module()
    cp6 = tmp_path / "docs" / "research" / "CHIMERA_V2_CP6_TEST.md"
    cp6.parent.mkdir(parents=True, exist_ok=True)
    cp6.write_text(
        "# CP6\n\n"
        "RISKS_AND_NEXT_PASS\n"
        "- Local Merlin capabilities endpoint is currently offline from this repo context.\n"
        "- Keep deterministic fallback mapping active.\n",
        encoding="utf-8",
    )

    module._git_read = lambda *_args, **_kwargs: ""  # type: ignore[attr-defined]
    module._rg_line_count = lambda *_args, **_kwargs: 0  # type: ignore[attr-defined]
    module._latest_cp6_doc = lambda _path: cp6  # type: ignore[attr-defined]

    component = module.ComponentRef(
        name="Maelstrom",
        path=tmp_path,
        source="submodule",
        git_state=" ",
    )
    payload = module._collect_component(
        component,
        python_alias_available=True,
        merlin_runtime_available=True,
        merlin_runtime_basis="fresh_artifact_checks",
        merlin_endpoint_reachable_now=True,
    )
    assert payload["risk_lines"] == ["Keep deterministic fallback mapping active."]


def test_collect_component_filters_offline_risk_when_endpoint_reachable_even_if_runtime_not_available(
    tmp_path: Path,
) -> None:
    module = _load_module()
    cp6 = tmp_path / "docs" / "research" / "CHIMERA_V2_CP6_TEST.md"
    cp6.parent.mkdir(parents=True, exist_ok=True)
    cp6.write_text(
        "# CP6\n\n"
        "RISKS_AND_NEXT_PASS\n"
        "- Local Merlin capabilities endpoint is currently offline from this repo context.\n"
        "- Keep deterministic fallback mapping active.\n",
        encoding="utf-8",
    )

    module._git_read = lambda *_args, **_kwargs: ""  # type: ignore[attr-defined]
    module._rg_line_count = lambda *_args, **_kwargs: 0  # type: ignore[attr-defined]
    module._latest_cp6_doc = lambda _path: cp6  # type: ignore[attr-defined]

    component = module.ComponentRef(
        name="Maelstrom",
        path=tmp_path,
        source="submodule",
        git_state=" ",
    )
    payload = module._collect_component(
        component,
        python_alias_available=True,
        merlin_runtime_available=False,
        merlin_runtime_basis="fresh_artifact_checks",
        merlin_endpoint_reachable_now=True,
    )
    assert payload["risk_lines"] == ["Keep deterministic fallback mapping active."]


def test_collect_component_keeps_offline_risk_when_merlin_not_live(
    tmp_path: Path,
) -> None:
    module = _load_module()
    cp6 = tmp_path / "docs" / "research" / "CHIMERA_V2_CP6_TEST.md"
    cp6.parent.mkdir(parents=True, exist_ok=True)
    cp6.write_text(
        "# CP6\n\n"
        "RISKS_AND_NEXT_PASS\n"
        "- Local Merlin capabilities endpoint is currently offline from this repo context.\n"
        "- Keep deterministic fallback mapping active.\n",
        encoding="utf-8",
    )

    module._git_read = lambda *_args, **_kwargs: ""  # type: ignore[attr-defined]
    module._rg_line_count = lambda *_args, **_kwargs: 0  # type: ignore[attr-defined]
    module._latest_cp6_doc = lambda _path: cp6  # type: ignore[attr-defined]

    component = module.ComponentRef(
        name="Maelstrom",
        path=tmp_path,
        source="submodule",
        git_state=" ",
    )
    payload = module._collect_component(
        component,
        python_alias_available=True,
        merlin_runtime_available=False,
    )
    assert payload["risk_lines"] == [
        "Local Merlin capabilities endpoint is currently offline from this repo context.",
        "Keep deterministic fallback mapping active.",
    ]


def test_collect_component_marks_runtime_blocked_now_and_boosts_priority(
    tmp_path: Path,
) -> None:
    module = _load_module()
    cp6 = tmp_path / "docs" / "research" / "CHIMERA_V2_CP6_TEST.md"
    cp6.parent.mkdir(parents=True, exist_ok=True)
    cp6.write_text(
        "# CP6\n\n"
        "RISKS_AND_NEXT_PASS\n"
        "- Local Merlin capabilities endpoint is currently offline from this repo context.\n",
        encoding="utf-8",
    )

    module._git_read = lambda *_args, **_kwargs: ""  # type: ignore[attr-defined]
    module._rg_line_count = lambda *_args, **_kwargs: 0  # type: ignore[attr-defined]
    module._latest_cp6_doc = lambda _path: cp6  # type: ignore[attr-defined]

    component = module.ComponentRef(
        name="Maelstrom",
        path=tmp_path,
        source="submodule",
        git_state=" ",
    )
    payload = module._collect_component(
        component,
        python_alias_available=True,
        merlin_runtime_available=False,
        merlin_runtime_basis="fresh_artifact_checks",
        merlin_endpoint_reachable_now=False,
    )
    assert payload["merlin_runtime_blocked_now"] is True
    assert payload["cycle_priority"] == 25
    assert payload["priority_breakdown"] == {
        "dirty_entries": 0,
        "todo_like_bucket": 0,
        "next_pass_bucket": 0,
        "risk_lines_bonus": 10,
        "runtime_blocked_bonus": 15,
    }
    assert payload["runtime_context"] == {
        "merlin_runtime_available": False,
        "availability_basis": "fresh_artifact_checks",
        "endpoint_reachable_now": False,
    }
    assert payload["priority_reasons"] == ["risk_lines_present", "runtime_blocked_now"]


def test_collect_component_clears_runtime_blocked_now_when_endpoint_reachable(
    tmp_path: Path,
) -> None:
    module = _load_module()
    cp6 = tmp_path / "docs" / "research" / "CHIMERA_V2_CP6_TEST.md"
    cp6.parent.mkdir(parents=True, exist_ok=True)
    cp6.write_text(
        "# CP6\n\n"
        "RISKS_AND_NEXT_PASS\n"
        "- Local Merlin capabilities endpoint is currently offline from this repo context.\n",
        encoding="utf-8",
    )

    module._git_read = lambda *_args, **_kwargs: ""  # type: ignore[attr-defined]
    module._rg_line_count = lambda *_args, **_kwargs: 0  # type: ignore[attr-defined]
    module._latest_cp6_doc = lambda _path: cp6  # type: ignore[attr-defined]

    component = module.ComponentRef(
        name="Maelstrom",
        path=tmp_path,
        source="submodule",
        git_state=" ",
    )
    payload = module._collect_component(
        component,
        python_alias_available=True,
        merlin_runtime_available=False,
        merlin_runtime_basis="fresh_artifact_checks",
        merlin_endpoint_reachable_now=True,
    )
    assert payload["merlin_runtime_blocked_now"] is False
    assert payload["cycle_priority"] == 0
    assert payload["priority_breakdown"] == {
        "dirty_entries": 0,
        "todo_like_bucket": 0,
        "next_pass_bucket": 0,
        "risk_lines_bonus": 0,
        "runtime_blocked_bonus": 0,
    }
    assert payload["runtime_context"] == {
        "merlin_runtime_available": False,
        "availability_basis": "fresh_artifact_checks",
        "endpoint_reachable_now": True,
    }
    assert payload["priority_reasons"] == []


def test_collect_component_clears_runtime_blocked_now_when_runtime_artifact_fresh(
    tmp_path: Path,
) -> None:
    module = _load_module()
    cp6 = tmp_path / "docs" / "research" / "CHIMERA_V2_CP6_TEST.md"
    cp6.parent.mkdir(parents=True, exist_ok=True)
    cp6.write_text(
        "# CP6\n\n"
        "RISKS_AND_NEXT_PASS\n"
        "- Local Merlin capabilities endpoint is currently offline from this repo context.\n",
        encoding="utf-8",
    )

    module._git_read = lambda *_args, **_kwargs: ""  # type: ignore[attr-defined]
    module._rg_line_count = lambda *_args, **_kwargs: 0  # type: ignore[attr-defined]
    module._latest_cp6_doc = lambda _path: cp6  # type: ignore[attr-defined]

    component = module.ComponentRef(
        name="Maelstrom",
        path=tmp_path,
        source="submodule",
        git_state=" ",
    )
    payload = module._collect_component(
        component,
        python_alias_available=True,
        merlin_runtime_available=True,
        merlin_runtime_basis="fresh_artifact_checks",
        merlin_endpoint_reachable_now=False,
    )
    assert payload["merlin_runtime_blocked_now"] is False
    assert payload["cycle_priority"] == 0
    assert payload["priority_breakdown"] == {
        "dirty_entries": 0,
        "todo_like_bucket": 0,
        "next_pass_bucket": 0,
        "risk_lines_bonus": 0,
        "runtime_blocked_bonus": 0,
    }
    assert payload["runtime_context"] == {
        "merlin_runtime_available": True,
        "availability_basis": "fresh_artifact_checks",
        "endpoint_reachable_now": False,
    }
    assert payload["priority_reasons"] == []


def test_main_includes_component_runtime_context_and_priority_fields(
    tmp_path: Path,
) -> None:
    module = _load_module()
    root = tmp_path / "repo"
    root.mkdir(parents=True)
    json_out = tmp_path / "audit.json"
    md_out = tmp_path / "audit.md"

    component = module.ComponentRef(
        name="Maelstrom",
        path=root / "Maelstrom",
        source="submodule",
        git_state=" ",
    )
    module._build_components = lambda _root: [component]  # type: ignore[attr-defined]
    module._infer_merlin_runtime_context = lambda _root: {  # type: ignore[attr-defined]
        "available": True,
        "merlin_runtime_available": True,
        "availability_basis": "fresh_artifact_checks",
        "reason": "ok",
        "artifact": str(
            root / "artifacts" / "diagnostics" / "merlin_live_runtime_proof_latest.json"
        ),
        "generated_at_utc": "2026-02-21T18:31:02Z",
        "max_age_hours": 6.0,
        "endpoint_reachable_now": False,
        "endpoint_probe_target": "127.0.0.1:8001",
        "endpoint_probe_error": "ConnectionRefusedError",
        "endpoint_probe_checked_at_utc": "2026-02-21T18:31:03Z",
    }
    module._collect_component = lambda *_args, **_kwargs: {  # type: ignore[attr-defined]
        "name": "Maelstrom",
        "path": str(root / "Maelstrom"),
        "source": "submodule",
        "git_state": " ",
        "branch": "main",
        "head": "abcd123",
        "dirty_entries": 7,
        "todo_like_hits": 12,
        "next_pass_hits": 9,
        "latest_cp6_doc": None,
        "risk_lines": ["Keep deterministic fallback mapping active."],
        "merlin_runtime_blocked_now": False,
        "runtime_context": {
            "merlin_runtime_available": True,
            "availability_basis": "fresh_artifact_checks",
            "endpoint_reachable_now": False,
        },
        "priority_breakdown": {
            "dirty_entries": 7,
            "todo_like_bucket": 2,
            "next_pass_bucket": 3,
            "risk_lines_bonus": 10,
            "runtime_blocked_bonus": 0,
        },
        "priority_reasons": [
            "dirty_entries=7",
            "todo_like_bucket=2",
            "next_pass_bucket=3",
            "risk_lines_present",
        ],
        "cycle_priority": 22,
    }

    rc = module.main(
        [
            "--repo-root",
            str(root),
            "--json-out",
            str(json_out),
            "--markdown-out",
            str(md_out),
        ]
    )
    assert rc == 0
    payload = json.loads(json_out.read_text(encoding="utf-8"))
    comp = payload["components"][0]
    assert comp["runtime_context"]["merlin_runtime_available"] is True
    assert comp["runtime_context"]["availability_basis"] == "fresh_artifact_checks"
    assert comp["runtime_context"]["endpoint_reachable_now"] is False
    assert comp["priority_breakdown"] == {
        "dirty_entries": 7,
        "todo_like_bucket": 2,
        "next_pass_bucket": 3,
        "risk_lines_bonus": 10,
        "runtime_blocked_bonus": 0,
    }
    assert comp["priority_reasons"] == [
        "dirty_entries=7",
        "todo_like_bucket=2",
        "next_pass_bucket=3",
        "risk_lines_present",
    ]
    queue = payload["prioritized_queue"][0]
    assert queue["priority_breakdown"]["todo_like_bucket"] == 2
    assert queue["priority_reasons"] == [
        "dirty_entries=7",
        "todo_like_bucket=2",
        "next_pass_bucket=3",
        "risk_lines_present",
    ]
    assert queue["runtime_context"]["endpoint_reachable_now"] is False


def test_normalize_risk_lines_filters_python_alias_mismatch_when_available() -> None:
    module = _load_module()
    lines = [
        "Environment mismatch risk: required exact `python` command strings still fail because python binary is unavailable; local verification requires `python3`.",
        "Keep fallback branch validation in place.",
    ]
    normalized = module._normalize_risk_lines(lines, python_alias_available=True)
    assert normalized == ["Keep fallback branch validation in place."]


def test_normalize_risk_lines_keeps_python_alias_mismatch_when_unavailable() -> None:
    module = _load_module()
    lines = [
        "Environment mismatch risk: required exact `python` command strings still fail because python binary is unavailable; local verification requires `python3`.",
    ]
    normalized = module._normalize_risk_lines(lines, python_alias_available=False)
    assert normalized == lines
