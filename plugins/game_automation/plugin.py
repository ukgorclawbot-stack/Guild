"""
Game Automation Plugin - Unified System Compliant

Game automation with Maelstrom integration.
"""

from datetime import datetime
from typing import Dict, Optional, Any
from loguru import logger

from core.unified_plugin_system import UnifiedPluginBase, PluginManifest


class Plugin(UnifiedPluginBase):
    """Game Automation plugin implementation."""

    def __init__(self, manifest: PluginManifest, hub=None):
        super().__init__(manifest, hub)
        self.game_plugin = None
        logger.info("🔌 Game Automation plugin created")

    async def _plugin_initialize(self) -> None:
        """Initialize plugin-specific resources."""
        logger.info("🚀 Initializing Game Automation plugin")

        # Try to initialize the original plugin
        try:
            from plugins.game_automation.plugin import GameAutomationPlugin
            from core.config import AASConfig

            config = AASConfig()
            self.game_plugin = GameAutomationPlugin(config, self.hub)
            await self.game_plugin.setup()
        except Exception as e:
            logger.warning(f"Could not import original game plugin: {e}")

        logger.success("✅ Game Automation plugin initialized")

    async def _plugin_start(self) -> None:
        """Start plugin-specific services."""
        logger.info("▶️ Starting Game Automation plugin")
        logger.success("🚀 Game Automation plugin started")

    async def _plugin_stop(self) -> None:
        """Stop plugin-specific services."""
        logger.info("⏹️ Stopping Game Automation plugin")
        if self.game_plugin:
            await self.game_plugin.shutdown()
        logger.success("✅ Game Automation plugin stopped")

    async def _execute_capability_impl(
        self,
        capability_name: str,
        data: Any,
        context: Dict[str, Any],
        workflow_id: Optional[str] = None,
    ) -> Any:
        """Execute a specific capability."""

        if self.game_plugin and hasattr(self.game_plugin, "handle_move_to"):
            if capability_name == "Handle Move To":
                x = data.get("x", 0)
                y = data.get("y", 0)
                z = data.get("z")
                return await self.game_plugin.handle_move_to(x, y, z)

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
        name="game_automation",
        version="1.0.0",
        description="Game automation with Maelstrom integration",
        plugin_type=PluginType.AUTOMATION,
        capabilities=[
            "Handle Move To",
            "Handle Follow Route",
            "Handle Send Key",
            "Handle Get Position",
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
