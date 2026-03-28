"""Fallback strategies for plugin_inventory plugin."""

from typing import Any, Dict, List, Optional


class FallbackStrategies:
    """Fallback strategies for plugin_inventory."""

    @staticmethod
    def handle_inventory_load_failure() -> Dict[str, Any]:
        """Return empty inventory on load failure."""
        return {"plugins": [], "count": 0, "status": "load_failed"}

    @staticmethod
    def handle_plugin_not_found(plugin_id: str) -> Dict[str, Any]:
        """Return fallback response when plugin is not found."""
        return {
            "plugin_id": plugin_id,
            "found": False,
            "status": "not_registered",
            "fallback": True,
        }

    @staticmethod
    def get_cached_inventory(
        cache: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Return cached inventory if available."""
        if cache:
            return {"inventory": cache, "status": "from_cache"}
        return {"inventory": {}, "status": "no_cache"}

    @staticmethod
    def disable_inventory() -> Dict[str, Any]:
        """Disable plugin inventory completely."""
        return {"inventory_disabled": True, "plugins": []}
