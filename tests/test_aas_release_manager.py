from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from zipfile import ZipFile


def _load_release_manager(repo_root: Path):
    script = repo_root / "scripts" / "windows" / "aas_release_manager.py"
    spec = importlib.util.spec_from_file_location("aas_release_manager", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_check_update_detects_newer_version() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    mod = _load_release_manager(repo_root)
    manifest = {
        "channel": "stable",
        "version": "0.2.0",
        "assets": {
            "windows-x64": {
                "url": "https://example.com/aas.zip",
                "sha256": "abcd",
            }
        },
    }

    payload = mod.check_update(
        manifest,
        current_version="0.1.0",
        channel="stable",
        asset_id="windows-x64",
    )
    assert payload["update_available"] is True
    assert payload["reason"] == "newer_version_available"


def test_stage_update_writes_plan_and_extracts_payload(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    mod = _load_release_manager(repo_root)

    zip_path = tmp_path / "release.zip"
    with ZipFile(zip_path, "w") as zf:
        zf.writestr("AAS Hub.exe", "binary")
        zf.writestr("version.txt", "0.2.0")

    manifest = {
        "channel": "stable",
        "version": "0.2.0",
        "assets": {
            "windows-x64": {
                "url": str(zip_path),
                "sha256": mod.sha256_file(zip_path),
                "size_bytes": zip_path.stat().st_size,
            }
        },
    }

    payload = mod.stage_update(
        manifest,
        asset_id="windows-x64",
        install_root=tmp_path / "install",
        staging_root=tmp_path / "staging",
    )

    assert payload["ok"] is True
    plan_path = Path(payload["plan_path"])
    assert plan_path.exists()
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    assert plan["strategy"] == "apply_on_next_restart"

    payload_root = Path(payload["payload_root"])
    assert (payload_root / "AAS Hub.exe").exists()
    assert (payload_root / "version.txt").exists()
