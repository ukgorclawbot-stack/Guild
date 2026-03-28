"""
Ngrok Plugin Fallback Strategies - Error Recovery

Implements recovery strategies for Ngrok tunnel operations:
- Tunnel unavailable status when ngrok is not found
- Last known tunnel URL fallback on API unavailability
- Authentication failed status responses
- Unknown tunnel status on timeout
- Existing tunnel info retrieval on already running errors
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Callable
import logging

logger = logging.getLogger(__name__)


class NgrokPluginFallbacks:
    """Fallback strategies for Ngrok tunnel operations."""

    # Fallback registry: error type -> fallback function
    FALLBACK_MAP: Dict[str, Callable[[Any], Any]] = {
        "ngrok_not_found": lambda ctx: get_tunnel_unavailable_status(),
        "api_unavailable": lambda ctx: get_last_known_tunnel_url(ctx),
        "auth_failed": lambda ctx: get_auth_failed_status(),
        "timeout": lambda ctx: get_unknown_tunnel_status(),
        "already_running": lambda ctx: get_existing_tunnel_info(ctx),
    }

    @staticmethod
    def get_fallback(error_type: str) -> Optional[Callable]:
        """Get fallback function for error type."""
        return NgrokPluginFallbacks.FALLBACK_MAP.get(error_type)

    @staticmethod
    def has_fallback(error_type: str) -> bool:
        """Check if fallback exists for error type."""
        return error_type in NgrokPluginFallbacks.FALLBACK_MAP


def get_tunnel_unavailable_status() -> Dict[str, Any]:
    """
    Return tunnel unavailable status when ngrok is not found.

    Used when ngrok binary/installation cannot be located.
    Represents unavailable tunnel service.
    """
    logger.error("Ngrok not found - tunnel unavailable")
    return {
        "status": "unavailable",
        "tunnel_running": False,
        "tunnel_url": None,
        "error": "ngrok_not_found",
        "message": "Ngrok installation not found",
    }


def get_last_known_tunnel_url(context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Return last known tunnel URL on API unavailability.

    Falls back to cached tunnel URL or None if unavailable.
    Represents graceful degradation with cached state.
    """
    last_known_url = context.get("last_known_tunnel_url")

    if last_known_url:
        logger.warning("Ngrok API unavailable - using last known tunnel URL")
        return {
            "status": "degraded",
            "tunnel_running": True,
            "tunnel_url": last_known_url,
            "cached": True,
            "error": "api_unavailable",
            "message": "Using cached tunnel URL",
        }

    logger.warning("Ngrok API unavailable and no cached URL available")
    return {
        "status": "unavailable",
        "tunnel_running": False,
        "tunnel_url": None,
        "cached": False,
        "error": "api_unavailable",
        "message": "API unavailable and no cached URL",
    }


def get_auth_failed_status() -> Dict[str, Any]:
    """
    Return authentication failed status.

    Used when Ngrok authentication fails (invalid token, expired token, etc).
    """
    logger.error("Ngrok authentication failed - tunnel unavailable")
    return {
        "status": "unauthorized",
        "tunnel_running": False,
        "tunnel_url": None,
        "error": "auth_failed",
        "authenticated": False,
        "message": "Authentication failed - check Ngrok token",
    }


def get_unknown_tunnel_status() -> Dict[str, Any]:
    """
    Return unknown tunnel status on timeout.

    Used when tunnel status check times out.
    Represents uncertain but non-failing state.
    """
    logger.warning("Tunnel status check timeout - returning unknown status")
    return {
        "status": "unknown",
        "tunnel_running": None,
        "tunnel_url": None,
        "error": "timeout",
        "message": "Could not determine tunnel status",
    }


def get_existing_tunnel_info(context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Return existing tunnel info when already running.

    Used when tunnel is already running and attempting to start again.
    Returns current tunnel information.
    """
    existing_url = context.get("existing_tunnel_url")
    existing_port = context.get("existing_tunnel_port")

    logger.info("Ngrok tunnel already running - returning existing tunnel info")
    return {
        "status": "already_running",
        "tunnel_running": True,
        "tunnel_url": existing_url,
        "tunnel_port": existing_port,
        "error": "already_running",
        "message": "Tunnel is already running",
        "existing": True,
    }


def safe_tunnel_start_default() -> Dict[str, Any]:
    """
    Safe default for tunnel start operation.

    Used when tunnel start cannot be attempted.
    """
    return {
        "success": False,
        "tunnel_running": False,
        "tunnel_url": None,
        "error": "start_failed",
    }


def safe_tunnel_stop_default() -> Dict[str, Any]:
    """
    Safe default for tunnel stop operation.

    Used when tunnel stop cannot be attempted.
    """
    return {
        "success": False,
        "tunnel_running": True,
        "error": "stop_failed",
    }


def safe_tunnel_restart_default() -> Dict[str, Any]:
    """
    Safe default for tunnel restart operation.

    Used when tunnel restart cannot be attempted.
    """
    return {
        "success": False,
        "tunnel_running": False,
        "tunnel_url": None,
        "error": "restart_failed",
    }


def safe_is_running_default() -> Dict[str, Any]:
    """
    Safe default for is_running check.

    Used when tunnel status cannot be determined.
    """
    return {
        "running": False,
        "tunnel_url": None,
        "error": "status_check_failed",
    }
