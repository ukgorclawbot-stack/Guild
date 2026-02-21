#!/usr/bin/env python3
from __future__ import annotations

import argparse
import base64
import contextlib
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple
from urllib.parse import urlparse, unquote
from zipfile import ZipFile

try:
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ed25519, padding, rsa
except Exception:  # pragma: no cover
    serialization = None
    hashes = None
    ed25519 = None
    rsa = None
    padding = None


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
        file_part = unquote(parsed.path or "")
        if parsed.netloc and parsed.netloc not in {"", "localhost"}:
            file_part = f"//{parsed.netloc}{file_part}"
        path = Path(urllib.request.url2pathname(file_part))
    else:
        path = Path(source)
    return json.loads(path.read_text(encoding="utf-8"))


def canonical_manifest_bytes(manifest: Dict[str, Any]) -> bytes:
    canonical = {k: v for k, v in manifest.items() if k != "signatures"}
    return json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _iter_manifest_signatures(manifest: Dict[str, Any]) -> Iterable[Dict[str, Any]]:
    signatures = manifest.get("signatures")
    if isinstance(signatures, list):
        for item in signatures:
            if isinstance(item, dict):
                yield item
    elif isinstance(signatures, dict):
        # Compatibility shape: {"ed25519": {"key_id": ..., "signature": ...}}
        for algorithm, payload in signatures.items():
            if isinstance(payload, dict):
                row = dict(payload)
                row.setdefault("algorithm", str(algorithm))
                yield row


