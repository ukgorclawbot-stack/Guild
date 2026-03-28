"""
Go2rtc Fallback Strategies - Error Recovery

Implements recovery strategies for Go2rtc streaming operations:
- Gracefully disabled status when configuration is missing
- Offline stream status on HTTP errors
- Connection failed status on URL errors
- Default empty streams list on timeout
- Authentication required error on auth failures
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Callable, List
import logging

logger = logging.getLogger(__name__)


class Go2rtcFallbacks:
    """Fallback strategies for Go2rtc operations."""

    # Fallback registry: error type -> fallback function
    FALLBACK_MAP: Dict[str, Callable[[Any], Any]] = {
        "config_missing": lambda ctx: get_gracefully_disabled_status(),
        "http_error": lambda ctx: get_offline_stream_status(ctx),
        "url_error": lambda ctx: get_connection_failed_status(),
        "timeout": lambda ctx: get_default_empty_streams(),
        "auth_error": lambda ctx: get_auth_required_error(),
    }

    @staticmethod
    def get_fallback(error_type: str) -> Optional[Callable]:
        """Get fallback function for error type."""
        return Go2rtcFallbacks.FALLBACK_MAP.get(error_type)

    @staticmethod
    def has_fallback(error_type: str) -> bool:
        """Check if fallback exists for error type."""
        return error_type in Go2rtcFallbacks.FALLBACK_MAP


def get_gracefully_disabled_status() -> Dict[str, Any]:
    """
    Return gracefully disabled status when configuration is missing.

    Used when go2rtc configuration file cannot be found or loaded.
    Represents disabled but recoverable service state.
    """
    logger.warning("Go2rtc configuration missing - service disabled")
    return {
        "status": "disabled",
        "enabled": False,
        "streams": [],
        "error": "config_missing",
        "message": "Configuration file not found",
    }


def get_offline_stream_status(context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Return offline status for stream on HTTP errors.

    Used when HTTP request to stream endpoint fails.
    Represents stream unavailability.
    """
    stream_name = context.get("stream_name", "unknown")
    http_status = context.get("http_status", 0)

    logger.warning(f"HTTP error for stream '{stream_name}' - marking offline")
    return {
        "name": stream_name,
        "status": "offline",
        "available": False,
        "error": "http_error",
        "http_status": http_status,
        "message": f"Stream unavailable (HTTP {http_status})",
    }


def get_connection_failed_status() -> Dict[str, Any]:
    """
    Return connection failed status on URL errors.

    Used when connection to go2rtc endpoint fails (invalid URL, network error, etc).
    """
    logger.error("Go2rtc connection failed - unable to reach endpoint")
    return {
        "status": "connection_failed",
        "connected": False,
        "streams": [],
        "error": "url_error",
        "message": "Cannot connect to go2rtc endpoint",
    }


def get_default_empty_streams() -> Dict[str, Any]:
    """
    Return default empty streams list on timeout.

    Used when stream list request times out.
    Represents empty/unavailable streams state.
    """
    logger.warning("Go2rtc request timeout - returning empty streams list")
    return {
        "status": "timeout",
        "streams": [],
        "count": 0,
        "error": "timeout",
        "message": "Stream list request timed out",
    }


def get_auth_required_error() -> Dict[str, Any]:
    """
    Return authentication required error.

    Used when authentication is required but missing or invalid.
    """
    logger.error("Go2rtc authentication required - request unauthorized")
    return {
        "status": "unauthorized",
        "authenticated": False,
        "streams": [],
        "error": "auth_error",
        "message": "Authentication required",
    }


def safe_list_streams_default() -> Dict[str, Any]:
    """
    Safe default for list_streams operation.

    Used when stream listing cannot be attempted.
    """
    return {
        "streams": [],
        "count": 0,
        "status": "unavailable",
        "error": "list_failed",
    }


def safe_stream_status_default(stream_name: str) -> Dict[str, Any]:
    """
    Safe default for stream_status operation.

    Used when stream status cannot be retrieved.
    """
    return {
        "name": stream_name,
        "status": "unknown",
        "available": False,
        "error": "status_check_failed",
    }


def safe_start_stream_default(stream_name: str) -> Dict[str, Any]:
    """
    Safe default for start_stream operation.

    Used when stream cannot be started.
    """
    return {
        "name": stream_name,
        "success": False,
        "status": "failed_to_start",
        "error": "start_failed",
    }


def safe_stop_stream_default(stream_name: str) -> Dict[str, Any]:
    """
    Safe default for stop_stream operation.

    Used when stream cannot be stopped.
    """
    return {
        "name": stream_name,
        "success": False,
        "error": "stop_failed",
    }


def safe_endpoint_call_default() -> Dict[str, Any]:
    """
    Safe default for endpoint call operations.

    Used when endpoint call cannot be attempted.
    """
    return {
        "success": False,
        "error": "endpoint_unavailable",
    }
