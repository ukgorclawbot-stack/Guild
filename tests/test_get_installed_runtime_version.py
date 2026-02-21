from __future__ import annotations

import importlib.util
import json
from pathlib import Path


def _load_module(repo_root: Path):
    script = repo_root / "scripts" / "windows" / "get_installed_runtime_version.py"
    spec = importlib.util.spec_from_file_location(
        "get_installed_runtime_version", script
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_resolve_from_version_file(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    mod = _load_module(repo_root)

    install_root = tmp_path / "install"
    install_root.mkdir(parents=True)
    (install_root / "VERSION").write_text("0.3.1", encoding="utf-8")

    version, source = mod.resolve_installed_version(install_root)
    assert version == "0.3.1"
    assert source.endswith("VERSION")


def test_resolve_from_release_metadata(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    mod = _load_module(repo_root)

    install_root = tmp_path / "install"
    install_root.mkdir(parents=True)
    (install_root / "release_metadata.json").write_text(
        json.dumps({"version": "0.4.0"}),
        encoding="utf-8",
    )

    version, source = mod.resolve_installed_version(install_root)
    assert version == "0.4.0"
    assert source.endswith("release_metadata.json")


def test_resolve_from_legacy_version_file(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    mod = _load_module(repo_root)

    install_root = tmp_path / "install"
    install_root.mkdir(parents=True)
    (install_root / "version.txt").write_text("0.2.9", encoding="utf-8")

    version, source = mod.resolve_installed_version(install_root)
    assert version == "0.2.9"
    assert source.endswith("version.txt")
