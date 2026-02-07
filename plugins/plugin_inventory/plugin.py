"""
Plugin Inventory - Unified inventory and reconciliation surface.

This plugin reconciles static manifests with runtime and mesh state when available.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from loguru import logger

from core.plugin_manifest import load_manifest


@dataclass
class InventorySource:
    registry_root: Optional[Path]


class PluginInventoryPlugin:
    id = "plugin_inventory"
    version = "0.1.0"
    capabilities = [
        "plugin.inventory.list",
        "plugin.inventory.get",
        "plugin.inventory.health",
        "plugin.inventory.status",
    ]

    def __init__(self, hub: Optional[Any] = None) -> None:
        self.hub = hub
        self.source = InventorySource(registry_root=self._resolve_registry_root())
        self._service = self._get_service()

    def commands(self) -> Dict[str, Any]:
        return {
            "plugin.inventory.list": self.list_inventory,
            "plugin.inventory.get": self.get_plugin,
            "plugin.inventory.health": self.health,
            "plugin.inventory.status": self.status,
        }

    def health(self) -> Dict[str, Any]:
        status = {"ok": True, "plugin": self.id}
        if self._service:
            try:
                status.update(self._service.status())
            except Exception:
                pass
        status["registry_root"] = (
            str(self.source.registry_root) if self.source.registry_root else None
        )
        return status

    def status(self) -> Dict[str, Any]:
        if self._service:
            try:
                return {"ok": True, "status": self._service.status()}
            except Exception:
                pass
        items = self._build_inventory()
        installed = sum(1 for item in items if item.get("installed"))
        running = sum(1 for item in items if item.get("running"))
        mesh = sum(1 for item in items if item.get("mesh_registered"))
        return {
            "ok": True,
            "status": {
                "total": len(items),
                "installed": installed,
                "running": running,
                "mesh_registered": mesh,
            },
        }

    def list_inventory(self) -> Dict[str, Any]:
        if self._service:
            nodes = self._service.list_nodes()
            return {"ok": True, "plugins": nodes, "count": len(nodes)}
        items = self._build_inventory()
        return {"ok": True, "plugins": items, "count": len(items)}

    def get_plugin(self, plugin_id: str) -> Dict[str, Any]:
        if not plugin_id:
            return {"ok": False, "error": "plugin_id is required"}
        if self._service:
            items = self._service.list_nodes()
        else:
            items = self._build_inventory()
        for item in items:
            if item.get("id") == plugin_id:
                return {"ok": True, "plugin": item}
        return {"ok": False, "error": f"plugin '{plugin_id}' not found"}

    def _resolve_registry_root(self) -> Optional[Path]:
        try:
            candidate = Path(__file__).resolve().parents[2]
            if (candidate / "plugins").exists():
                return candidate
        except Exception:
            pass
        try:
            cwd = Path.cwd()
            if (cwd / "plugins").exists():
                return cwd
        except Exception:
            pass
        return None

    def _get_service(self):
        if not self.hub:
            return None
        try:
            from core.plugin_inventory import PluginInventoryService

            return PluginInventoryService(hub=self.hub)
        except Exception:
            return None

    def _scan_manifests(self) -> List[Dict[str, Any]]:
        root = self.source.registry_root
        if root is None:
            return []
        plugins_root = root / "plugins"
        manifests: List[Dict[str, Any]] = []
        if not plugins_root.exists():
            return manifests

        for plugin_dir in plugins_root.iterdir():
            if not plugin_dir.is_dir():
                continue
            name = plugin_dir.name
            if name.startswith(".") or name.startswith("_") or name == "__pycache__":
                continue
            manifest = load_manifest(plugin_dir)
            if not manifest:
                continue
            manifest["_path"] = str(plugin_dir)
            manifests.append(manifest)

        return manifests

    def _build_inventory(self) -> List[Dict[str, Any]]:
        manifests = self._scan_manifests()
        registry: Dict[str, Dict[str, Any]] = {}
        for manifest in manifests:
            pid = manifest.get("name")
            if not pid:
                continue
            registry[pid] = manifest

        runtime_installed: Dict[str, Any] = {}
        runtime_running: List[str] = []
        if self.hub and hasattr(self.hub, "plugin_runtime"):
            try:
                runtime_installed = self.hub.plugin_runtime.list_installed()
            except Exception as exc:
                logger.debug(f"Inventory: runtime list_installed failed: {exc}")
            try:
                runtime_running = self.hub.plugin_runtime.list_running()
            except Exception as exc:
                logger.debug(f"Inventory: runtime list_running failed: {exc}")

        mesh_nodes: Dict[str, Any] = {}
        if self.hub and hasattr(self.hub, "plugin_mesh"):
            try:
                mesh = self.hub.plugin_mesh
                mesh_nodes = getattr(mesh, "nodes", {}) or {}
            except Exception as exc:
                logger.debug(f"Inventory: mesh access failed: {exc}")

        results: List[Dict[str, Any]] = []
        all_ids = set(registry.keys()) | set(runtime_installed.keys())
        for pid in sorted(all_ids):
            manifest = registry.get(pid) or {}
            runtime_spec = runtime_installed.get(pid)
            runtime_version = getattr(runtime_spec, "version", None) if runtime_spec else None
            entry = manifest.get("entry")
            item = {
                "id": pid,
                "version": runtime_version or manifest.get("version") or "unknown",
                "description": manifest.get("description", ""),
                "entry": entry,
                "path": manifest.get("_path"),
                "enabled": bool(manifest.get("enabled", True)),
                "installed": pid in runtime_installed or pid in registry,
                "running": pid in runtime_running,
                "mesh_registered": pid in mesh_nodes,
                "capabilities": _capability_names(manifest.get("capabilities")),
                "source": "runtime" if pid in runtime_installed else "local",
            }
            results.append(item)
        return results


def _capability_names(raw: Any) -> List[str]:
    if not raw:
        return []
    names: List[str] = []
    if isinstance(raw, list):
        for cap in raw:
            if isinstance(cap, dict):
                name = cap.get("name")
                if name:
                    names.append(name)
            elif isinstance(cap, str):
                names.append(cap)
    return sorted({n for n in names if n})


def register(hub: Optional[Any] = None) -> PluginInventoryPlugin:
    return PluginInventoryPlugin(hub)
