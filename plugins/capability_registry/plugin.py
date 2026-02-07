"""
Capability Registry - Aggregates capabilities from plugin manifests.

This is a lightweight, manifest-backed registry that can optionally
augment with mesh data when running inside the hub.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from loguru import logger

from core.plugin_manifest import load_manifest


@dataclass
class RegistrySource:
    registry_root: Optional[Path]


class CapabilityRegistryPlugin:
    id = "capability_registry"
    version = "0.1.0"
    capabilities = [
        "capability.registry.list",
        "capability.registry.get",
        "capability.registry.search",
        "capability.registry.health",
        "capability.registry.echo",
    ]

    def __init__(self, hub: Optional[Any] = None) -> None:
        self.hub = hub
        self.source = RegistrySource(registry_root=self._resolve_registry_root())
        self._service = self._get_service()

    def commands(self) -> Dict[str, Any]:
        return {
            "capability.registry.list": self.list_capabilities,
            "capability.registry.get": self.get_capability,
            "capability.registry.search": self.search_capabilities,
            "capability.registry.health": self.health,
            "capability.registry.echo": self.echo,
        }

    def health(self) -> Dict[str, Any]:
        return {
            "ok": True,
            "plugin": self.id,
            "registry_root": str(self.source.registry_root)
            if self.source.registry_root
            else None,
        }

    def list_capabilities(self, prefix: Optional[str] = None) -> Dict[str, Any]:
        index = self._build_index()
        records = list(index.values())
        if prefix:
            records = [r for r in records if r["name"].startswith(prefix)]
        records.sort(key=lambda r: r["name"])
        return {"ok": True, "capabilities": records, "count": len(records)}

    def get_capability(self, name: str) -> Dict[str, Any]:
        if not name:
            return {"ok": False, "error": "name is required"}
        index = self._build_index()
        record = index.get(name)
        if not record:
            return {"ok": False, "error": f"capability '{name}' not found"}
        return {"ok": True, "capability": record}

    def search_capabilities(self, query: str) -> Dict[str, Any]:
        if not query:
            return {"ok": False, "error": "query is required"}
        index = self._build_index()
        needle = query.lower()
        results = []
        for record in index.values():
            hay = f"{record.get('name','')} {record.get('description','')}".lower()
            if needle in hay:
                results.append(record)
        results.sort(key=lambda r: r["name"])
        return {"ok": True, "capabilities": results, "count": len(results)}

    def echo(self, message: str = "pong", **context: Any) -> Dict[str, Any]:
        """Simple command for validating the command console path."""
        return {"ok": True, "message": message, "context": context}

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

    def _build_index(self) -> Dict[str, Dict[str, Any]]:
        index: Dict[str, Dict[str, Any]] = {}

        if self._service:
            try:
                summary = self._service.list_capabilities()
                for cap_name, providers in summary.items():
                    index[cap_name] = {
                        "name": cap_name,
                        "version": "0.0.0",
                        "description": "",
                        "providers": providers,
                    }
            except Exception:
                pass

        manifests = self._scan_manifests()
        for manifest in manifests:
            plugin_name = manifest.get("name") or "unknown"
            plugin_version = manifest.get("version") or "unknown"
            for cap in _normalize_caps(manifest.get("capabilities")):
                name = cap.get("name")
                if not name:
                    continue
                record = index.setdefault(
                    name,
                    {
                        "name": name,
                        "version": cap.get("version") or "0.0.0",
                        "description": cap.get("description") or "",
                        "providers": [],
                    },
                )
                if not record.get("description") and cap.get("description"):
                    record["description"] = cap.get("description") or ""
                if record.get("version") == "0.0.0" and cap.get("version"):
                    record["version"] = cap.get("version")
                record["providers"].append(
                    {
                        "plugin": plugin_name,
                        "plugin_version": plugin_version,
                        "contracts": cap.get("contracts", []),
                        "manifest_path": manifest.get("_path"),
                    }
                )

        # Optionally augment with mesh data if running in-process with hub
        if self.hub and hasattr(self.hub, "plugin_mesh"):
            try:
                mesh = self.hub.plugin_mesh
                nodes = getattr(mesh, "nodes", {}) or {}
                for plugin_name, node in nodes.items():
                    for cap in getattr(node, "capabilities", []) or []:
                        name = getattr(cap, "name", None)
                        if not name:
                            continue
                        record = index.setdefault(
                            name,
                            {
                                "name": name,
                                "version": "0.0.0",
                                "description": getattr(cap, "description", "") or "",
                                "providers": [],
                            },
                        )
                        record["providers"].append(
                            {
                                "plugin": plugin_name,
                                "plugin_version": "unknown",
                                "contracts": [],
                                "manifest_path": None,
                                "source": "mesh",
                            }
                        )
            except Exception as exc:
                logger.debug(f"Capability registry mesh augment failed: {exc}")

        return index

    def _get_service(self):
        if not self.hub:
            return None
        try:
            from core.plugin_inventory import PluginInventoryService

            return PluginInventoryService(hub=self.hub)
        except Exception:
            return None


def _normalize_caps(raw: Any) -> List[Dict[str, Any]]:
    caps: List[Dict[str, Any]] = []
    if not raw:
        return caps
    if isinstance(raw, list):
        for cap in raw:
            if isinstance(cap, dict):
                caps.append(cap)
            elif isinstance(cap, str):
                caps.append({"name": cap, "version": "0.0.0"})
    return caps


def register(hub: Optional[Any] = None) -> CapabilityRegistryPlugin:
    return CapabilityRegistryPlugin(hub)
