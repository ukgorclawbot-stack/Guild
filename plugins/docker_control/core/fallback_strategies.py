"""
Docker Control Fallback Strategies - Error Recovery

Implements recovery strategies for Docker operations:
- Safe empty container list defaults
- Cached container state fallback (graceful degradation)
- Partial results from last successful queries
- Default container response on JSON parsing errors
- Unauthorized error responses for auth failures
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Callable, List
import logging

logger = logging.getLogger(__name__)


class DockerControlFallbacks:
    """Fallback strategies for Docker control operations."""

    # Fallback registry: error type -> fallback function
    FALLBACK_MAP: Dict[str, Callable[[Any], Any]] = {
        "daemon_offline": lambda ctx: get_safe_empty_containers(),
        "connection_failed": lambda ctx: get_cached_container_state(ctx),
        "timeout": lambda ctx: get_partial_results(ctx),
        "json_error": lambda ctx: get_default_container_response(),
        "auth_error": lambda ctx: get_unauthorized_response(),
    }

    @staticmethod
    def get_fallback(error_type: str) -> Optional[Callable]:
        """Get fallback function for error type."""
        return DockerControlFallbacks.FALLBACK_MAP.get(error_type)

    @staticmethod
    def has_fallback(error_type: str) -> bool:
        """Check if fallback exists for error type."""
        return error_type in DockerControlFallbacks.FALLBACK_MAP


def get_safe_empty_containers() -> Dict[str, Any]:
    """
    Return safe empty container list when daemon is offline.

    Used when Docker daemon is unavailable or not responding.
    Represents clean, empty container state.
    """
    logger.warning("Docker daemon offline - returning empty container list")
    return {
        "containers": [],
        "count": 0,
        "status": "daemon_offline",
        "timestamp": 0,
    }


def get_cached_container_state(context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Return cached container state from context on connection failure.

    Falls back to safe empty state if cache is unavailable.
    Represents last-known-good container state.
    """
    cache = context.get("cache", {})
    if cache and "containers" in cache:
        logger.debug("Using cached container state as fallback")
        return {
            "containers": cache.get("containers", []),
            "count": len(cache.get("containers", [])),
            "status": "cached",
            "cached": True,
            "timestamp": cache.get("timestamp", 0),
        }

    logger.debug("Cache unavailable - using empty container state")
    return get_safe_empty_containers()


def get_partial_results(context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Return partial results from last successful query on timeout.

    Provides graceful degradation by returning what data is available.
    """
    partial_containers = context.get("partial_containers", [])
    logger.warning(
        f"Timeout - returning partial results ({len(partial_containers)} containers)"
    )
    return {
        "containers": partial_containers,
        "count": len(partial_containers),
        "status": "timeout",
        "partial": True,
        "timestamp": context.get("timestamp", 0),
    }


def get_default_container_response() -> Dict[str, Any]:
    """
    Return default container response on JSON parsing errors.

    Used when response cannot be parsed into valid JSON.
    """
    logger.error("JSON parse error - returning default container response")
    return {
        "containers": [],
        "count": 0,
        "status": "json_error",
        "error": "response_parse_failed",
        "timestamp": 0,
    }


def get_unauthorized_response() -> Dict[str, Any]:
    """
    Return unauthorized error response on auth failures.

    Used when authentication fails (permission denied, invalid credentials, etc).
    """
    logger.error("Authentication error - returning unauthorized response")
    return {
        "containers": [],
        "count": 0,
        "status": "unauthorized",
        "error": "authentication_failed",
        "authenticated": False,
        "timestamp": 0,
    }


def safe_ps_default() -> List[Dict[str, Any]]:
    """
    Safe default for ps (list containers) operation.

    Used when container listing cannot be attempted.
    """
    return []


def safe_logs_default(container_id: str) -> Dict[str, Any]:
    """
    Safe default for logs operation.

    Used when logs cannot be retrieved.
    """
    return {
        "container_id": container_id,
        "logs": "",
        "status": "unavailable",
        "error": "logs_unavailable",
    }


def safe_stats_default(container_id: str) -> Dict[str, Any]:
    """
    Safe default for stats operation.

    Used when container stats cannot be retrieved.
    """
    return {
        "container_id": container_id,
        "status": "unavailable",
        "error": "stats_unavailable",
        "cpu_percent": 0.0,
        "memory_usage": 0,
    }


def safe_compose_default() -> Dict[str, Any]:
    """
    Safe default for compose operations.

    Used when docker-compose operations fail.
    """
    return {
        "status": "unavailable",
        "services": [],
        "error": "compose_unavailable",
    }


def safe_image_response() -> Dict[str, Any]:
    """
    Safe default for image operations.

    Used when image operations fail.
    """
    return {
        "images": [],
        "count": 0,
        "status": "unavailable",
        "error": "images_unavailable",
    }
