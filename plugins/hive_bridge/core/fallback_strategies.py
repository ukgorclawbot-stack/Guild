"""
Hive Bridge Fallback Strategies - Error Recovery

Implements recovery strategies for Hive Bridge operations:
- Empty hive list when hub is unavailable
- Default empty status when router is missing
- Fallback announcement (logged) on emit failures
- Raw dict without conversion on conversion errors
- Safe empty response on attribute errors
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Callable, List
import logging

logger = logging.getLogger(__name__)


class HiveBridgeFallbacks:
    """Fallback strategies for Hive Bridge operations."""

    # Fallback registry: error type -> fallback function
    FALLBACK_MAP: Dict[str, Callable[[Any], Any]] = {
        "hub_unavailable": lambda ctx: get_empty_hive_list(),
        "router_missing": lambda ctx: get_default_empty_status(),
        "emit_failed": lambda ctx: get_fallback_announcement(ctx),
        "conversion_error": lambda ctx: get_raw_dict_response(ctx),
        "attribute_error": lambda ctx: get_safe_empty_response(),
    }

    @staticmethod
    def get_fallback(error_type: str) -> Optional[Callable]:
        """Get fallback function for error type."""
        return HiveBridgeFallbacks.FALLBACK_MAP.get(error_type)

    @staticmethod
    def has_fallback(error_type: str) -> bool:
        """Check if fallback exists for error type."""
        return error_type in HiveBridgeFallbacks.FALLBACK_MAP


def get_empty_hive_list() -> Dict[str, Any]:
    """
    Return empty hive list when hub is unavailable.

    Used when Hive Hub cannot be reached or is offline.
    Represents no available hives state.
    """
    logger.warning("Hive Hub unavailable - returning empty hive list")
    return {
        "hives": [],
        "count": 0,
        "status": "hub_unavailable",
        "error": "hub_unavailable",
        "message": "Hive Hub not available",
    }


def get_default_empty_status() -> Dict[str, Any]:
    """
    Return default empty status when router is missing.

    Used when Hive Router cannot be located or initialized.
    Represents router unavailability.
    """
    logger.error("Hive Router missing - returning empty status")
    return {
        "status": "router_missing",
        "error": "router_missing",
        "message": "Hive Router not found",
        "operational": False,
        "hives": [],
    }


def get_fallback_announcement(context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Return fallback announcement (logged) on emit failures.

    Used when announcement emission fails but data is still valid.
    Represents graceful degradation - data persisted, emission failed.
    """
    announcement_data = context.get("announcement_data", {})

    logger.warning(f"Announcement emit failed - logging fallback: {announcement_data}")

    return {
        "status": "emit_failed",
        "error": "emit_failed",
        "announcement": announcement_data,
        "logged": True,
        "persisted": False,
        "message": "Announcement logged but emission failed",
    }


def get_raw_dict_response(context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Return raw dict without conversion on conversion errors.

    Used when data conversion/transformation fails.
    Returns data as-is without applying conversion logic.
    """
    raw_data = context.get("raw_data", {})

    logger.warning("Conversion error - returning raw data without conversion")

    return {
        **raw_data,
        "status": "conversion_error",
        "error": "conversion_error",
        "converted": False,
        "raw": True,
        "message": "Data returned without conversion",
    }


def get_safe_empty_response() -> Dict[str, Any]:
    """
    Return safe empty response on attribute errors.

    Used when required attributes are missing or invalid.
    Represents safe, minimal response state.
    """
    logger.error("Attribute error - returning safe empty response")

    return {
        "status": "attribute_error",
        "error": "attribute_error",
        "data": {},
        "message": "Could not access required attributes",
    }


def safe_status_default() -> Dict[str, Any]:
    """
    Safe default for status operation.

    Used when status cannot be retrieved.
    """
    return {
        "status": "unknown",
        "operational": False,
        "error": "status_unavailable",
    }


def safe_announce_default(hive_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Safe default for announce operation.

    Used when announcement cannot be issued.
    """
    return {
        "success": False,
        "hive_id": hive_id,
        "error": "announce_failed",
        "announced": False,
    }


def safe_collect_hives_default() -> Dict[str, Any]:
    """
    Safe default for collect_hives operation.

    Used when hive collection cannot be attempted.
    """
    return {
        "hives": [],
        "count": 0,
        "error": "collection_failed",
    }


def safe_commands_default() -> Dict[str, Any]:
    """
    Safe default for commands operation.

    Used when commands cannot be retrieved.
    """
    return {
        "commands": [],
        "status": "unavailable",
        "error": "commands_unavailable",
    }
