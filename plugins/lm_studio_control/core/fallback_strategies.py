"""Fallback strategies for lm_studio_control plugin."""

from typing import Any, Dict


class FallbackStrategies:
    """Fallback strategies for lm_studio_control."""

    @staticmethod
    def handle_request_failure() -> Dict[str, Any]:
        """Return error response on request failure."""
        return {"error": True, "message": "LM Studio request failed"}

    @staticmethod
    def disable_streaming() -> Dict[str, Any]:
        """Disable streaming on failure."""
        return {"streaming_enabled": False}

    @staticmethod
    def return_empty_completion() -> Dict[str, Any]:
        """Return empty completion."""
        return {"completion": "", "error": True}