def verify_manifest_signature(
    manifest: Dict[str, Any],
    *,
    public_key_path: Optional[Path],
    public_key_ring_path: Optional[str] = None,
    key_id: str = "",
    require_signature: bool = False,
) -> Dict[str, Any]:
    signature_rows = list(_iter_manifest_signatures(manifest))
    if not signature_rows:
        if require_signature:
            raise ValueError("manifest missing signatures")
        return {"verified": False, "reason": "unsigned"}

    if serialization is None:
        raise RuntimeError(
            "cryptography package is required for signature verification"
        )
    payload = canonical_manifest_bytes(manifest)

    keyring_payload: Dict[str, Any] = {}
    keyring_source = str(public_key_ring_path or "").strip()
    keyring_path_obj: Optional[Path] = None
    if keyring_source:
        keyring_payload = read_manifest(keyring_source)
        parsed_ring = urlparse(keyring_source)
        if parsed_ring.scheme not in {"http", "https"}:
            if parsed_ring.scheme == "file":
                keyring_path_obj = Path(unquote(parsed_ring.path))
            else:
                keyring_path_obj = Path(keyring_source)

    if not public_key_path and not keyring_payload:
        if require_signature:
            raise ValueError(
                "public key or public key ring required for signature verification"
            )
        return {"verified": False, "reason": "public_key_missing"}

    def _parse_timestamp(raw: str) -> Optional[datetime]:
        text = str(raw or "").strip()
        if not text:
            return None
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            stamp = datetime.fromisoformat(text)
        except ValueError:
            return None
        if stamp.tzinfo is None:
            return stamp.replace(tzinfo=timezone.utc)
        return stamp.astimezone(timezone.utc)

    def _resolve_public_key_bytes_for_signature(signature_row: Dict[str, Any]) -> bytes:
        if keyring_payload:
            entries = keyring_payload.get("keys")
            if not isinstance(entries, list):
                raise ValueError("key ring payload missing keys list")
            signature_key_id = str(signature_row.get("key_id") or "").strip()
            if not signature_key_id:
                raise ValueError("manifest signature missing key_id")
            now = datetime.now(timezone.utc)
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                if str(entry.get("key_id") or "").strip() != signature_key_id:
                    continue
                if bool(entry.get("revoked")):
                    raise ValueError(
                        f"key ring entry is revoked for key_id={signature_key_id}"
                    )
                not_before = _parse_timestamp(str(entry.get("not_before_utc") or ""))
                not_after = _parse_timestamp(str(entry.get("not_after_utc") or ""))
                if not_before and now < not_before:
                    raise ValueError(
                        f"key ring entry not yet valid for key_id={signature_key_id}"
                    )
                if not_after and now > not_after:
                    raise ValueError(
                        f"key ring entry expired for key_id={signature_key_id}"
                    )
                public_key_pem = str(entry.get("public_key_pem") or "").strip()
                if public_key_pem:
                    return public_key_pem.encode("utf-8")
                public_key_ref = str(entry.get("public_key_path") or "").strip()
                if not public_key_ref:
                    raise ValueError(
                        f"key ring entry missing key material for key_id={signature_key_id}"
                    )
                key_path = Path(public_key_ref)
                if not key_path.is_absolute() and keyring_path_obj is not None:
                    key_path = keyring_path_obj.parent / key_path
                elif not key_path.is_absolute() and keyring_path_obj is None:
                    raise ValueError(
                        "relative public_key_path in key ring requires local key ring file"
                    )
                return key_path.read_bytes()
            raise ValueError(f"key ring entry not found for key_id={signature_key_id}")

        if not public_key_path:
            raise ValueError("public key path not provided")
        return Path(public_key_path).read_bytes()

    selected: Optional[Dict[str, Any]] = None
    if key_id:
        for row in signature_rows:
            if str(row.get("key_id") or "") == key_id:
                selected = row
                break
    elif keyring_payload:
        for row in signature_rows:
            with contextlib.suppress(Exception):
                _resolve_public_key_bytes_for_signature(row)
                selected = row
                break
    else:
        selected = signature_rows[0]

    if not selected:
        raise ValueError(f"manifest signature not found for key_id={key_id}")

    key_bytes = _resolve_public_key_bytes_for_signature(selected)
    public_key = serialization.load_pem_public_key(key_bytes)

    algorithm = str(selected.get("algorithm") or "").lower().strip()
    signature_b64 = str(selected.get("signature") or "").strip()
    if not signature_b64:
        raise ValueError("manifest signature missing signature field")
    signature = base64.b64decode(signature_b64)

    if ed25519 is not None and isinstance(public_key, ed25519.Ed25519PublicKey):
        if algorithm not in {"ed25519", "ed-25519"}:
            raise ValueError(
                f"manifest signature algorithm mismatch (expected ed25519, got {algorithm})"
            )
        public_key.verify(signature, payload)
        return {
            "verified": True,
            "algorithm": "ed25519",
            "key_id": selected.get("key_id"),
        }

    if (
        rsa is not None
        and padding is not None
        and hashes is not None
        and isinstance(public_key, rsa.RSAPublicKey)
    ):
        if algorithm not in {"rsa-sha256", "rsassa-pkcs1v15-sha256"}:
            raise ValueError(
                f"manifest signature algorithm mismatch (expected rsa-sha256, got {algorithm})"
            )
        public_key.verify(signature, payload, padding.PKCS1v15(), hashes.SHA256())
        return {
            "verified": True,
            "algorithm": "rsa-sha256",
            "key_id": selected.get("key_id"),
        }

    raise ValueError(f"unsupported public key type: {type(public_key).__name__}")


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


def _wait_for_health(url: str, timeout_seconds: float) -> bool:
    end = time.time() + max(0.0, float(timeout_seconds))
    while time.time() < end:
        try:
            with urllib.request.urlopen(url, timeout=3.0) as response:
                status = int(getattr(response, "status", 200) or 200)
            if 200 <= status < 500:
                return True
        except Exception:
            pass
        time.sleep(1.0)
    return False


def _run_health_command(command: str | List[str], timeout_seconds: float) -> bool:
    if isinstance(command, str):
        argv = shlex.split(command, posix=False)
    else:
        argv = list(command)
    if not argv:
        return True
    try:
        proc = subprocess.run(argv, timeout=max(1.0, timeout_seconds), check=False)
        return int(proc.returncode) == 0
    except Exception:
        return False


def _start_runtime(command: str | List[str]) -> Optional[subprocess.Popen[Any]]:
    if isinstance(command, str):
        argv = shlex.split(command, posix=False)
    else:
        argv = list(command)
    if not argv:
        return None
    return subprocess.Popen(argv)


