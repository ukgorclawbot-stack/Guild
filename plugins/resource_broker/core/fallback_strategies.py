"""Fallback strategies for resource_broker plugin."""

from typing import Any, Dict, List, Optional
from datetime import datetime


class FallbackStrategies:
    """Fallback strategies for resource_broker."""

    @staticmethod
    def handle_allocation_failure(resource_type: str) -> Dict[str, Any]:
        """Queue allocation request on failure."""
        return {
            "status": "queued",
            "resource_type": resource_type,
            "allocated": False,
            "queued_at": datetime.utcnow().isoformat(),
            "priority": "normal",
        }

    @staticmethod
    def handle_resource_unavailable(
        requested: str, alternatives: List[str]
    ) -> Dict[str, Any]:
        """Return alternative resources when primary unavailable."""
        return {
            "status": "unavailable",
            "requested_resource": requested,
            "alternatives": alternatives,
            "message": f"Resource {requested} unavailable, alternatives offered",
        }

    @staticmethod
    def handle_quota_exceeded(
        current: int, limit: int, resource_type: str
    ) -> Dict[str, Any]:
        """Return quota exceeded information."""
        return {
            "status": "quota_exceeded",
            "resource_type": resource_type,
            "current_usage": current,
            "quota_limit": limit,
            "overage": current - limit,
        }

    @staticmethod
    def get_default_resource_status() -> Dict[str, Any]:
        """Return default resource status."""
        return {
            "status": "unknown",
            "allocated": None,
            "resource_id": None,
            "lease_expires": None,
            "fallback": True,
        }

    @staticmethod
    def handle_lease_renewal_failure(resource_id: str) -> Dict[str, Any]:
        """Handle lease renewal failure."""
        return {
            "status": "lease_warning",
            "resource_id": resource_id,
            "renewed": False,
            "action": "graceful_release_recommended",
        }
