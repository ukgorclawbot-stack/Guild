#!/usr/bin/env python3
from __future__ import annotations

import argparse
import base64
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

try:
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ed25519, padding, rsa
except Exception:  # pragma: no cover
    serialization = None
    hashes = None
    ed25519 = None
    rsa = None
    padding = None


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def canonical_manifest_bytes(manifest: dict) -> bytes:
    canonical = {k: v for k, v in manifest.items() if k != "signatures"}
    return json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")


def sign_manifest(
    manifest: dict,
    *,
    private_key_path: Path,
    key_id: str,
    private_key_password: str = "",
) -> dict:
    if serialization is None:
        raise RuntimeError("cryptography package is required to sign manifests")

    private_bytes = private_key_path.read_bytes()
    password_bytes = (
        private_key_password.encode("utf-8") if private_key_password else None
    )
    private_key = serialization.load_pem_private_key(
        private_bytes, password=password_bytes
    )
    payload = canonical_manifest_bytes(manifest)

    if ed25519 is not None and isinstance(private_key, ed25519.Ed25519PrivateKey):
        signature = private_key.sign(payload)
        algorithm = "ed25519"
    elif (
        rsa is not None
        and padding is not None
        and hashes is not None
        and isinstance(private_key, rsa.RSAPrivateKey)
    ):
        signature = private_key.sign(payload, padding.PKCS1v15(), hashes.SHA256())
        algorithm = "rsa-sha256"
    else:
        raise ValueError(f"unsupported private key type: {type(private_key).__name__}")

    manifest["signatures"] = [
        {
            "algorithm": algorithm,
            "key_id": key_id,
            "signature": base64.b64encode(signature).decode("ascii"),
        }
    ]

    public_key = private_key.public_key()
    public_pem = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return {
        "algorithm": algorithm,
        "key_id": key_id,
        "public_pem": public_pem.decode("utf-8"),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate AAS Windows release manifest"
    )
    parser.add_argument("--version", required=True)
    parser.add_argument("--channel", default="stable")
    parser.add_argument("--asset-id", default="windows-x64")
    parser.add_argument("--asset-path", required=True)
    parser.add_argument("--asset-url", required=True)
    parser.add_argument("--bootstrap-min-version", default="0.1.0")
    parser.add_argument("--private-key", default="")
    parser.add_argument("--private-key-password", default="")
    parser.add_argument("--key-id", default="aas-release-key-1")
    parser.add_argument("--public-key-out", default="")
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)

    asset_path = Path(args.asset_path).resolve()
    if not asset_path.exists():
        raise FileNotFoundError(asset_path)

    payload = {
        "schema": "aas-release-manifest/v1",
        "product": "AAS Hub",
        "channel": str(args.channel),
        "version": str(args.version),
        "published_utc": utc_now(),
        "bootstrap_min_version": str(args.bootstrap_min_version),
        "assets": {
            str(args.asset_id): {
                "url": str(args.asset_url),
                "sha256": sha256_file(asset_path),
                "size_bytes": asset_path.stat().st_size,
            }
        },
    }

    signature_status = None
    if str(args.private_key or "").strip():
        signature_status = sign_manifest(
            payload,
            private_key_path=Path(str(args.private_key)).resolve(),
            key_id=str(args.key_id),
            private_key_password=str(args.private_key_password or ""),
        )

    if str(args.public_key_out or "").strip() and signature_status is not None:
        out_path = Path(str(args.public_key_out)).resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            str(signature_status.get("public_pem") or ""), encoding="utf-8"
        )

    output = Path(args.output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(str(output))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
