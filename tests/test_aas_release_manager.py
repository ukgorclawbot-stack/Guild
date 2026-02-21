from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from zipfile import ZipFile

import pytest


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


def test_manifest_signature_verification(tmp_path: Path) -> None:
    pytest.importorskip("cryptography")
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ed25519

    repo_root = Path(__file__).resolve().parents[1]
    mod = _load_release_manager(repo_root)

    private_key = ed25519.Ed25519PrivateKey.generate()
    public_key = private_key.public_key()
    public_key_path = tmp_path / "release_public.pem"
    public_key_path.write_bytes(
        public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )

    manifest = {
        "schema": "aas-release-manifest/v1",
        "channel": "stable",
        "version": "0.2.0",
        "assets": {
            "windows-x64": {
                "url": "https://example.com/aas.zip",
                "sha256": "abcd",
            }
        },
    }
    payload = mod.canonical_manifest_bytes(manifest)
    signature = private_key.sign(payload)
    import base64

    manifest["signatures"] = [
        {
            "algorithm": "ed25519",
            "key_id": "unit-test",
            "signature": base64.b64encode(signature).decode("ascii"),
        }
    ]

    verified = mod.verify_manifest_signature(
        manifest,
        public_key_path=public_key_path,
        key_id="unit-test",
        require_signature=True,
    )
    assert verified["verified"] is True


def test_apply_staged_update_rolls_back_on_health_failure(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    mod = _load_release_manager(repo_root)

    install_root = tmp_path / "install"
    install_root.mkdir(parents=True, exist_ok=True)
    (install_root / "version.txt").write_text("old", encoding="utf-8")

    zip_path = tmp_path / "release.zip"
    with ZipFile(zip_path, "w") as zf:
        zf.writestr("version.txt", "new")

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
    staged = mod.stage_update(
        manifest,
        asset_id="windows-x64",
        install_root=install_root,
        staging_root=tmp_path / "staging",
    )

    applied = mod.apply_staged_update(
        Path(staged["plan_path"]),
        health_command=[sys.executable, "-c", "import sys; sys.exit(1)"],
        health_timeout_seconds=5.0,
    )
    assert applied["ok"] is False
    assert applied["rollback_ok"] is True
    assert (install_root / "version.txt").read_text(encoding="utf-8") == "old"


def test_manifest_signature_verification_with_key_ring(tmp_path: Path) -> None:
    pytest.importorskip("cryptography")
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ed25519

    repo_root = Path(__file__).resolve().parents[1]
    mod = _load_release_manager(repo_root)

    private_key = ed25519.Ed25519PrivateKey.generate()
    public_key = private_key.public_key()
    public_key_pem = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("utf-8")

    manifest = {
        "schema": "aas-release-manifest/v1",
        "channel": "stable",
        "version": "0.2.0",
        "assets": {
            "windows-x64": {
                "url": "https://example.com/aas.zip",
                "sha256": "abcd",
            }
        },
    }
    payload = mod.canonical_manifest_bytes(manifest)
    signature = private_key.sign(payload)
    import base64

    manifest["signatures"] = [
        {
            "algorithm": "ed25519",
            "key_id": "unit-test-ring",
            "signature": base64.b64encode(signature).decode("ascii"),
        }
    ]

    key_ring_path = tmp_path / "release_public_key_ring.json"
    key_ring_path.write_text(
        json.dumps(
            {
                "schema": "aas-release-key-ring/v1",
                "keys": [
                    {
                        "key_id": "unit-test-ring",
                        "public_key_pem": public_key_pem,
                        "not_before_utc": "2020-01-01T00:00:00Z",
                        "not_after_utc": "2999-01-01T00:00:00Z",
                        "revoked": False,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    verified = mod.verify_manifest_signature(
        manifest,
        public_key_path=None,
        public_key_ring_path=key_ring_path,
        key_id="unit-test-ring",
        require_signature=True,
    )
    assert verified["verified"] is True

    verified_via_file_url = mod.verify_manifest_signature(
        manifest,
        public_key_path=None,
        public_key_ring_path=key_ring_path.as_uri(),
        key_id="unit-test-ring",
        require_signature=True,
    )
    assert verified_via_file_url["verified"] is True
