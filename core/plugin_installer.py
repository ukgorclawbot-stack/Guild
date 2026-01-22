from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
import venv
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml
from loguru import logger

DEFAULT_LOCK_PATH = Path("plugins.lock")
DEFAULT_HOME = Path(os.getenv("AAS_PLUGIN_HOME", Path.home() / ".aas"))


@dataclass
class PluginSource:
    type: str
    url: str
    ref: str
    commit: Optional[str] = None


@dataclass
class PluginInstallRecord:
    id: str
    version: str
    source: PluginSource
    runtime_path: str
    entry_point: Optional[str] = None
    installed_at: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        payload = {
            "id": self.id,
            "version": self.version,
            "source": {
                "type": self.source.type,
                "url": self.source.url,
                "re": self.source.ref,
                "commit": self.source.commit,
            },
            "runtime": {"kind": "venv", "path": self.runtime_path},
            "entry_point": self.entry_point,
            "installed_at": self.installed_at,
        }
        return payload


class PluginLock:
    def __init__(self, path: Path = DEFAULT_LOCK_PATH) -> None:
        self.path = path

    def load(self) -> List[Dict[str, Any]]:
        if not self.path.exists():
            return []
        data = yaml.safe_load(self.path.read_text(encoding="utf-8"))
        if not data:
            return []
        if not isinstance(data, list):
            raise ValueError("plugins.lock must contain a list")
        return data

    def save(self, entries: List[Dict[str, Any]]) -> None:
        payload = yaml.safe_dump(entries, sort_keys=False)
        self.path.write_text(payload, encoding="utf-8")

    def upsert(self, entry: PluginInstallRecord) -> None:
        entries = self.load()
        updated = False
        for idx, existing in enumerate(entries):
            if existing.get("id") == entry.id:
                entries[idx] = entry.to_dict()
                updated = True
                break
        if not updated:
            entries.append(entry.to_dict())
        self.save(entries)


class PluginInstaller:
    def __init__(
        self,
        home: Path = DEFAULT_HOME,
        lock: Optional[PluginLock] = None,
    ) -> None:
        self.home = home
        self.lock = lock or PluginLock()

    def install_git(
        self, plugin_id: str, url: str, ref: str, allow_reinstall: bool = False
    ) -> PluginInstallRecord:
        plugins_root = self.home / "plugins" / plugin_id
        staging = plugins_root / "_staging"
        if staging.exists():
            shutil.rmtree(staging)
        staging.mkdir(parents=True, exist_ok=True)

        venv_dir = staging / "venv"
        self._create_venv(venv_dir)
        python_exe = _venv_python(venv_dir)

        spec_url = url.replace("git+", "")
        commit = _resolve_git_commit(spec_url, ref)
        install_ref = commit or ref
        pip_spec = f"git+{spec_url}@{install_ref}"
        logger.info(f"Installing {plugin_id} from {pip_spec}")
        _run([str(python_exe), "-m", "pip", "install", pip_spec])

        entry_point, version = _inspect_entrypoint(python_exe, plugin_id)
        target = plugins_root / version
        if target.exists():
            if not allow_reinstall:
                raise RuntimeError(f"Plugin already installed: {target}")
            target = _resolve_version_target(plugins_root, version, commit)
            if target.exists():
                raise RuntimeError(f"Plugin already installed: {target}")
        shutil.move(str(staging), str(target))

        record = PluginInstallRecord(
            id=plugin_id,
            version=version,
            source=PluginSource(type="git", url=spec_url, ref=ref, commit=commit),
            runtime_path=str(target / "venv"),
            entry_point=entry_point,
            installed_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        )
        self.lock.upsert(record)
        return record

    @staticmethod
    def _create_venv(venv_dir: Path) -> None:
        builder = venv.EnvBuilder(with_pip=True)
        builder.create(venv_dir)


def _run(cmd: List[str]) -> None:
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(
            f"Command failed: {' '.join(cmd)}\n{result.stdout}\n{result.stderr}"
        )


def _resolve_git_commit(url: str, ref: str) -> Optional[str]:
    if re.fullmatch(r"[0-9a-f]{7,40}", ref):
        return ref
    try:
        result = subprocess.run(
            ["git", "ls-remote", url, ref],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            return None
        line = result.stdout.strip().splitlines()
        if not line:
            return None
        return line[0].split()[0]
    except Exception:
        return None


def _inspect_entrypoint(python_exe: Path, plugin_id: str) -> tuple[str, str]:
    code = """
import importlib.metadata as m
import json
eps = m.entry_points(group="aas.plugins")
payload = []
for ep in eps:
    dist = ep.dist
    payload.append({
        "name": ep.name,
        "value": ep.value,
        "dist": dist.metadata.get("Name"),
        "version": dist.version,
    })
print(json.dumps(payload))
"""
    result = subprocess.run(
        [str(python_exe), "-c", code], capture_output=True, text=True
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr)
    data = json.loads(result.stdout.strip() or "[]")
    match = next((ep for ep in data if ep["name"] == plugin_id), None)
    if match is None:
        if len(data) == 1:
            match = data[0]
        else:
            raise RuntimeError(
                f"No aas.plugins entry point named {plugin_id}; found {data}"
            )
    return match["value"], match["version"]


def _venv_python(venv_dir: Path) -> Path:
    if os.name == "nt":
        return venv_dir / "Scripts" / "python.exe"
    return venv_dir / "bin" / "python"


def _resolve_version_target(
    plugins_root: Path, version: str, commit: Optional[str]
) -> Path:
    if commit:
        short_commit = commit[:7]
        candidate = plugins_root / f"{version}+{short_commit}"
        if not candidate.exists():
            return candidate
    stamp = time.strftime("%Y%m%d%H%M%S", time.gmtime())
    return plugins_root / f"{version}+{stamp}"
