"""
Home Server Fallback Strategies - Error Recovery

Implements recovery strategies for home server operations:
- Default health stats (0% usage) on psutil errors
- Limited stats with graceful degradation on permission errors
- Last known stats on timeout
- Service unavailable on import errors
- Health warning (not failure) on high resource detection
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Callable
import logging

logger = logging.getLogger(__name__)


class HomeServerFallbacks:
    """Fallback strategies for home server operations."""

    # Fallback registry: error type -> fallback function
    FALLBACK_MAP: Dict[str, Callable[[Any], Any]] = {
        "psutil_error": lambda ctx: get_default_health_stats(),
        "permission_error": lambda ctx: get_limited_stats(ctx),
        "timeout": lambda ctx: get_last_known_stats(ctx),
        "import_error": lambda ctx: get_service_unavailable(),
        "high_resource_detected": lambda ctx: get_health_warning(ctx),
    }

    @staticmethod
    def get_fallback(error_type: str) -> Optional[Callable]:
        """Get fallback function for error type."""
        return HomeServerFallbacks.FALLBACK_MAP.get(error_type)

    @staticmethod
    def has_fallback(error_type: str) -> bool:
        """Check if fallback exists for error type."""
        return error_type in HomeServerFallbacks.FALLBACK_MAP


def get_default_health_stats() -> Dict[str, Any]:
    """
    Return default health stats (0% usage) on psutil errors.

    Used when psutil is unavailable or fails to retrieve metrics.
    Represents minimal/safe resource state.
    """
    logger.warning("Psutil error - returning default health stats")
    return {
        "status": "unknown",
        "cpu_percent": 0.0,
        "memory_percent": 0.0,
        "disk_percent": 0.0,
        "cpu_count": 0,
        "memory_available": 0,
        "memory_total": 0,
        "error": "psutil_error",
        "message": "Could not retrieve system metrics",
        "timestamp": 0,
    }


def get_limited_stats(context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Return limited stats with graceful degradation on permission errors.

    Used when insufficient permissions prevent full stat retrieval.
    Returns available stats only.
    """
    logger.warning(
        "Permission error - returning limited stats with graceful degradation"
    )

    # Attempt to return what stats are available
    available_stats = context.get("available_stats", {})

    return {
        "status": "degraded",
        "cpu_percent": available_stats.get("cpu_percent", 0.0),
        "memory_percent": available_stats.get("memory_percent", 0.0),
        "disk_percent": None,  # Usually unavailable on permission error
        "cpu_count": available_stats.get("cpu_count", 0),
        "memory_available": available_stats.get("memory_available", 0),
        "memory_total": available_stats.get("memory_total", 0),
        "error": "permission_error",
        "message": "Limited stats - insufficient permissions",
        "degraded": True,
        "timestamp": context.get("timestamp", 0),
    }


def get_last_known_stats(context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Return last known stats on timeout.

    Falls back to cached stats or default if unavailable.
    Represents graceful degradation with previous state.
    """
    last_known = context.get("last_known_stats")

    if last_known:
        logger.debug("Stats request timeout - using last known stats")
        return {
            **last_known,
            "status": "cached",
            "error": "timeout",
            "message": "Using last known stats (request timed out)",
            "cached": True,
        }

    logger.warning("Stats timeout and no cached stats available - using defaults")
    return get_default_health_stats()


def get_service_unavailable() -> Dict[str, Any]:
    """
    Return service unavailable on import errors.

    Used when required modules cannot be imported (psutil, etc).
    Represents completely unavailable service state.
    """
    logger.error("Import error - home server health service unavailable")
    return {
        "status": "unavailable",
        "available": False,
        "error": "import_error",
        "message": "Required modules not available",
        "cpu_percent": 0.0,
        "memory_percent": 0.0,
    }


def get_health_warning(context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Return health warning (not failure) on high resource detection.

    Used when high resource usage is detected but system is still operational.
    Represents warning state, not error state.
    """
    cpu_percent = context.get("cpu_percent", 0.0)
    memory_percent = context.get("memory_percent", 0.0)

    logger.warning(
        f"High resource usage detected - CPU: {cpu_percent}%, Memory: {memory_percent}%"
    )

    return {
        "status": "warning",
        "healthy": False,
        "cpu_percent": cpu_percent,
        "memory_percent": memory_percent,
        "error": "high_resource_detected",
        "warning": "High resource usage detected",
        "cpu_high": cpu_percent > 80.0,
        "memory_high": memory_percent > 80.0,
        "timestamp": context.get("timestamp", 0),
    }


def safe_get_stats_default() -> Dict[str, Any]:
    """
    Safe default for get_stats operation.

    Used when stats cannot be retrieved.
    """
    return {
        "status": "unavailable",
        "cpu_percent": 0.0,
        "memory_percent": 0.0,
        "error": "stats_unavailable",
    }


def safe_health_check_default() -> Dict[str, Any]:
    """
    Safe default for health check operation.

    Used when health status cannot be determined.
    """
    return {
        "healthy": False,
        "status": "unknown",
        "error": "health_check_failed",
    }


def safe_capability_default(capability: str) -> Dict[str, Any]:
    """
    Safe default for capability execution.

    Used when capability cannot be executed.
    """
    return {
        "capability": capability,
        "success": False,
        "error": "capability_unavailable",
    }
