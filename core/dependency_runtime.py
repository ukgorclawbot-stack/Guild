"""Dependency validation and installation runtime."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional


@dataclass
class DependencyResult:
    ok: bool
    status: str
    detail: str
    signature: Dict[str, Any]
    installed: bool = False
    duration_seconds: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": self.ok,
            "status": self.status,
            "detail": self.detail,
            "signature": self.signature,
            "installed": self.installed,
            "duration_seconds": round(self.duration_seconds, 2),
        }


def ensure_dependencies(
    project_root: Path,
    python_exe: Optional[str] = None,
    *,
    auto_install: bool = True,
    force: bool = False,
) -> DependencyResult:
    start = time.time()
    python_exe = python_exe or sys.executable
    requirements = project_root / "requirements.txt"
    runtime_file = project_root / "artifacts" / "dependency_runtime.json"

    signature = {
        "python": sys.version.split(" ")[0],
        "python_exe": python_exe,
        "requirements_path": str(requirements),
        "requirements_sha": "",
    }

    if not requirements.exists():
        result = DependencyResult(
            ok=False,
            status="requirements_missing",
            detail="requirements.txt not found",
            signature=signature,
        )
        _write_runtime(runtime_file, result)
        return result

    signature["requirements_sha"] = _hash_file(requirements)
    cached = _load_runtime(runtime_file)
    if cached and not force:
        cached_sig = cached.get("signature") or {}
        if cached_sig == signature and cached.get("ok") is True:
            result = DependencyResult(
                ok=True,
                status="cached",
                detail="Dependencies already validated",
                signature=signature,
                installed=False,
                duration_seconds=time.time() - start,
            )
            _write_runtime(runtime_file, result)
            return result

    if not auto_install:
        result = DependencyResult(
            ok=False,
            status="needs_install",
            detail="Auto-install disabled and dependencies not validated",
            signature=signature,
        )
        _write_runtime(runtime_file, result)
        return result

    cmd = [python_exe, "-m", "pip", "install", "-r", str(requirements)]
    try:
        process = subprocess.run(
            cmd,
            cwd=str(project_root),
            capture_output=True,
            text=True,
            check=False,
        )
    except Exception as exc:
        result = DependencyResult(
            ok=False,
            status="install_failed",
            detail=str(exc),
            signature=signature,
            installed=False,
            duration_seconds=time.time() - start,
        )
        _write_runtime(runtime_file, result)
        return result

    if process.returncode != 0:
        detail = process.stderr.strip() or process.stdout.strip() or "pip failed"

        # Provide more context if it's a known C++ build tools issue
        if "Microsoft Visual C++" in detail or "vcvarsall.bat" in detail:
            detail = f"Missing C++ Build Tools. Please install from https://visualstudio.microsoft.com/visual-cpp-build-tools/.\n\nRaw error: {detail[:3000]}"
        else:
            detail = f"pip install failed with code {process.returncode}. Output:\n{detail[:3000]}"

        result = DependencyResult(
            ok=False,
            status="install_failed",
            detail=detail,
            signature=signature,
            installed=False,
            duration_seconds=time.time() - start,
        )
        _write_runtime(runtime_file, result)
        return result

    result = DependencyResult(
        ok=True,
        status="installed",
        detail="Dependencies installed",
        signature=signature,
        installed=True,
        duration_seconds=time.time() - start,
    )
    _write_runtime(runtime_file, result)
    return result


def _hash_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def _load_runtime(path: Path) -> Optional[Dict[str, Any]]:
    try:
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _write_runtime(path: Path, result: DependencyResult) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = result.to_dict()
        payload["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    except Exception:
        return
