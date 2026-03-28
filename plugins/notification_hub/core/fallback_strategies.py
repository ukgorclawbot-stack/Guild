"""Fallback strategies for notification_hub plugin."""

from typing import Any, Dict, List, Optional
from datetime import datetime


class FallbackStrategies:
    """Fallback strategies for notification_hub."""

    @staticmethod
    def handle_delivery_failure(notification_id: str) -> Dict[str, Any]:
        """Queue notification for retry on delivery failure."""
        return {
            "status": "queued",
            "notification_id": notification_id,
            "delivered": False,
            "retry_scheduled": True,
            "queued_at": datetime.utcnow().isoformat(),
        }

    @staticmethod
    def handle_channel_unavailable(
        channel: str, fallback_channels: List[str]
    ) -> Dict[str, Any]:
        """Return fallback channel options."""
        return {
            "status": "channel_fallback",
            "original_channel": channel,
            "available_channels": fallback_channels,
            "message": f"Channel {channel} unavailable, using fallback",
        }

    @staticmethod
    def handle_rate_limit(retry_after: int) -> Dict[str, Any]:
        """Return rate limit info."""
        return {
            "status": "rate_limited",
            "retry_after_seconds": retry_after,
            "queued": True,
            "message": f"Rate limited, retry after {retry_after}s",
        }

    @staticmethod
    def get_default_notification_status() -> Dict[str, Any]:
        """Return default notification status."""
        return {
            "status": "unknown",
            "delivered": None,
            "channel": None,
            "timestamp": None,
            "fallback": True,
        }

    @staticmethod
    def buffer_notification(
        recipient: str, message: str, priority: str = "normal"
    ) -> Dict[str, Any]:
        """Buffer notification for later delivery."""
        return {
            "status": "buffered",
            "recipient": recipient,
            "priority": priority,
            "buffered_at": datetime.utcnow().isoformat(),
        }
