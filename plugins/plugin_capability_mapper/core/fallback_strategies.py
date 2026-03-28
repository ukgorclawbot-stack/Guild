"""Fallback strategies for plugin_capability_mapper plugin."""

from typing import Any, Dict, List, Optional


class FallbackStrategies:
    """Fallback strategies for plugin_capability_mapper."""

    @staticmethod
    def handle_mapping_failure() -> Dict[str, Any]:
        """Return empty mappings on failure."""
        return {"mappings": [], "status": "mapping_failed"}

    @staticmethod
    def handle_capability_mismatch(source: str, target: str) -> Dict[str, Any]:
        """Return fallback response on capability mismatch."""
        return {
            "source": source,
            "target": target,
            "compatible": False,
            "status": "mismatch",
            "fallback": True,
        }

    @staticmethod
    def get_cached_mappings(
        cache: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Return cached mappings if available."""
        if cache:
            return {"mappings": cache, "status": "from_cache"}
        return {"mappings": {}, "status": "no_cache"}

    @staticmethod
    def disable_mapping() -> Dict[str, Any]:
        """Disable capability mapping completely."""
        return {"mapping_disabled": True, "mappings": {}}
