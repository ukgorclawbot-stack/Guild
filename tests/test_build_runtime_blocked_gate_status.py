from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path


def _load_module():
    root = Path(__file__).resolve().parents[1]
    path = root / "scripts" / "governance" / "build_runtime_blocked_gate_status.py"
    spec = importlib.util.spec_from_file_location(
        "build_runtime_blocked_gate_status",
        path,
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    original = sys.modules.get("build_runtime_blocked_gate_status")
    sys.modules["build_runtime_blocked_gate_status"] = module
    try:
        spec.loader.exec_module(module)  # type: ignore[assignment]
    finally:
        if original is None:
            sys.modules.pop("build_runtime_blocked_gate_status", None)
        else:
            sys.modules["build_runtime_blocked_gate_status"] = original
    return module


def test_build_disabled_payload_marks_check_disabled(tmp_path: Path) -> None:
    module = _load_module()
    audit_path = tmp_path / "audit.json"
    payload = module._build_disabled_payload(audit_path)
    assert payload["enforced"] is False
    assert payload["ok"] is True
    assert payload["runtime_blocked_component_count"] == 0
    assert payload["runtime_blocked_components"] == []
    assert payload["warnings"] == ["runtime blocked gate check disabled"]


def test_build_enabled_payload_report_only_warns_with_blockers(tmp_path: Path) -> None:
    module = _load_module()
    audit_path = tmp_path / "audit.json"
    audit_path.write_text(
        json.dumps(
            {
                "runtime_blocked_component_count": 2,
                "runtime_blocked_components": ["AndroidApp", "Maelstrom"],
            }
        ),
        encoding="utf-8",
    )

    payload = module._build_enabled_payload(
        audit_path=audit_path,
        enforced=False,
        gate_exit=1,
    )
    assert payload["ok"] is True
    assert payload["status"] == "ok"
    assert payload["runtime_blocked_component_count"] == 2
    assert payload["runtime_blocked_components"] == ["AndroidApp", "Maelstrom"]
    assert (
        "runtime blockers present (2) while enforcement is disabled"
        in payload["warnings"]
    )
    assert "subcomponent_cycle_audit_exit_1" in payload["warnings"]


def test_build_enabled_payload_enforced_fails_with_blockers(tmp_path: Path) -> None:
    module = _load_module()
    audit_path = tmp_path / "audit.json"
    audit_path.write_text(
        json.dumps(
            {
                "runtime_blocked_component_count": 1,
                "runtime_blocked_components": ["guild"],
            }
        ),
        encoding="utf-8",
    )

    payload = module._build_enabled_payload(
        audit_path=audit_path,
        enforced=True,
        gate_exit=2,
    )
    assert payload["ok"] is False
    assert payload["status"] == "failed"
    assert payload["reasons"] == ["runtime_blocked_components_present"]


def test_build_enabled_payload_enforced_missing_artifact_fails(tmp_path: Path) -> None:
    module = _load_module()
    audit_path = tmp_path / "missing.json"
    payload = module._build_enabled_payload(
        audit_path=audit_path,
        enforced=True,
        gate_exit=1,
    )
    assert payload["ok"] is False
    assert payload["status"] == "failed"
    assert payload["reasons"] == ["artifact_missing"]


def test_main_writes_enabled_payload(tmp_path: Path, monkeypatch) -> None:
    module = _load_module()
    audit_path = tmp_path / "audit.json"
    out_path = tmp_path / "status.json"
    audit_path.write_text(
        json.dumps(
            {"runtime_blocked_component_count": 0, "runtime_blocked_components": []}
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "build_runtime_blocked_gate_status.py",
            "--out",
            str(out_path),
            "--audit",
            str(audit_path),
            "--gate-exit",
            "0",
        ],
    )
    rc = module.main()
    assert rc == 0
    payload = json.loads(out_path.read_text(encoding="utf-8"))
    assert payload["ok"] is True
    assert payload["runtime_blocked_component_count"] == 0
