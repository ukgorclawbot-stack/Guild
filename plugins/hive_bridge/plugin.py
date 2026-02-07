from __future__ import annotations

from dataclasses import asdict
from typing import Any, Dict, List

from loguru import logger


class Plugin:
    def __init__(self, hub: Any = None, manifest: Dict[str, Any] | None = None):
        self.hub = hub
        self.manifest = manifest or {}

    def setup(self) -> bool:
        try:
            self.announce()
        except Exception as exc:
            logger.warning(f"Hive bridge announce failed: {exc}")
        return True

    def commands(self) -> Dict[str, Any]:
        return {
            "hive.bridge.status": self.status,
            "hive.bridge.announce": self.announce,
        }

    def status(self) -> Dict[str, Any]:
        hives = self._collect_hives()
        return {
            "ok": True,
            "hives": hives,
            "total_hives": len(hives),
        }

    def announce(self) -> Dict[str, Any]:
        payload = self.status()
        if self.hub and hasattr(self.hub, "events"):
            self.hub.events.emit(
                "hive.bridge.announce",
                payload,
                source_component="hive-bridge",
                source_plugin="hive_bridge",
            )
        return payload

    def _collect_hives(self) -> List[Dict[str, Any]]:
        if not self.hub:
            return []
        hive_router = getattr(self.hub, "hive_router", None)
        if hive_router is None:
            return []
        summary = hive_router.list_hives()
        entries: List[Dict[str, Any]] = []
        for info in summary.values():
            if hasattr(info, "__dict__"):
                data = asdict(info)
            else:
                data = dict(info)
            data["plugin_count"] = len(data.get("plugins", []))
            entries.append(data)
        return sorted(entries, key=lambda item: item.get("hive_id", ""))
