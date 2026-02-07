from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Any

from core.plugin_registry import get_hive_roots, group_plugins_by_hive, resolve_plugin_path
from core.plugin_manifest import load_manifest, get_hive_metadata


@dataclass
class HiveInfo:
    hive_id: str
    roots: List[str]
    plugins: List[str]


class HiveRouter:
    """
    Lightweight hive router/registry.

    Provides hive-aware lookup without changing existing plugin execution paths.
    """

    def __init__(self, hub: Any) -> None:
        self.hub = hub

    def list_hives(self) -> Dict[str, HiveInfo]:
        roots = get_hive_roots()
        grouped = group_plugins_by_hive(self.hub.plugins if hasattr(self.hub, "plugins") else None)
        by_hive: Dict[str, HiveInfo] = {}
        for hive, _path in roots:
            plugins = [meta.name for meta in grouped.get(hive, [])]
            hive_roots = [str(path) for root_hive, path in roots if root_hive == hive]
            by_hive[hive] = HiveInfo(hive_id=hive, roots=hive_roots, plugins=plugins)
        return by_hive

    def get_hive_for_plugin(self, plugin_id: str) -> str:
        for hive, _path in get_hive_roots():
            if plugin_id.startswith(f"{hive}."):
                return hive
        return "aas"

    def is_plugin_global(self, plugin_id: str) -> bool:
        path = resolve_plugin_path(plugin_id)
        if not path:
            return True
        manifest = load_manifest(path)
        if not manifest:
            return True
        meta = get_hive_metadata(manifest)
        visibility = str(meta.get("visibility") or "global").lower()
        return visibility in {"global", "public"}
