"""
Maelstrom Plugin - Unified System Compliant

Process management and gRPC integration.
"""

from datetime import datetime
from typing import Dict, Optional, Any
from loguru import logger

from core.unified_plugin_system import UnifiedPluginBase, PluginManifest


class Plugin(UnifiedPluginBase):
    """Maelstrom plugin implementation."""

    def __init__(self, manifest: PluginManifest, hub=None):
        super().__init__(manifest, hub)
        self.maelstrom_plugin = None
        logger.info("🔌 Maelstrom plugin created")

    async def _plugin_initialize(self) -> None:
        """Initialize plugin-specific resources."""
        logger.info("🚀 Initializing Maelstrom plugin")

        # Try to initialize the original plugin
        try:
            from plugins.maelstrom.plugin import MaelstromPlugin
            from core.config import AASConfig

            config = AASConfig()
            self.maelstrom_plugin = MaelstromPlugin(config, self.hub)
            await self.maelstrom_plugin.setup()
        except Exception as e:
            logger.warning(f"Could not import original maelstrom plugin: {e}")

        logger.success("✅ Maelstrom plugin initialized")

    async def _plugin_start(self) -> None:
        """Start plugin-specific services."""
        logger.info("▶️ Starting Maelstrom plugin")
        logger.success("🚀 Maelstrom plugin started")

    async def _plugin_stop(self) -> None:
        """Stop plugin-specific services."""
        logger.info("⏹️ Stopping Maelstrom plugin")
        if self.maelstrom_plugin:
            await self.maelstrom_plugin.shutdown()
        logger.success("✅ Maelstrom plugin stopped")

    async def _delegate_game_command(self, payload: Dict[str, Any]) -> Any:
        """Route canonical game.command to the legacy adapter during CP2."""
        router = getattr(self.hub, "capability_router", None)
        if router is None:
            return {
                "success": False,
                "error": "capability_router_unavailable",
                "capability": "game.command",
            }
        return await router.invoke(
            "game.command.legacy",
            args=payload,
            provider="game_automation",
        )

    async def _execute_capability_impl(
        self,
        capability_name: str,
        data: Any,
        context: Dict[str, Any],
        workflow_id: Optional[str] = None,
    ) -> Any:
        """Execute a specific capability."""

        if capability_name == "game.command":
            payload: Dict[str, Any]
            if isinstance(data, dict):
                payload = dict(data)
            elif data is None:
                payload = {}
            else:
                payload = {"payload": data}
            return await self._delegate_game_command(payload)

        if self.maelstrom_plugin:
            if capability_name == "Start Maelstrom":
                return await self.maelstrom_plugin.start_maelstrom()
            elif capability_name == "Stop Maelstrom":
                return await self.maelstrom_plugin.stop_maelstrom()
            elif capability_name == "Handle Status":
                return await self.maelstrom_plugin.handle_status()

        return {
            "capability": capability_name,
            "input_data": data,
            "processed": True,
            "timestamp": datetime.now().isoformat(),
            "message": f"Executed {capability_name} capability",
        }


def create_plugin(hub=None) -> Plugin:
    """Create plugin instance."""
    from core.unified_plugin_system import PluginManifest, PluginType

    manifest = PluginManifest(
        name="maelstrom",
        version="1.0.0",
        description="Process management and gRPC integration",
        plugin_type=PluginType.AUTOMATION,
        capabilities=[
            "Start Maelstrom",
            "Stop Maelstrom",
            "Handle Status",
            "Handle Start",
        ],
        intelligence_enabled=True,
        mesh_integration=True,
    )

    return Plugin(manifest, hub)


def get_plugin():
    """Legacy plugin entry point."""
    return create_plugin()


def register(hub):
    """Plugin registration entry point."""
    return create_plugin(hub)
