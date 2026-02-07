"""Manifest diff and sync plugin."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from loguru import logger

from core.plugin_manifest import get_hive_metadata, load_manifest_report
from core.plugin_registry import get_hive_roots


class PluginManifestSync:
    id = "plugin_manifest_sync"
    version = "0.1.0"
    capabilities = ["manifest.diff", "manifest.reconcile", "manifest.write"]

    def __init__(self, hub: Optional[Any] = None) -> None:
        self.hub = hub

    def commands(self) -> Dict[str, Any]:
        return {
            "manifest.diff": self.diff,
            "manifest.reconcile": self.reconcile,
            "manifest.write": self.write,
        }

    def diff(self, plugin_path: str) -> Dict[str, Any]:
        path = _resolve_plugin_path(plugin_path)
        if not path:
            return {"ok": False, "error": "plugin_path not found"}
        manifest, errors, warnings = load_manifest_report(path)
        if not manifest:
            return {"ok": False, "error": "manifest not found"}
        inferred = _infer_capabilities(path)
        manifest_caps = _manifest_capabilities(manifest)
        added = sorted(list(inferred - manifest_caps))
        removed = sorted(list(manifest_caps - inferred))
        missing_fields = _missing_fields(manifest, path)
        return {
            "ok": True,
            "added": added,
            "removed": removed,
            "missing_fields": missing_fields,
            "warnings": warnings,
            "errors": errors,
        }

    def reconcile(self, plugin_path: str, apply: bool = False) -> Dict[str, Any]:
        return self._reconcile(plugin_path, apply=apply)

    def write(self, plugin_path: str) -> Dict[str, Any]:
        return self._reconcile(plugin_path, apply=True)

    def _reconcile(self, plugin_path: str, apply: bool) -> Dict[str, Any]:
        path = _resolve_plugin_path(plugin_path)
        if not path:
            return {"ok": False, "error": "plugin_path not found"}
        manifest, errors, warnings = load_manifest_report(path)
        if not manifest:
            return {"ok": False, "error": "manifest not found"}
        inferred = sorted(list(_infer_capabilities(path)))
        payload = dict(manifest)
        payload.setdefault("version", "0.1.0")
        payload.setdefault("description", "")
        payload.setdefault("entry", "plugin.py")
        payload["capabilities"] = [
            {
                "schemaName": "Capability",
                "schemaVersion": "1.0.0",
                "name": name,
                "version": "1.0.0",
            }
            for name in inferred
        ]
        _ensure_hive_metadata(path, payload)
        if apply:
            manifest_path = _manifest_path(path)
            manifest_path.write_text(
                json.dumps(payload, indent=2), encoding="utf-8"
            )
        return {
            "ok": True,
            "applied": apply,
            "capabilities": inferred,
            "warnings": warnings,
            "errors": errors,
        }


def _resolve_plugin_path(plugin_path: str) -> Optional[Path]:
    if not plugin_path:
        return None
    path = Path(plugin_path)
    if path.exists():
        return path
    candidate = Path("plugins") / plugin_path
    if candidate.exists():
        return candidate
    return None


def _manifest_path(path: Path) -> Path:
    for name in ("aas-plugin.json", "manifest.json", "plugin.manifest.json"):
        candidate = path / name
        if candidate.exists():
            return candidate
    return path / "aas-plugin.json"


def _infer_capabilities(path: Path) -> set[str]:
    entry = "plugin.py"
    manifest, _, _ = load_manifest_report(path)
    if manifest and manifest.get("entry"):
        entry = str(manifest["entry"])
    entry_path = path / entry
    if not entry_path.exists():
        return {"general"}
    text = entry_path.read_text(encoding="utf-8", errors="ignore")
    methods = re.findall(r"def (\w+)", text)
    excluded = {"__init__", "commands", "register"}
    names = {
        method.replace("_", ".")
        for method in methods
        if method not in excluded and not method.startswith("_")
    }
    return names or {"general"}


def _manifest_capabilities(manifest: Dict[str, Any]) -> set[str]:
    names = set()
    for cap in manifest.get("capabilities", []) or []:
        if isinstance(cap, dict):
            name = cap.get("name")
        else:
            name = str(cap)
        if name:
            names.add(name)
    return names


def _missing_fields(manifest: Dict[str, Any], path: Path) -> List[str]:
    missing = []
    for key in ("version", "description", "entry"):
        if not manifest.get(key):
            missing.append(key)
    hive_meta = get_hive_metadata(manifest)
    if not hive_meta.get("hive"):
        missing.append("extensions.aas.hive")
    return missing


def _resolve_hive(path: Path) -> str:
    try:
        resolved = path.resolve()
    except Exception:
        resolved = path
    for hive, root in get_hive_roots():
        try:
            root_path = root.resolve()
        except Exception:
            root_path = root
        try:
            resolved.relative_to(root_path)
            return hive
        except Exception:
            continue
    return "aas"


def _ensure_hive_metadata(path: Path, payload: Dict[str, Any]) -> bool:
    extensions = payload.get("extensions")
    if not isinstance(extensions, dict):
        extensions = {}
    aas_ext = extensions.get("aas")
    if not isinstance(aas_ext, dict):
        aas_ext = {}

    changed = False
    if not aas_ext.get("hive"):
        aas_ext["hive"] = _resolve_hive(path)
        changed = True
    if not aas_ext.get("visibility"):
        aas_ext["visibility"] = "global"
        changed = True

    extensions["aas"] = aas_ext
    payload["extensions"] = extensions
    return changed


def register(hub: Optional[Any] = None) -> PluginManifestSync:
    logger.debug("Manifest sync loaded")
    return PluginManifestSync(hub)
