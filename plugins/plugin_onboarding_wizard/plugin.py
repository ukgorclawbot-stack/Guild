"""Onboarding wizard plugin for new/legacy plugins."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from loguru import logger

from core.plugin_manifest import get_hive_metadata, load_manifest_report
from core.plugin_registry import get_hive_roots


class PluginOnboardingWizard:
    id = "plugin_onboarding_wizard"
    version = "0.1.0"
    capabilities = ["onboarding.scan", "onboarding.plan", "onboarding.apply"]

    def __init__(self, hub: Optional[Any] = None) -> None:
        self.hub = hub

    def commands(self) -> Dict[str, Any]:
        return {
            "onboarding.scan": self.scan,
            "onboarding.plan": self.plan,
            "onboarding.apply": self.apply,
        }

    def scan(self, plugin_path: str) -> Dict[str, Any]:
        path = _resolve_plugin_path(plugin_path)
        if not path:
            return {"ok": False, "error": "plugin_path not found"}
        manifest, errors, warnings = load_manifest_report(path)
        missing = _missing_items(path, manifest)
        score = _score(missing)
        return {
            "ok": True,
            "path": str(path),
            "missing": missing,
            "warnings": warnings,
            "errors": errors,
            "score": score,
        }

    def plan(self, plugin_path: str) -> Dict[str, Any]:
        scan = self.scan(plugin_path)
        if not scan.get("ok"):
            return scan
        steps = _plan_steps(scan["missing"])
        return {"ok": True, "steps": steps, "score": scan["score"]}

    def apply(self, plugin_path: str) -> Dict[str, Any]:
        path = _resolve_plugin_path(plugin_path)
        if not path:
            return {"ok": False, "error": "plugin_path not found"}
        manifest, _, _ = load_manifest_report(path)
        missing = _missing_items(path, manifest)
        actions: List[str] = []

        if "manifest" in missing:
            payload = _generate_manifest(path)
            manifest_path = path / "aas-plugin.json"
            manifest_path.write_text(
                json.dumps(payload, indent=2), encoding="utf-8"
            )
            actions.append("created manifest")

        if "hive_metadata" in missing and manifest:
            manifest_path = _manifest_path(path)
            if manifest_path.exists():
                payload = json.loads(
                    manifest_path.read_text(encoding="utf-8")
                )
                if _ensure_hive_metadata(path, payload):
                    manifest_path.write_text(
                        json.dumps(payload, indent=2), encoding="utf-8"
                    )
                    actions.append("updated hive metadata")

        if "entry" in missing:
            entry_path = path / "plugin.py"
            if not entry_path.exists():
                entry_path.write_text(_stub_plugin(), encoding="utf-8")
                actions.append("created plugin.py")

        return {"ok": True, "actions": actions}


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


def _missing_items(path: Path, manifest: Optional[Dict[str, Any]]) -> List[str]:
    missing = []
    if not manifest:
        missing.append("manifest")
        return missing
    hive_meta = get_hive_metadata(manifest)
    if not hive_meta.get("hive"):
        missing.append("hive_metadata")
    entry = manifest.get("entry") or manifest.get("entry_point")
    entry_path = path / (entry or "plugin.py")
    if not entry_path.exists():
        missing.append("entry")
    if not manifest.get("capabilities"):
        missing.append("capabilities")
    return missing


def _score(missing: List[str]) -> float:
    if not missing:
        return 1.0
    base = max(0.0, 1.0 - (len(missing) * 0.2))
    return round(base, 2)


def _plan_steps(missing: List[str]) -> List[str]:
    steps = []
    if "manifest" in missing:
        steps.append("Create aas-plugin.json manifest")
    if "hive_metadata" in missing:
        steps.append("Add hive metadata (extensions.aas.hive)")
    if "entry" in missing:
        steps.append("Add plugin.py entry point")
    if "capabilities" in missing:
        steps.append("Define plugin capabilities")
    if not steps:
        steps.append("Plugin is ready")
    return steps


def _generate_manifest(path: Path) -> Dict[str, Any]:
    caps = _infer_capabilities(path / "plugin.py")
    hive = _resolve_hive(path)
    return {
        "schemaName": "PluginManifest",
        "schemaVersion": "1.0.0",
        "name": path.name,
        "version": "0.1.0",
        "description": f"{path.name} plugin",
        "entry": "plugin.py",
        "type": "plugin",
        "enabled": True,
        "capabilities": [
            {
                "schemaName": "Capability",
                "schemaVersion": "1.0.0",
                "name": name,
                "version": "1.0.0",
            }
            for name in caps
        ],
        "extensions": {"aas": {"hive": hive, "visibility": "global"}},
    }


def _infer_capabilities(source_path: Path) -> List[str]:
    if not source_path.exists():
        return ["general"]
    text = source_path.read_text(encoding="utf-8", errors="ignore")
    methods = re.findall(r"def (\w+)", text)
    excluded = {"__init__", "commands", "register"}
    names = []
    for method in methods:
        if method.startswith("_") or method in excluded:
            continue
        names.append(method.replace("_", "."))
    return names or ["general"]


def _stub_plugin() -> str:
    return (
        '"""Plugin stub."""\n\n'
        "from typing import Any, Dict, Optional\n\n\n"
        "class Plugin:\n"
        "    id = 'plugin_stub'\n"
        "    version = '0.1.0'\n\n"
        "    def __init__(self, hub: Optional[Any] = None) -> None:\n"
        "        self.hub = hub\n\n"
        "    def commands(self) -> Dict[str, Any]:\n"
        "        return {}\n\n\n"
        "def register(hub: Optional[Any] = None) -> Plugin:\n"
        "    return Plugin(hub)\n"
    )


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


def _manifest_path(path: Path) -> Path:
    for name in ("aas-plugin.json", "manifest.json", "plugin.manifest.json"):
        candidate = path / name
        if candidate.exists():
            return candidate
    return path / "aas-plugin.json"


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


def register(hub: Optional[Any] = None) -> PluginOnboardingWizard:
    logger.debug("Onboarding wizard loaded")
    return PluginOnboardingWizard(hub)
