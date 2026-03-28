"""Fallback strategies for llm_router plugin."""

from typing import Any, Dict, List, Optional


class FallbackStrategies:
    """Fallback strategies for llm_router."""

    @staticmethod
    def handle_provider_exhaustion() -> List[str]:
        """Return empty provider list on exhaustion."""
        return []

    @staticmethod
    def handle_routing_failure(
        cached_response: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Return cached response or empty routing."""
        if cached_response:
            return cached_response
        return {"routing_disabled": True, "providers": []}

    @staticmethod
    def disable_routing() -> Dict[str, Any]:
        """Disable routing completely."""
        return {"routing_disabled": True}
