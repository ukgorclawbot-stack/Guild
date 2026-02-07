"""
Notification Hub - wraps core.notification_system.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional


@dataclass
class NotificationState:
    initialized: bool = False


class NotificationHubPlugin:
    id = "notification_hub"
    version = "0.1.0"
    capabilities = [
        "notify.send",
        "notify.unread",
        "notify.health",
    ]

    def __init__(self, hub: Optional[Any] = None) -> None:
        self.hub = hub
        self.state = NotificationState()
        self._system = _get_notification_system()

    def commands(self) -> Dict[str, Any]:
        return {
            "notify.send": self.send_notification,
            "notify.unread": self.list_unread,
            "notify.health": self.health,
        }

    def health(self) -> Dict[str, Any]:
        return {
            "ok": self._system is not None,
            "plugin": self.id,
            "initialized": self.state.initialized,
        }

    def send_notification(
        self,
        notification_id: str,
        title: str,
        message: str,
        level: str = "info",
        channels: Optional[List[str]] = None,
        recipient: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if self._system is None:
            return {"ok": False, "error": "notification system unavailable"}
        if not notification_id or not title or not message:
            return {
                "ok": False,
                "error": "notification_id, title, and message are required",
            }

        results = self._system.send_notification(
            notification_id=notification_id,
            title=title,
            message=message,
            level=_map_level(level),
            channels=_map_channels(channels),
            recipient=recipient,
            metadata=metadata or {},
        )
        self.state.initialized = True
        return {"ok": True, "results": [r.__dict__ for r in results]}

    def list_unread(self) -> Dict[str, Any]:
        if self._system is None:
            return {"ok": False, "error": "notification system unavailable"}
        unread = self._system.get_unread_notifications()
        payload = [n.__dict__ for n in unread]
        self.state.initialized = True
        return {"ok": True, "notifications": payload, "count": len(payload)}


def _get_notification_system():
    try:
        from core.notification_system import NotificationSystem

        return NotificationSystem()
    except Exception:
        return None


def _map_level(level: str):
    try:
        from core.notification_system import NotificationLevel

        return NotificationLevel(level)
    except Exception:
        return None


def _map_channels(channels: Optional[List[str]]):
    if channels is None:
        return None
    try:
        from core.notification_system import NotificationChannel

        mapped = []
        for ch in channels:
            try:
                mapped.append(NotificationChannel(ch))
            except Exception:
                continue
        return mapped
    except Exception:
        return None


def register(hub: Optional[Any] = None) -> NotificationHubPlugin:
    return NotificationHubPlugin(hub)
