from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from zipfile import ZipFile

import pytest


def _load_module(repo_root: Path):
    script = repo_root / "scripts" / "windows" / "verify_release_bundle.py"
    spec = importlib.util.spec_from_file_location("verify_release_bundle", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _write_release_files(tmp_path: Path, mod, *, sha_override: str = "") -> dict:
    runtime_zip = tmp_path / "AASHubRuntime-1.2.3-windows-x64.zip"
    with ZipFile(runtime_zip, "w") as zf:
        zf.writestr("VERSION", "1.2.3")
        zf.writestr("hub.py", "print('ok')")

    installer = tmp_path / "AASHubSetup-1.2.3-windows-x64.exe"
    installer.write_bytes(b"installer-binary")

    sha_value = sha_override or mod.sha256_file(runtime_zip)
    manifest = {
        "schema": "aas-release-manifest/v1",
        "version": "1.2.3",
        "assets": {
            "windows-x64": {
                "url": "https://example.com/AASHubRuntime-1.2.3-windows-x64.zip",
                "sha256": sha_value,
                "size_bytes": runtime_zip.stat().st_size,
            }
        },
        "signatures": [
            {"algorithm": "ed25519", "key_id": "aas-release-key-1", "signature": "AA=="}
        ],
    }

    manifest_path = tmp_path / "manifest-1.2.3-stable.json"
    channel_manifest_path = tmp_path / "manifest-stable.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    channel_manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    key_ring = {
        "schema": "aas-release-key-ring/v1",
        "keys": [
            {
                "key_id": "aas-release-key-1",
                "not_before_utc": "2020-01-01T00:00:00Z",
                "not_after_utc": "2999-01-01T00:00:00Z",
                "revoked": False,
                "public_key_pem": "-----BEGIN PUBLIC KEY-----\nMIIB...\n-----END PUBLIC KEY-----",
            }
        ],
    }
    key_ring_path = tmp_path / "release_public_key_ring.json"
    key_ring_path.write_text(json.dumps(key_ring, indent=2), encoding="utf-8")

    return {
        "runtime_zip": runtime_zip,
        "installer": installer,
        "manifest": manifest_path,
        "channel_manifest": channel_manifest_path,
        "key_ring": key_ring_path,
    }


def test_verify_release_bundle_passes(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    mod = _load_module(repo_root)
    files = _write_release_files(tmp_path, mod)

    result = mod.verify_release_bundle(
        runtime_zip=files["runtime_zip"],
        installer=files["installer"],
        manifest_path=files["manifest"],
        channel_manifest_path=files["channel_manifest"],
        key_ring_path=files["key_ring"],
        asset_id="windows-x64",
        key_id="aas-release-key-1",
    )
    assert result["ok"] is True
    assert result["version"] == "1.2.3"


def test_verify_release_bundle_detects_sha_mismatch(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    mod = _load_module(repo_root)
    files = _write_release_files(tmp_path, mod, sha_override="00" * 32)

    with pytest.raises(ValueError, match="sha mismatch"):
        mod.verify_release_bundle(
            runtime_zip=files["runtime_zip"],
            installer=files["installer"],
            manifest_path=files["manifest"],
            channel_manifest_path=files["channel_manifest"],
            key_ring_path=files["key_ring"],
            asset_id="windows-x64",
            key_id="aas-release-key-1",
        )
