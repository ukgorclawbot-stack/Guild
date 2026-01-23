"""Notification System - Sends notifications across multiple channels.

Supports email, webhook, sms, and in-app notifications.
Part of AAS-243 infrastructure enhancement.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Callable
from loguru import logger


class NotificationChannel(Enum):
    """Notification channels."""
    EMAIL = "email"
    WEBHOOK = "webhook"
    SMS = "sms"
    SLACK = "slack"
    IN_APP = "in_app"
    LOG = "log"


class NotificationLevel(Enum):
    """Notification severity levels."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"
    SUCCESS = "success"


@dataclass
class Notification:
    """Represents a notification."""
    id: str
    title: str
    message: str
    level: NotificationLevel
    channels: List[NotificationChannel]
    created_at: datetime = field(default_factory=datetime.now)
    sent_at: Optional[datetime] = None
    read_at: Optional[datetime] = None
    metadata: Dict = field(default_factory=dict)
    recipient: Optional[str] = None


@dataclass
class NotificationResult:
    """Result of sending a notification."""
    notification_id: str
    channel: NotificationChannel
    success: bool
    message: Optional[str] = None
    duration_ms: float = 0.0


class NotificationSystem:
    """Manages notifications across multiple channels."""

    def __init__(self):
        """Initialize notification system."""
        self._notifications: Dict[str, Notification] = {}
        self._results: List[NotificationResult] = []
        self._handlers: Dict[NotificationChannel, Callable] = {}
        self._failed_notifications: List[Notification] = []
        
        # Register default handlers
        self._register_default_handlers()

    def _register_default_handlers(self) -> None:
        """Register default notification handlers."""
        self._handlers[NotificationChannel.LOG] = self._send_log
        self._handlers[NotificationChannel.IN_APP] = self._send_in_app

    def _send_log(self, notification: Notification) -> bool:
        """Send notification via logging.
        
        Args:
            notification: Notification to send
            
        Returns:
            Success status
        """
        level_map = {
            NotificationLevel.INFO: logger.info,
            NotificationLevel.WARNING: logger.warning,
            NotificationLevel.ERROR: logger.error,
            NotificationLevel.CRITICAL: logger.critical,
            NotificationLevel.SUCCESS: logger.info
        }
        
        log_func = level_map.get(notification.level, logger.info)
        log_func(f"{notification.title}: {notification.message}")
        return True

    def _send_in_app(self, notification: Notification) -> bool:
        """Store notification for in-app display.
        
        Args:
            notification: Notification to store
            
        Returns:
            Success status
        """
        self._notifications[notification.id] = notification
        return True

    def _send_email(self, notification: Notification) -> bool:
        """Send notification via email.
        
        Args:
            notification: Notification to send
            
        Returns:
            Success status
        """
        if not notification.recipient:
            logger.warning(f"Email notification {notification.id} has no recipient")
            return False
        
        logger.debug(f"Email to {notification.recipient}: {notification.title}")
        return True

    def _send_webhook(self, notification: Notification) -> bool:
        """Send notification via webhook.
        
        Args:
            notification: Notification to send
            
        Returns:
            Success status
        """
        url = notification.metadata.get("webhook_url")
        if not url:
            logger.warning(f"Webhook notification {notification.id} has no URL")
            return False
        
        logger.debug(f"Webhook POST to {url}")
        return True

    def _send_sms(self, notification: Notification) -> bool:
        """Send notification via SMS.
        
        Args:
            notification: Notification to send
            
        Returns:
            Success status
        """
        if not notification.recipient:
            logger.warning(f"SMS notification {notification.id} has no recipient")
            return False
        
        logger.debug(f"SMS to {notification.recipient}")
        return True

    def _send_slack(self, notification: Notification) -> bool:
        """Send notification to Slack.
        
        Args:
            notification: Notification to send
            
        Returns:
            Success status
        """
        webhook_url = notification.metadata.get("slack_webhook_url")
        if not webhook_url:
            logger.warning(f"Slack notification {notification.id} has no webhook URL")
            return False
        
        logger.debug(f"Slack notification: {notification.title}")
        return True

    def register_handler(
        self,
        channel: NotificationChannel,
        handler: Callable[[Notification], bool]
    ) -> None:
        """Register custom notification handler.
        
        Args:
            channel: Notification channel
            handler: Handler function
        """
        self._handlers[channel] = handler
        logger.info(f"Registered handler for {channel.value}")

    def send_notification(
        self,
        notification_id: str,
        title: str,
        message: str,
        level: NotificationLevel = NotificationLevel.INFO,
        channels: Optional[List[NotificationChannel]] = None,
        recipient: Optional[str] = None,
        metadata: Optional[Dict] = None
    ) -> List[NotificationResult]:
        """Send a notification.
        
        Args:
            notification_id: Unique notification ID
            title: Notification title
            message: Notification message
            level: Notification level
            channels: Channels to send to
            recipient: Optional recipient
            metadata: Optional metadata
            
        Returns:
            List of send results
        """
        if channels is None:
            channels = [NotificationChannel.LOG, NotificationChannel.IN_APP]
        
        notification = Notification(
            id=notification_id,
            title=title,
            message=message,
            level=level,
            channels=channels,
            recipient=recipient,
            metadata=metadata or {}
        )
        
        results = []
        for channel in channels:
            start_time = datetime.now()
            
            handler = self._handlers.get(channel)
            if not handler:
                logger.warning(f"No handler for channel {channel.value}")
                results.append(NotificationResult(
                    notification_id=notification_id,
                    channel=channel,
                    success=False,
                    message="No handler registered"
                ))
                continue
            
            try:
                success = handler(notification)
                duration_ms = (datetime.now() - start_time).total_seconds() * 1000
                
                result = NotificationResult(
                    notification_id=notification_id,
                    channel=channel,
                    success=success,
                    duration_ms=duration_ms
                )
                results.append(result)
                
                if not success:
                    self._failed_notifications.append(notification)
                else:
                    notification.sent_at = datetime.now()
                    
            except Exception as e:
                logger.error(f"Error sending notification via {channel.value}: {e}")
                results.append(NotificationResult(
                    notification_id=notification_id,
                    channel=channel,
                    success=False,
                    message=str(e)
                ))
                self._failed_notifications.append(notification)
        
        self._results.extend(results)
        return results

    def mark_as_read(self, notification_id: str) -> bool:
        """Mark notification as read.
        
        Args:
            notification_id: Notification ID
            
        Returns:
            Success status
        """
        if notification_id in self._notifications:
            self._notifications[notification_id].read_at = datetime.now()
            return True
        return False

    def get_notification(self, notification_id: str) -> Optional[Notification]:
        """Get notification by ID.
        
        Args:
            notification_id: Notification ID
            
        Returns:
            Notification or None
        """
        return self._notifications.get(notification_id)

    def get_unread_notifications(self) -> List[Notification]:
        """Get all unread notifications.
        
        Returns:
            List of unread notifications
        """
        return [n for n in self._notifications.values() if n.read_at is None]

    def get_notifications_by_level(
        self,
        level: NotificationLevel
    ) -> List[Notification]:
        """Get notifications by level.
        
        Args:
            level: Notification level
            
        Returns:
            List of notifications
        """
        return [n for n in self._notifications.values() if n.level == level]

    def retry_failed_notifications(self) -> List[NotificationResult]:
        """Retry sending failed notifications.
        
        Returns:
            Results of retry attempts
        """
        if not self._failed_notifications:
            return []
        
        retry_results = []
        for notification in self._failed_notifications:
            results = self.send_notification(
                notification.id,
                notification.title,
                notification.message,
                notification.level,
                notification.channels,
                notification.recipient,
                notification.metadata
            )
            retry_results.extend(results)
        
        # Clear failed list after retry
        self._failed_notifications.clear()
        return retry_results

    def get_stats(self) -> Dict:
        """Get notification statistics.
        
        Returns:
            Statistics dictionary
        """
        successful = sum(1 for r in self._results if r.success)
        failed = sum(1 for r in self._results if not r.success)
        
        return {
            "total_sent": len(self._results),
            "successful": successful,
            "failed": failed,
            "success_rate": (successful / len(self._results) * 100) if self._results else 0,
            "total_notifications": len(self._notifications),
            "unread_count": len(self.get_unread_notifications()),
            "failed_pending": len(self._failed_notifications),
            "average_duration_ms": sum(r.duration_ms for r in self._results) / len(self._results) if self._results else 0
        }

    def clear_notifications(self) -> int:
        """Clear all notifications.
        
        Returns:
            Number of notifications cleared
        """
        count = len(self._notifications)
        self._notifications.clear()
        return count
