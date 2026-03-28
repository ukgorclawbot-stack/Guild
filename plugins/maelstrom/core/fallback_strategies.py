"""Fallback strategies for maelstrom plugin."""

from typing import Any, Dict, Optional


class FallbackStrategies:
    """Fallback strategies for maelstrom."""

    @staticmethod
    def return_empty_snapshot() -> Dict[str, Any]:
        """Return empty snapshot on failure."""
        return {"snapshot": {}, "error": True}

    @staticmethod
    def config_disabled() -> Dict[str, Any]:
        """Return config disabled response."""
        return {"config_enabled": False, "error": True}

    @staticmethod
    def fallback_manifest(
        default_manifest: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Return fallback manifest."""
        if default_manifest:
            return default_manifest
        return {"manifest": {}, "error": True}
