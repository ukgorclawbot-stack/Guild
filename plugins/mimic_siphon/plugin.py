"""Expose Mimic feature siphoning as a reusable Guild tool."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from core.mimic_siphon import siphon_feature as siphon_feature_core


class MimicSiphonPlugin:
    id = "mimic_siphon"
    version = "0.1.0"
    capabilities = [
        "mimic.siphon_feature",
        "mimic.tools.health",
    ]

    def commands(self) -> dict[str, Any]:
        return {
            "mimic.siphon_feature": self.siphon_feature,
            "mimic.tools.health": self.health,
        }

    def health(self) -> dict[str, Any]:
        return {
            "ok": True,
            "plugin": self.id,
            "version": self.version,
        }

    async def siphon_feature(self, request: dict[str, Any]) -> dict[str, Any]:
        source_description = str(request.get("source_description") or "").strip()
        target_name = str(request.get("target_name") or "").strip()
        if not source_description or not target_name:
            return {
                "status": "error",
                "message": "source_description and target_name are required",
            }

        plugin_dir = request.get("plugin_dir") or "plugins"
        return await siphon_feature_core(
            source_description=source_description,
            target_name=target_name,
            plugin_dir=Path(plugin_dir),
            master_adapter=bool(request.get("master_adapter", True)),
            source_code=request.get("source_code"),
        )


def register(hub: Any | None = None) -> MimicSiphonPlugin:
    del hub
    return MimicSiphonPlugin()
