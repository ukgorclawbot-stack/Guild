#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path
import urllib.request
from zipfile import ZIP_DEFLATED, ZipFile

PROJECT_ROOT = Path(__file__).resolve().parents[2]

NATS_VERSION = "2.10.14"
NATS_WIN_URL = f"https://github.com/nats-io/nats-server/releases/download/v{NATS_VERSION}/nats-server-v{NATS_VERSION}-windows-amd64.zip"

INCLUDE_PATHS = [
    "hub.py",
    "core",
    "scripts",
    "plugins",
    "contracts",
    "requirements.txt",
    "requirements-core.txt",
    "requirements-ui.txt",
    "requirements-ml.txt",
    "requirements-automation.txt",
    "requirements-dev.txt",
    "constraints.txt",
    ".env.example",
    "README.md",
    "docs/INDEX.md",
]

EXCLUDE_PARTS = {
    ".git",
    ".venv",
    ".venv_blackboard",
    "__pycache__",
    ".pytest_cache",
    "artifacts",
    "aider_repo",
    "Maelstrom",
    "Merlin",
    "MyFortress",
    "Library",
    "Workbench",
    "AndroidApp",
    "guild",
}


def _is_excluded(path: Path) -> bool:
    return any(part in EXCLUDE_PARTS for part in path.parts)


def _copy_entry(src: Path, dst: Path) -> None:
    if src.is_dir():
        for child in src.rglob("*"):
            if _is_excluded(child):
                continue
            if child.is_dir():
                continue
            rel = child.relative_to(src)
            target = dst / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(child, target)
    elif src.is_file():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def _zip_dir(source_root: Path, zip_path: Path) -> None:
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(zip_path, "w", compression=ZIP_DEFLATED) as zf:
        for path in sorted(source_root.rglob("*")):
            if path.is_dir():
                continue
            rel = path.relative_to(source_root)
            zf.write(path, rel.as_posix())


def _download_and_extract_nats(payload_root: Path) -> None:
    nats_dir = payload_root / "nats" / "bin"
    nats_dir.mkdir(parents=True, exist_ok=True)
    nats_exe = nats_dir / "nats-server.exe"

    if nats_exe.exists():
        return

    print(f"Downloading NATS server from {NATS_WIN_URL}...")
    zip_path = payload_root / "nats.zip"
    try:
        urllib.request.urlretrieve(NATS_WIN_URL, zip_path)
        with ZipFile(zip_path, "r") as zf:
            for info in zf.infolist():
                if info.filename.endswith("nats-server.exe"):
                    info.filename = "nats-server.exe"
                    zf.extract(info, nats_dir)
                    break
    finally:
        if zip_path.exists():
            zip_path.unlink()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build a portable AAS Windows runtime zip payload"
    )
    parser.add_argument("--version", required=True)
    parser.add_argument("--output-zip", required=True)
    parser.add_argument("--staging-dir", default="artifacts/releases/staging")
    args = parser.parse_args(argv)

    version = str(args.version)
    staging_dir = Path(args.staging_dir)
    if not staging_dir.is_absolute():
        staging_dir = (PROJECT_ROOT / staging_dir).resolve()
    payload_root = staging_dir / "AASHubRuntime"

    if payload_root.exists():
        shutil.rmtree(payload_root)
    payload_root.mkdir(parents=True, exist_ok=True)

    copied = []
    for relative in INCLUDE_PATHS:
        src = PROJECT_ROOT / relative
        if not src.exists():
            continue
        dst = payload_root / relative
        _copy_entry(src, dst)
        copied.append(relative)

    _download_and_extract_nats(payload_root)
    copied.append("nats/bin/nats-server.exe")

    (payload_root / "VERSION").write_text(version, encoding="utf-8")
    metadata = {
        "version": version,
        "copied": copied,
    }
    (payload_root / "release_metadata.json").write_text(
        json.dumps(metadata, indent=2),
        encoding="utf-8",
    )

    output_zip = Path(args.output_zip)
    if not output_zip.is_absolute():
        output_zip = (PROJECT_ROOT / output_zip).resolve()
    _zip_dir(payload_root, output_zip)
    print(str(output_zip))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
