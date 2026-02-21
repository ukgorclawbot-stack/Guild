from __future__ import annotations

import importlib.util
from pathlib import Path
from zipfile import ZipFile


def _load_module(repo_root: Path):
    script = repo_root / "scripts" / "windows" / "build_aas_inno_installer.py"
    spec = importlib.util.spec_from_file_location("build_aas_inno_installer", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_stage_runtime_payload_extracts_archive(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    mod = _load_module(repo_root)

    runtime_zip = tmp_path / "runtime.zip"
    with ZipFile(runtime_zip, "w") as zf:
        zf.writestr("scripts/windows/start_aas_orchestrator_runtime.ps1", "# startup")
        zf.writestr("hub.py", "print('ok')")

    payload_root = mod.stage_runtime_payload(runtime_zip, tmp_path / "staging")
    assert (
        payload_root / "scripts/windows/start_aas_orchestrator_runtime.ps1"
    ).exists()
    assert (payload_root / "hub.py").exists()


def test_render_inno_script_includes_update_registration_when_manifest_set(
    tmp_path: Path,
) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    mod = _load_module(repo_root)

    script = mod.render_inno_script(
        app_name="AAS Hub",
        publisher="AAS",
        version="1.2.3",
        source_dir=tmp_path / "source",
        output_dir=tmp_path / "out",
        output_base_filename="AASHubSetup-1.2.3-windows-x64",
        channel="stable",
        asset_id="windows-x64",
        manifest_url="https://example.com/manifest-stable.json",
        public_key="",
        public_key_ring="https://example.com/release_public_key_ring.json",
        key_id="aas-release-key-1",
        require_signature=True,
        sign_tool_command="",
    )

    assert "register_aas_update_task.ps1" in script
    assert "-PublicKeyRing" in script
    assert "-RequireSignature" in script
    assert "[UninstallRun]" in script
    assert "uninstall_aas_scheduled_tasks.ps1" in script


def test_render_inno_script_skips_update_registration_without_manifest(
    tmp_path: Path,
) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    mod = _load_module(repo_root)

    script = mod.render_inno_script(
        app_name="AAS Hub",
        publisher="AAS",
        version="1.2.3",
        source_dir=tmp_path / "source",
        output_dir=tmp_path / "out",
        output_base_filename="AASHubSetup-1.2.3-windows-x64",
        channel="stable",
        asset_id="windows-x64",
        manifest_url="",
        public_key="",
        public_key_ring="",
        key_id="",
        require_signature=False,
        sign_tool_command="",
    )

    assert "register_aas_orchestrator_startup_task.ps1" in script
    assert "register_aas_update_task.ps1" not in script
    assert "uninstall_aas_scheduled_tasks.ps1" in script


def test_render_inno_script_includes_sign_tool_when_provided(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    mod = _load_module(repo_root)

    script = mod.render_inno_script(
        app_name="AAS Hub",
        publisher="AAS",
        version="1.2.3",
        source_dir=tmp_path / "source",
        output_dir=tmp_path / "out",
        output_base_filename="AASHubSetup-1.2.3-windows-x64",
        channel="stable",
        asset_id="windows-x64",
        manifest_url="",
        public_key="",
        public_key_ring="",
        key_id="",
        require_signature=False,
        sign_tool_command='signtool sign /fd SHA256 /tr "http://timestamp.digicert.com" $f',
    )

    assert "SignTool=signtool sign" in script
