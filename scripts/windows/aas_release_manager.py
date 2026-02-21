#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Tuple
from urllib.parse import urlparse, unquote
from zipfile import ZipFile


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_STAGING_ROOT = PROJECT_ROOT / "artifacts" / "updates"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_version(value: str) -> Tuple[int, int, int, str]:
    raw = str(value or "").strip()
    if not raw:
        return (0, 0, 0, "")
    base, sep, suffix = raw.partition("-")
    parts = base.split(".")
    normalized = []
    for i in range(3):
        try:
            normalized.append(int(parts[i]))
        except Exception:
            normalized.append(0)
    return (normalized[0], normalized[1], normalized[2], suffix if sep else "")


def compare_versions(a: str, b: str) -> int:
    av = parse_version(a)
    bv = parse_version(b)
    if av[:3] < bv[:3]:
        return -1
    if av[:3] > bv[:3]:
        return 1
    # Stable release ranks higher than suffixed pre-release.
    if av[3] and not bv[3]:
        return -1
    if not av[3] and bv[3]:
        return 1
    if av[3] < bv[3]:
        return -1
    if av[3] > bv[3]:
        return 1
    return 0


def read_manifest(source: str) -> Dict[str, Any]:
    parsed = urlparse(source)
    if parsed.scheme in {"http", "https"}:
        with urllib.request.urlopen(source, timeout=20) as resp:
            payload = resp.read().decode("utf-8")
        return json.loads(payload)
    if parsed.scheme == "file":
        path = Path(unquote(parsed.path))
    else:
        path = Path(source)
    return json.loads(path.read_text(encoding="utf-8"))


def choose_asset(manifest: Dict[str, Any], asset_id: str) -> Dict[str, Any]:
    assets = manifest.get("assets")
    if not isinstance(assets, dict):
        raise ValueError("manifest missing assets map")
    asset = assets.get(asset_id)
    if not isinstance(asset, dict):
        raise ValueError(f"asset not found: {asset_id}")
    if not asset.get("url"):
        raise ValueError(f"asset url missing for {asset_id}")
    if not asset.get("sha256"):
        raise ValueError(f"asset sha256 missing for {asset_id}")
    return asset


def check_update(
    manifest: Dict[str, Any],
    *,
    current_version: str,
    channel: str,
    asset_id: str,
) -> Dict[str, Any]:
    manifest_channel = str(manifest.get("channel") or "stable")
    target_version = str(manifest.get("version") or "")
    if not target_version:
        raise ValueError("manifest missing version")

    result = {
        "current_version": current_version,
        "target_version": target_version,
        "channel": channel,
        "manifest_channel": manifest_channel,
        "asset_id": asset_id,
        "update_available": False,
        "reason": "",
    }

    if channel != manifest_channel:
        result["reason"] = "channel_mismatch"
        return result

    choose_asset(manifest, asset_id)
    if compare_versions(current_version, target_version) >= 0:
        result["reason"] = "up_to_date"
        return result

    result["update_available"] = True
    result["reason"] = "newer_version_available"
    return result


def _copy_or_download(url_or_path: str, destination: Path) -> None:
    parsed = urlparse(url_or_path)
    if parsed.scheme in {"http", "https"}:
        with urllib.request.urlopen(url_or_path, timeout=120) as resp:
            destination.write_bytes(resp.read())
        return
    if parsed.scheme == "file":
        source = Path(unquote(parsed.path))
    else:
        source = Path(url_or_path)
    if not source.exists():
        raise FileNotFoundError(source)
    shutil.copy2(source, destination)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def stage_update(
    manifest: Dict[str, Any],
    *,
    asset_id: str,
    install_root: Path,
    staging_root: Path,
) -> Dict[str, Any]:
    target_version = str(manifest.get("version") or "")
    if not target_version:
        raise ValueError("manifest missing version")

    asset = choose_asset(manifest, asset_id)
    source = str(asset["url"])
    expected_sha = str(asset["sha256"]).lower().strip()

    downloads_dir = staging_root / "downloads"
    release_dir = staging_root / "releases" / target_version
    plans_dir = staging_root / "plans"
    backups_dir = staging_root / "backups" / target_version
    for path in (downloads_dir, release_dir, plans_dir, backups_dir):
        path.mkdir(parents=True, exist_ok=True)

    archive_name = (
        Path(urlparse(source).path or source).name or f"aas-{target_version}.zip"
    )
    archive_path = downloads_dir / archive_name
    _copy_or_download(source, archive_path)

    actual_sha = sha256_file(archive_path)
    if actual_sha.lower() != expected_sha:
        raise ValueError(
            f"sha256 mismatch for {archive_name}: expected {expected_sha}, got {actual_sha}"
        )

    extract_root = release_dir / "payload"
    if extract_root.exists():
        shutil.rmtree(extract_root)
    extract_root.mkdir(parents=True, exist_ok=True)
    with ZipFile(archive_path, "r") as zf:
        zf.extractall(extract_root)

    plan = {
        "schema": "aas-update-plan/v1",
        "generated_utc": utc_now(),
        "version": target_version,
        "asset_id": asset_id,
        "install_root": str(install_root),
        "archive_path": str(archive_path),
        "payload_root": str(extract_root),
        "backup_root": str(backups_dir),
        "strategy": "apply_on_next_restart",
        "steps": [
            "stop_runtime",
            "backup_install_root",
            "copy_payload_to_install_root",
            "restart_runtime",
            "verify_health",
        ],
    }
    plan_path = plans_dir / f"update_plan_{target_version}.json"
    plan_path.write_text(json.dumps(plan, indent=2), encoding="utf-8")

    return {
        "ok": True,
        "version": target_version,
        "archive": str(archive_path),
        "payload_root": str(extract_root),
        "plan_path": str(plan_path),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="AAS release manifest checker and update stager for Windows installs."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="Check manifest for available update")
    check.add_argument("--manifest", required=True, help="Manifest URL or file path")
    check.add_argument("--current-version", required=True)
    check.add_argument("--channel", default="stable")
    check.add_argument("--asset-id", default="windows-x64")

    stage = sub.add_parser("stage", help="Download, verify, and stage update payload")
    stage.add_argument("--manifest", required=True, help="Manifest URL or file path")
    stage.add_argument("--asset-id", default="windows-x64")
    stage.add_argument("--install-root", required=True)
    stage.add_argument("--staging-root", default=str(DEFAULT_STAGING_ROOT))

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        manifest = read_manifest(args.manifest)
        if args.command == "check":
            payload = check_update(
                manifest,
                current_version=str(args.current_version),
                channel=str(args.channel),
                asset_id=str(args.asset_id),
            )
            print(json.dumps(payload, indent=2))
            return 10 if payload.get("update_available") else 0

        if args.command == "stage":
            payload = stage_update(
                manifest,
                asset_id=str(args.asset_id),
                install_root=Path(str(args.install_root)).resolve(),
                staging_root=Path(str(args.staging_root)).resolve(),
            )
            print(json.dumps(payload, indent=2))
            return 0
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
