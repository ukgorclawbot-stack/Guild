#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8").strip()
    except Exception:
        return ""


def resolve_installed_version(install_root: Path) -> tuple[str, str]:
    version_file = install_root / "VERSION"
    version_value = _read_text(version_file)
    if version_value:
        return (version_value, str(version_file))

    metadata_file = install_root / "release_metadata.json"
    if metadata_file.exists():
        try:
            payload = json.loads(metadata_file.read_text(encoding="utf-8"))
        except Exception:
            payload = {}
        metadata_version = str(payload.get("version") or "").strip()
        if metadata_version:
            return (metadata_version, str(metadata_file))

    legacy_file = install_root / "version.txt"
    legacy_value = _read_text(legacy_file)
    if legacy_value:
        return (legacy_value, str(legacy_file))

    return ("", "")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Resolve installed AAS runtime version from install root"
    )
    parser.add_argument("--install-root", required=True)
    parser.add_argument("--fallback-version", default="0.0.0")
    parser.add_argument("--emit-json", action="store_true")
    args = parser.parse_args(argv)

    install_root = Path(str(args.install_root)).resolve()
    version, source = resolve_installed_version(install_root)
    if not version:
        version = str(args.fallback_version)
        source = "fallback"

    if args.emit_json:
        print(json.dumps({"version": version, "source": source}, indent=2))
    else:
        print(version)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