def _latest_plan_path(staging_root: Path) -> Path:
    plans_dir = staging_root / "plans"
    if not plans_dir.exists():
        raise FileNotFoundError(f"plans directory missing: {plans_dir}")
    candidates = sorted(
        plans_dir.glob("update_plan_*.json"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if not candidates:
        raise FileNotFoundError(f"no update plans found in {plans_dir}")
    return candidates[0]


def apply_staged_update(
    plan_path: Path,
    *,
    health_url: str = "",
    health_timeout_seconds: float = 60.0,
    health_command: str | List[str] | None = None,
    start_command: str | List[str] | None = None,
) -> Dict[str, Any]:
    plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    install_root = Path(str(plan.get("install_root") or "")).resolve()
    payload_root = Path(str(plan.get("payload_root") or "")).resolve()
    backup_root = Path(str(plan.get("backup_root") or "")).resolve()
    version = str(plan.get("version") or "unknown")
    if not payload_root.exists():
        raise FileNotFoundError(f"payload root not found: {payload_root}")

    backup_root.mkdir(parents=True, exist_ok=True)
    transaction_stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    transaction_dir = backup_root / f"txn_{transaction_stamp}"
    transaction_dir.mkdir(parents=True, exist_ok=True)

    parent = install_root.parent
    parent.mkdir(parents=True, exist_ok=True)
    candidate_root = parent / f".aas_new_{version}_{os.getpid()}"
    prior_root = parent / f".aas_old_{version}_{os.getpid()}"

    if candidate_root.exists():
        shutil.rmtree(candidate_root)
    if prior_root.exists():
        shutil.rmtree(prior_root)

    shutil.copytree(payload_root, candidate_root)

    had_existing_install = install_root.exists()
    started_proc: Optional[subprocess.Popen[Any]] = None

    try:
        if had_existing_install:
            install_root.replace(prior_root)
        candidate_root.replace(install_root)

        if start_command:
            start_argv = (
                shlex.split(start_command, posix=False)
                if isinstance(start_command, str)
                else list(start_command)
            )
            if start_argv:
                started_proc = subprocess.Popen(start_argv)
                time.sleep(2)

        health_ok = True
        if health_command:
            health_ok = _run_health_command(health_command, health_timeout_seconds)
        if health_ok and health_url:
            health_ok = _wait_for_health(health_url, health_timeout_seconds)
        if not health_ok:
            raise RuntimeError("post-apply health verification failed")

        archived_previous = ""
        if had_existing_install and prior_root.exists():
            archived_previous = str(transaction_dir / "previous_install")
            prior_root.replace(Path(archived_previous))

        report = {
            "ok": True,
            "plan_path": str(plan_path),
            "version": version,
            "install_root": str(install_root),
            "transaction_dir": str(transaction_dir),
            "archived_previous": archived_previous,
            "started_pid": started_proc.pid if started_proc else None,
        }
        report_path = transaction_dir / "apply_report.json"
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        return report
    except Exception as exc:
        with contextlib.suppress(Exception):
            if started_proc and started_proc.poll() is None:
                started_proc.terminate()
        rollback_ok = False
        try:
            if install_root.exists():
                failed_root = transaction_dir / "failed_install"
                if failed_root.exists():
                    shutil.rmtree(failed_root)
                install_root.replace(failed_root)
            if had_existing_install and prior_root.exists():
                prior_root.replace(install_root)
                rollback_ok = True
            elif not had_existing_install:
                rollback_ok = True
        except Exception:
            rollback_ok = False
        return {
            "ok": False,
            "error": str(exc),
            "plan_path": str(plan_path),
            "version": version,
            "install_root": str(install_root),
            "transaction_dir": str(transaction_dir),
            "rollback_ok": rollback_ok,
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
    check.add_argument("--public-key", default=os.getenv("AAS_RELEASE_PUBLIC_KEY", ""))
    check.add_argument(
        "--public-key-ring",
        default=os.getenv("AAS_RELEASE_PUBLIC_KEY_RING", ""),
    )
    check.add_argument("--key-id", default=os.getenv("AAS_RELEASE_KEY_ID", ""))
    check.add_argument("--require-signature", action="store_true")

    stage = sub.add_parser("stage", help="Download, verify, and stage update payload")
    stage.add_argument("--manifest", required=True, help="Manifest URL or file path")
    stage.add_argument("--asset-id", default="windows-x64")
    stage.add_argument("--install-root", required=True)
    stage.add_argument("--staging-root", default=str(DEFAULT_STAGING_ROOT))
    stage.add_argument("--public-key", default=os.getenv("AAS_RELEASE_PUBLIC_KEY", ""))
    stage.add_argument(
        "--public-key-ring",
        default=os.getenv("AAS_RELEASE_PUBLIC_KEY_RING", ""),
    )
    stage.add_argument("--key-id", default=os.getenv("AAS_RELEASE_KEY_ID", ""))
    stage.add_argument("--require-signature", action="store_true")

    apply_one = sub.add_parser("apply", help="Apply a staged update plan")
    apply_one.add_argument("--plan", required=True, help="Path to update plan JSON")
    apply_one.add_argument("--health-url", default="")
    apply_one.add_argument("--health-timeout", type=float, default=60.0)
    apply_one.add_argument("--health-command", default="")
    apply_one.add_argument("--start-command", default="")

    apply_latest = sub.add_parser(
        "apply-latest",
        help="Apply latest plan under staging root",
    )
    apply_latest.add_argument("--staging-root", default=str(DEFAULT_STAGING_ROOT))
    apply_latest.add_argument("--health-url", default="")
    apply_latest.add_argument("--health-timeout", type=float, default=60.0)
    apply_latest.add_argument("--health-command", default="")
    apply_latest.add_argument("--start-command", default="")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "check":
            manifest = read_manifest(args.manifest)
            signature_status = verify_manifest_signature(
                manifest,
                public_key_path=Path(args.public_key).resolve()
                if str(args.public_key or "").strip()
                else None,
                public_key_ring_path=str(args.public_key_ring or "").strip() or None,
                key_id=str(args.key_id or ""),
                require_signature=bool(args.require_signature),
            )
            payload = check_update(
                manifest,
                current_version=str(args.current_version),
                channel=str(args.channel),
                asset_id=str(args.asset_id),
            )
            payload["signature"] = signature_status
            print(json.dumps(payload, indent=2))
            return 10 if payload.get("update_available") else 0

        if args.command == "stage":
            manifest = read_manifest(args.manifest)
            signature_status = verify_manifest_signature(
                manifest,
                public_key_path=Path(args.public_key).resolve()
                if str(args.public_key or "").strip()
                else None,
                public_key_ring_path=str(args.public_key_ring or "").strip() or None,
                key_id=str(args.key_id or ""),
                require_signature=bool(args.require_signature),
            )
            payload = stage_update(
                manifest,
                asset_id=str(args.asset_id),
                install_root=Path(str(args.install_root)).resolve(),
                staging_root=Path(str(args.staging_root)).resolve(),
            )
            payload["signature"] = signature_status
            print(json.dumps(payload, indent=2))
            return 0

        if args.command == "apply":
            payload = apply_staged_update(
                Path(str(args.plan)).resolve(),
                health_url=str(args.health_url or ""),
                health_timeout_seconds=float(args.health_timeout),
                health_command=str(args.health_command or "") or None,
                start_command=str(args.start_command or "") or None,
            )
            print(json.dumps(payload, indent=2))
            return 0 if payload.get("ok") else 2

        if args.command == "apply-latest":
            staging_root = Path(str(args.staging_root)).resolve()
            try:
                plan_path = _latest_plan_path(staging_root)
            except FileNotFoundError:
                started = None
                if str(args.start_command or "").strip():
                    started = _start_runtime(str(args.start_command))
                    if str(args.health_url or "").strip():
                        health_ok = _wait_for_health(
                            str(args.health_url),
                            float(args.health_timeout),
                        )
                        if not health_ok:
                            if started and started.poll() is None:
                                started.terminate()
                            payload = {
                                "ok": False,
                                "applied": False,
                                "reason": "startup_health_failed",
                                "staging_root": str(staging_root),
                            }
                            print(json.dumps(payload, indent=2))
                            return 2
                payload = {
                    "ok": True,
                    "applied": False,
                    "reason": "no_staged_plan",
                    "staging_root": str(staging_root),
                    "started_pid": started.pid if started else None,
                }
                print(json.dumps(payload, indent=2))
                return 0

            payload = apply_staged_update(
                plan_path,
                health_url=str(args.health_url or ""),
                health_timeout_seconds=float(args.health_timeout),
                health_command=str(args.health_command or "") or None,
                start_command=str(args.start_command or "") or None,
            )
            payload["applied"] = True
            print(json.dumps(payload, indent=2))
            return 0 if payload.get("ok") else 2
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
