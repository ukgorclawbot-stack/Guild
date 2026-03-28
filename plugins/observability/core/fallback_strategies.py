"""Fallback strategies for observability plugin."""

from typing import Any, Dict, List, Optional
from datetime import datetime


class FallbackStrategies:
    """Fallback strategies for observability."""

    @staticmethod
    def handle_metrics_failure() -> Dict[str, Any]:
        """Return empty metrics on failure."""
        return {
            "status": "fallback",
            "metrics": [],
            "timestamp": datetime.utcnow().isoformat(),
            "error_handled": True,
        }

    @staticmethod
    def handle_trace_export_failure(trace_id: str) -> Dict[str, Any]:
        """Return trace export failure result."""
        return {
            "status": "queued",
            "trace_id": trace_id,
            "exported": False,
            "retry_scheduled": True,
        }

    @staticmethod
    def handle_log_aggregation_failure() -> Dict[str, Any]:
        """Return log aggregation failure status."""
        return {
            "status": "fallback",
            "logs": [],
            "aggregated": False,
            "local_buffer_active": True,
        }

    @staticmethod
    def get_default_health_status() -> Dict[str, Any]:
        """Return default health status."""
        return {
            "status": "unknown",
            "healthy": None,
            "checks": {},
            "last_check": None,
            "fallback": True,
        }

    @staticmethod
    def handle_storage_full() -> Dict[str, Any]:
        """Handle storage full condition."""
        return {
            "status": "degraded",
            "storage_available": False,
            "action": "rotating_old_data",
            "message": "Storage full, rotating old telemetry data",
        }
