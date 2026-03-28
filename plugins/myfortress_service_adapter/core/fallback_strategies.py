"""Fallback strategies for myfortress_service_adapter plugin."""

from typing import Any, Dict, Optional


class FallbackStrategies:
    """Fallback strategies for myfortress_service_adapter."""

    @staticmethod
    def return_service_unavailable() -> Dict[str, Any]:
        """Return service unavailable response."""
        return {"service_available": False, "error": True}

    @staticmethod
    def cached_response(cache: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Return cached response."""
        if cache:
            return cache
        return {"cached": False, "error": True}
