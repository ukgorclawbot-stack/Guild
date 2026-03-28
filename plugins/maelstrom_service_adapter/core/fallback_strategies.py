"""Fallback strategies for maelstrom_service_adapter plugin."""

from typing import Any, Dict


class FallbackStrategies:
    """Fallback strategies for maelstrom_service_adapter."""

    @staticmethod
    def return_endpoint_unavailable() -> Dict[str, Any]:
        """Return endpoint unavailable response."""
        return {"endpoint_available": False, "error": True}

    @staticmethod
    def offline_status() -> Dict[str, Any]:
        """Return offline status."""
        return {"status": "offline", "available": False}
