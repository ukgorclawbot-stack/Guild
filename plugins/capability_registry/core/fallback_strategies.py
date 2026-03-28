"""Fallback strategies for capability_registry plugin."""

from typing import Any, Dict, List, Optional


class FallbackStrategies:
    """Fallback strategies for capability_registry."""

    @staticmethod
    def handle_registration_failure(capability_id: str) -> Dict[str, Any]:
        """Return fallback response on registration failure."""
        return {
            "capability_id": capability_id,
            "registered": False,
            "status": "registration_failed",
        }

    @staticmethod
    def handle_lookup_failure(capability_id: str) -> Dict[str, Any]:
        """Return fallback response when capability lookup fails."""
        return {
            "capability_id": capability_id,
            "found": False,
            "status": "lookup_failed",
            "fallback": True,
        }

    @staticmethod
    def get_cached_registry(
        cache: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Return cached registry if available."""
        if cache:
            return {"registry": cache, "status": "from_cache"}
        return {"registry": {}, "status": "no_cache"}

    @staticmethod
    def disable_registry() -> Dict[str, Any]:
        """Disable capability registry completely."""
        return {"registry_disabled": True, "capabilities": {}}
