"""Fallback strategies for capability_miner plugin."""

from typing import Any, Dict, List, Optional


class FallbackStrategies:
    """Fallback strategies for capability_miner."""

    @staticmethod
    def handle_extraction_failure() -> Dict[str, Any]:
        """Return empty capabilities on extraction failure."""
        return {"capabilities": [], "status": "extraction_failed"}

    @staticmethod
    def handle_plugin_not_found(plugin_name: str) -> Dict[str, Any]:
        """Return fallback response when plugin is not found."""
        return {
            "plugin": plugin_name,
            "capabilities": [],
            "status": "plugin_not_found",
            "fallback": True,
        }

    @staticmethod
    def get_cached_capabilities(
        cache: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Return cached capabilities if available."""
        if cache:
            return {"capabilities": cache, "status": "from_cache"}
        return {"capabilities": [], "status": "no_cache"}

    @staticmethod
    def disable_mining() -> Dict[str, Any]:
        """Disable capability mining completely."""
        return {"mining_disabled": True, "capabilities": []}
