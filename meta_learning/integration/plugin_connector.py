"""Connector for AAS plugins to meta-learning services."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

from ..core.base import BaseComponent


@dataclass
class PluginConnection:
    """Represents an active plugin connection."""

    plugin_id: str
    name: str
    status: str
    connected_at: datetime
    capabilities: List[str]


class PluginConnector(BaseComponent):
    """Manages discovery and connection of AAS plugins."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("plugin_connector", config)
        self.connection_timeout = self.config.get("connection_timeout", 30)
        self.available_plugins = self.config.get("available_plugins", [])
        self.connected_plugins: Dict[str, PluginConnection] = {}

    def initialize(self) -> None:
        """Initialize the plugin connector."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError("Invalid configuration for PluginConnector")
        self._initialized = True

    def validate_config(self) -> bool:
        """Validate connector configuration."""
        if self.connection_timeout <= 0:
            self.logger.error("connection_timeout must be > 0")
            return False
        return True

    async def discover_plugins(self) -> List[Dict[str, Any]]:
        """Discover available plugins."""
        return list(self.available_plugins)

    async def connect_plugin(self, plugin_info: Dict[str, Any]) -> Dict[str, Any]:
        """Connect to a plugin based on provided metadata."""
        plugin_id = plugin_info.get("plugin_id", plugin_info.get("id", "unknown"))
        connection = PluginConnection(
            plugin_id=plugin_id,
            name=plugin_info.get("name", plugin_id),
            status="connected",
            connected_at=datetime.now(),
            capabilities=list(plugin_info.get("capabilities", [])),
        )
        self.connected_plugins[plugin_id] = connection
        return {
            "plugin_id": plugin_id,
            "connected": True,
            "capabilities": connection.capabilities,
            "timestamp": connection.connected_at.isoformat(),
        }

    async def disconnect_plugin(self, plugin_id: str) -> Dict[str, Any]:
        """Disconnect a plugin."""
        connection = self.connected_plugins.pop(plugin_id, None)
        return {
            "plugin_id": plugin_id,
            "disconnected": connection is not None,
        }

    def get_status(self) -> Dict[str, Any]:
        """Return connector status."""
        return {
            "connected_plugins": len(self.connected_plugins),
            "available_plugins": len(self.available_plugins),
            "connection_timeout": self.connection_timeout,
        }
