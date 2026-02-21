#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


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

    output = Path(args.output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(str(output))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
