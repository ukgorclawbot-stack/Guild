#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _parse_ts(raw: str) -> datetime | None:
    text = str(raw or "").strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _iter_signature_key_ids(manifest: Dict[str, Any]) -> Iterable[str]:
    signatures = manifest.get("signatures")
    if isinstance(signatures, list):
        for row in signatures:
            if isinstance(row, dict):
                key_id = str(row.get("key_id") or "").strip()
                if key_id:
                    yield key_id


def verify_release_bundle(
    *,
    runtime_zip: Path,
    installer: Path,
    manifest_path: Path,
    channel_manifest_path: Path,
    key_ring_path: Path,
    asset_id: str,
    key_id: str = "",
) -> Dict[str, Any]:
    for path in (
        runtime_zip,
        installer,
        manifest_path,
        channel_manifest_path,
        key_ring_path,
    ):
        if not path.exists():
            raise FileNotFoundError(path)

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    channel_manifest = json.loads(channel_manifest_path.read_text(encoding="utf-8"))
    key_ring = json.loads(key_ring_path.read_text(encoding="utf-8"))

    if manifest != channel_manifest:
        raise ValueError("channel manifest payload differs from versioned manifest")

    version = str(manifest.get("version") or "").strip()
    if not version:
        raise ValueError("manifest missing version")

    assets = manifest.get("assets")
    if not isinstance(assets, dict):
        raise ValueError("manifest missing assets map")
    asset = assets.get(asset_id)
    if not isinstance(asset, dict):
        raise ValueError(f"manifest missing asset entry for {asset_id}")

    expected_sha = str(asset.get("sha256") or "").strip().lower()
    expected_size = int(asset.get("size_bytes") or 0)
    if not expected_sha:
        raise ValueError("manifest asset missing sha256")
    if expected_size <= 0:
        raise ValueError("manifest asset missing size_bytes")

    actual_sha = sha256_file(runtime_zip).lower()
    actual_size = runtime_zip.stat().st_size
    if actual_sha != expected_sha:
        raise ValueError(
            f"runtime zip sha mismatch: expected {expected_sha}, got {actual_sha}"
        )
    if actual_size != expected_size:
        raise ValueError(
            f"runtime zip size mismatch: expected {expected_size}, got {actual_size}"
        )

    if version not in installer.name:
        raise ValueError(
            f"installer filename does not include release version {version}: {installer.name}"
        )

    if key_ring.get("schema") != "aas-release-key-ring/v1":
        raise ValueError("unsupported key ring schema")
    keys = key_ring.get("keys")
    if not isinstance(keys, list) or not keys:
        raise ValueError("key ring missing keys")

    indexed = {
        str(entry.get("key_id") or "").strip(): entry
        for entry in keys
        if isinstance(entry, dict) and str(entry.get("key_id") or "").strip()
    }

    required_key_ids = set(_iter_signature_key_ids(manifest))
    if key_id.strip():
        required_key_ids.add(key_id.strip())
    if not required_key_ids:
        raise ValueError("manifest signatures missing key ids")

    now = datetime.now(timezone.utc)
    for required in required_key_ids:
        entry = indexed.get(required)
        if not entry:
            raise ValueError(f"key ring missing required key id: {required}")
        if bool(entry.get("revoked")):
            raise ValueError(f"required key id is revoked: {required}")
        not_before = _parse_ts(str(entry.get("not_before_utc") or ""))
        not_after = _parse_ts(str(entry.get("not_after_utc") or ""))
        if not_before and now < not_before:
            raise ValueError(f"required key id is not yet valid: {required}")
        if not_after and now > not_after:
            raise ValueError(f"required key id expired: {required}")

    return {
        "ok": True,
        "version": version,
        "asset_id": asset_id,
        "runtime_zip": str(runtime_zip),
        "installer": str(installer),
        "manifest": str(manifest_path),
        "channel_manifest": str(channel_manifest_path),
        "key_ring": str(key_ring_path),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate generated AAS release bundle artifacts"
    )
    parser.add_argument("--runtime-zip", required=True)
    parser.add_argument("--installer", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--channel-manifest", required=True)
    parser.add_argument("--key-ring", required=True)
    parser.add_argument("--asset-id", default="windows-x64")
    parser.add_argument("--key-id", default="")
    args = parser.parse_args(argv)

    result = verify_release_bundle(
        runtime_zip=Path(str(args.runtime_zip)).resolve(),
        installer=Path(str(args.installer)).resolve(),
        manifest_path=Path(str(args.manifest)).resolve(),
        channel_manifest_path=Path(str(args.channel_manifest)).resolve(),
        key_ring_path=Path(str(args.key_ring)).resolve(),
        asset_id=str(args.asset_id),
        key_id=str(args.key_id),
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
