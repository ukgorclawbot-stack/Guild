from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from loguru import logger

from core.plugin_manifest import load_manifest, get_hive_metadata


SUBMODULES = ["Merlin", "MyFortress", "Maelstrom", "AndroidApp", "guild"]


@dataclass
class InventoryNode:
    id: str
    name: str
    type: str
    version: str
    description: str
    source: str
    installed: bool
    running: bool
    mesh_registered: bool
    capabilities: List[str]
    health: str
    last_seen: Optional[str]
    interfaces: List[Dict[str, Any]]
    hive: str = "aas"
    visibility: str = "global"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "type": self.type,
            "version": self.version,
            "description": self.description,
            "source": self.source,
            "installed": self.installed,
            "running": self.running,
            "mesh_registered": self.mesh_registered,
            "capabilities": self.capabilities,
            "health": self.health,
            "last_seen": self.last_seen,
            "interfaces": self.interfaces,
            "hive": self.hive,
            "visibility": self.visibility,
        }


class PluginInventoryService:
    def __init__(self, hub: Any) -> None:
        self.hub = hub

    def list_nodes(self) -> List[Dict[str, Any]]:
        nodes = self._build_inventory()
        return [node.to_dict() for node in nodes]

    def list_capabilities(self) -> Dict[str, List[Dict[str, Any]]]:
        manager = self.hub.plugin_manager
        manager.discover()
        return manager.capabilities.summary()

    def status(self) -> Dict[str, Any]:
        nodes = self._build_inventory()
        installed = sum(1 for node in nodes if node.installed)
        running = sum(1 for node in nodes if node.running)
        mesh = sum(1 for node in nodes if node.mesh_registered)
        services = sum(1 for node in nodes if node.type == "service")
        return {
            "total": len(nodes),
            "installed": installed,
            "running": running,
            "mesh_registered": mesh,
            "services": services,
        }

    def _build_inventory(self) -> List[InventoryNode]:
        manager = self.hub.plugin_manager
        manager.discover()

        installed_meta = {meta.name: meta for meta in self.hub.plugins}
        runtime_installed = self._runtime_installed()
        runtime_running = self._runtime_running()
        mesh_nodes = self._mesh_nodes()
        capability_index = self._capabilities_by_plugin()

        inventory: Dict[str, InventoryNode] = {}

        for plugin_id, meta in installed_meta.items():
            manifest = load_manifest(meta.path)
            node = self._node_from_manifest(
                plugin_id,
                manifest,
                source="local",
                installed=True,
                running=plugin_id in runtime_running,
                mesh_registered=plugin_id in mesh_nodes,
                capabilities=capability_index.get(plugin_id, []),
                last_seen=self._mesh_last_seen(mesh_nodes.get(plugin_id)),
            )
            inventory[plugin_id] = node

        for plugin_id, spec in runtime_installed.items():
            if plugin_id in inventory:
                node = inventory[plugin_id]
                node.installed = True
                node.source = "runtime" if node.source != "service" else node.source
                if node.version == "0.0.0":
                    node.version = spec.version
                continue
            node = InventoryNode(
                id=plugin_id,
                name=plugin_id,
                type="plugin",
                version=spec.version,
                description="",
                source="runtime",
                installed=True,
                running=plugin_id in runtime_running,
                mesh_registered=plugin_id in mesh_nodes,
                capabilities=capability_index.get(plugin_id, []),
                health="running" if plugin_id in runtime_running else "stopped",
                last_seen=self._mesh_last_seen(mesh_nodes.get(plugin_id)),
                interfaces=[],
            )
            inventory[plugin_id] = node

        for plugin_id, info in runtime_running.items():
            if plugin_id not in inventory:
                hello = info.get("hello") or {}
                manifest = hello.get("manifest")
                node = self._node_from_manifest(
                    plugin_id,
                    manifest,
                    source="runtime",
                    installed=plugin_id in runtime_installed,
                    running=True,
                    mesh_registered=plugin_id in mesh_nodes,
                    capabilities=capability_index.get(plugin_id, []),
                    last_seen=self._mesh_last_seen(mesh_nodes.get(plugin_id)),
                )
                inventory[plugin_id] = node
            else:
                inventory[plugin_id].running = True
                inventory[plugin_id].health = "running"

        for submodule in SUBMODULES:
            manifest = load_manifest(Path(submodule))
            if not manifest:
                continue
            plugin_id = manifest.get("name") or submodule.lower()
            if plugin_id in inventory:
                continue
            node = self._node_from_manifest(
                plugin_id,
                manifest,
                source="service",
                installed=True,
                running=False,
                mesh_registered=plugin_id in mesh_nodes,
                capabilities=capability_index.get(plugin_id, []),
                last_seen=self._mesh_last_seen(mesh_nodes.get(plugin_id)),
            )
            inventory[plugin_id] = node

        return list(inventory.values())

    def _runtime_installed(self) -> Dict[str, Any]:
        try:
            return self.hub.plugin_runtime.list_installed()
        except Exception:
            return {}

    def _runtime_running(self) -> Dict[str, Any]:
        try:
            return self.hub.plugin_runtime.list_running()
        except Exception:
            return {}

    def _mesh_nodes(self) -> Dict[str, Any]:
        try:
            mesh = self.hub.plugin_mesh
            if mesh is None:
                return {}
            return mesh.nodes
        except Exception:
            return {}

    def _capabilities_by_plugin(self) -> Dict[str, List[str]]:
        summary = self.hub.plugin_manager.capabilities.summary()
        by_plugin: Dict[str, set[str]] = {}
        for cap_name, providers in summary.items():
            for provider in providers:
                plugin_name = provider.get("plugin")
                if not plugin_name:
                    continue
                by_plugin.setdefault(plugin_name, set()).add(cap_name)
        return {name: sorted(list(caps)) for name, caps in by_plugin.items()}

    def _node_from_manifest(
        self,
        plugin_id: str,
        manifest: Optional[Dict[str, Any]],
        *,
        source: str,
        installed: bool,
        running: bool,
        mesh_registered: bool,
        capabilities: List[str],
        last_seen: Optional[str],
    ) -> InventoryNode:
        payload = manifest or {}
        hive_meta = get_hive_metadata(payload)
        visibility = str(hive_meta.get("visibility") or "global").lower()
        hive = str(hive_meta.get("hive") or "aas").lower()
        if hive == "aas" and "." in plugin_id:
            hive = plugin_id.split(".", 1)[0].lower()
        node = InventoryNode(
            id=plugin_id,
            name=payload.get("name") or plugin_id,
            type=payload.get("type") or "plugin",
            version=payload.get("version") or "0.0.0",
            description=payload.get("description") or "",
            source=source,
            installed=installed,
            running=running,
            mesh_registered=mesh_registered,
            capabilities=capabilities or self._capability_names(payload),
            health="running" if running else "unknown",
            last_seen=last_seen,
            interfaces=payload.get("interfaces") or [],
            hive=hive,
            visibility=visibility,
        )
        return node

    @staticmethod
    def _capability_names(manifest: Dict[str, Any]) -> List[str]:
        names = []
        for cap in manifest.get("capabilities", []) or []:
            if isinstance(cap, dict):
                name = cap.get("name")
            else:
                name = str(cap)
            if name:
                names.append(name)
        return names

    @staticmethod
    def _mesh_last_seen(node: Any) -> Optional[str]:
        if not node:
            return None
        try:
            timestamp = node.last_heartbeat
            if isinstance(timestamp, datetime):
                return timestamp.isoformat()
        except Exception as exc:
            logger.debug(f"Failed to resolve mesh last_seen: {exc}")
        return None
