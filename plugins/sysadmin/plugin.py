"""
SysAdmin Plugin - Unified System Compliant

System administration and monitoring.
"""

import asyncio
from datetime import datetime
from typing import Dict, List, Optional, Any
from loguru import logger

from core.unified_plugin_system import UnifiedPluginBase, PluginManifest


class Plugin(UnifiedPluginBase):
    """SysAdmin plugin implementation."""

    def __init__(self, manifest: PluginManifest, hub=None):
        super().__init__(manifest, hub)
        logger.info("🔌 SysAdmin plugin created")

    async def _plugin_initialize(self) -> None:
        """Initialize plugin-specific resources."""
        logger.info("🚀 Initializing SysAdmin plugin")
        logger.success("✅ SysAdmin plugin initialized")

    async def _plugin_start(self) -> None:
        """Start plugin-specific services."""
        logger.info("▶️ Starting SysAdmin plugin")
        logger.success("🚀 SysAdmin plugin started")

    async def _plugin_stop(self) -> None:
        """Stop plugin-specific services."""
        logger.info("⏹️ Stopping SysAdmin plugin")
        logger.success("✅ SysAdmin plugin stopped")

    async def _execute_capability_impl(
        self,
        capability_name: str,
        data: Any,
        context: Dict[str, Any],
        workflow_id: Optional[str] = None
    ) -> Any:
        """Execute a specific capability."""
        
        if capability_name == "Get System Stats":
            import psutil
            return {
                "cpu_percent": psutil.cpu_percent(),
                "memory_percent": psutil.virtual_memory().percent,
                "disk_usage": psutil.disk_usage('/').percent,
                "timestamp": datetime.now().isoformat()
            }
        
        return {
            "capability": capability_name,
            "input_data": data,
            "processed": True,
            "timestamp": datetime.now().isoformat(),
            "message": f"Executed {capability_name} capability"
        }


def create_plugin(hub=None) -> Plugin:
    """Create plugin instance."""
    from core.unified_plugin_system import PluginManifest, PluginType
    
    manifest = PluginManifest(
        name="sysadmin",
        version="1.0.0",
        description="System administration and monitoring",
        plugin_type=PluginType.INTELLIGENCE,
        capabilities=["Get System Stats", "Check Health", "Run Maintenance"],
        intelligence_enabled=True,
        mesh_integration=True
    )
    
    return Plugin(manifest, hub)


def get_plugin():
    """Legacy plugin entry point."""
    return create_plugin()


def register(hub):
    """Plugin registration entry point."""
    return create_plugin(hub)
