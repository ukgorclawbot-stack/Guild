"""Fallback strategies for plugin_intent_router plugin."""

from typing import Any, Dict, List, Optional


class FallbackStrategies:
    """Fallback strategies for plugin_intent_router."""

    @staticmethod
    def handle_routing_failure(intent: str) -> Dict[str, Any]:
        """Return fallback response on routing failure."""
        return {
            "intent": intent,
            "routed": False,
            "plugin": None,
            "status": "routing_failed",
        }

    @staticmethod
    def handle_unrecognized_intent(intent: str) -> Dict[str, Any]:
        """Return fallback response for unrecognized intents."""
        return {
            "intent": intent,
            "recognized": False,
            "suggestions": [],
            "status": "intent_unrecognized",
            "fallback": True,
        }

    @staticmethod
    def get_default_plugin() -> Dict[str, Any]:
        """Return default plugin when routing fails."""
        return {
            "plugin": "default_handler",
            "status": "default_fallback",
        }

    @staticmethod
    def disable_routing() -> Dict[str, Any]:
        """Disable intent routing completely."""
        return {"routing_disabled": True, "plugin": None}
