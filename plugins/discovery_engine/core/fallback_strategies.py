"""Fallback strategies for discovery_engine plugin."""

from typing import Any, Dict, List, Optional


class FallbackStrategies:
    """Fallback strategies for discovery_engine."""

    @staticmethod
    def handle_discovery_failure() -> Dict[str, Any]:
        """Return empty discovery results on failure."""
        return {"services": [], "plugins": [], "status": "discovery_failed"}

    @staticmethod
    def handle_service_unreachable(service_name: str) -> Dict[str, Any]:
        """Return fallback response when service is unreachable."""
        return {
            "service": service_name,
            "reachable": False,
            "status": "service_unreachable",
            "fallback": True,
        }

    @staticmethod
    def get_cached_discoveries(
        cache: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Return cached discovery results if available."""
        if cache:
            return {"discoveries": cache, "status": "from_cache"}
        return {"discoveries": {}, "status": "no_cache"}

    @staticmethod
    def disable_discovery() -> Dict[str, Any]:
        """Disable discovery engine completely."""
        return {"discovery_disabled": True, "services": [], "plugins": []}
