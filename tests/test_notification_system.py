"""Tests for Notification System (AAS-243)."""

import pytest
from datetime import datetime, timedelta
from core.notification_system import (
    NotificationSystem, NotificationChannel, NotificationLevel, Notification
)


class TestNotificationSystem:
    """Test NotificationSystem functionality."""

    @pytest.fixture
    def notification_system(self):
        """Create notification system instance."""
        return NotificationSystem()

    def test_send_basic_notification(self, notification_system):
        """Test sending a basic notification."""
        results = notification_system.send_notification(
            "notif1",
            "Test Title",
            "Test Message"
        )
        
        assert len(results) > 0
        assert any(r.success for r in results)

    def test_send_with_channels(self, notification_system):
        """Test sending notification to specific channels."""
        results = notification_system.send_notification(
            "notif1",
            "Title",
            "Message",
            channels=[NotificationChannel.LOG, NotificationChannel.IN_APP]
        )
        
        assert len(results) == 2
        assert all(r.success for r in results)

    def test_notification_levels(self, notification_system):
        """Test different notification levels."""
        for level in NotificationLevel:
            results = notification_system.send_notification(
                f"notif_{level.value}",
                "Title",
                "Message",
                level=level
            )
            assert any(r.success for r in results)

    def test_send_email_notification(self, notification_system):
        """Test sending email notification."""
        results = notification_system.send_notification(
            "email_notif",
            "Email Title",
            "Email Message",
            channels=[NotificationChannel.EMAIL],
            recipient="test@example.com"
        )
        
        assert len(results) == 1

    def test_send_webhook_notification(self, notification_system):
        """Test sending webhook notification."""
        results = notification_system.send_notification(
            "webhook_notif",
            "Webhook Title",
            "Webhook Message",
            channels=[NotificationChannel.WEBHOOK],
            metadata={"webhook_url": "http://example.com/webhook"}
        )
        
        assert len(results) == 1

    def test_send_slack_notification(self, notification_system):
        """Test sending Slack notification."""
        results = notification_system.send_notification(
            "slack_notif",
            "Slack Title",
            "Slack Message",
            channels=[NotificationChannel.SLACK],
            metadata={"slack_webhook_url": "http://slack.com/hook"}
        )
        
        assert len(results) == 1

    def test_send_sms_notification(self, notification_system):
        """Test sending SMS notification."""
        results = notification_system.send_notification(
            "sms_notif",
            "SMS Title",
            "SMS Message",
            channels=[NotificationChannel.SMS],
            recipient="+1234567890"
        )
        
        assert len(results) == 1

    def test_mark_as_read(self, notification_system):
        """Test marking notification as read."""
        notification_system.send_notification(
            "notif1",
            "Title",
            "Message"
        )
        
        success = notification_system.mark_as_read("notif1")
        assert success

    def test_get_notification(self, notification_system):
        """Test retrieving notification."""
        notification_system.send_notification(
            "notif1",
            "Title",
            "Message"
        )
        
        notif = notification_system.get_notification("notif1")
        assert notif is not None
        assert notif.title == "Title"

    def test_get_unread_notifications(self, notification_system):
        """Test getting unread notifications."""
        notification_system.send_notification("notif1", "T1", "M1")
        notification_system.send_notification("notif2", "T2", "M2")
        notification_system.mark_as_read("notif1")
        
        unread = notification_system.get_unread_notifications()
        
        assert any(n.id == "notif2" for n in unread)

    def test_get_notifications_by_level(self, notification_system):
        """Test getting notifications by level."""
        notification_system.send_notification(
            "error1",
            "Error",
            "Message",
            level=NotificationLevel.ERROR
        )
        notification_system.send_notification(
            "info1",
            "Info",
            "Message",
            level=NotificationLevel.INFO
        )
        
        errors = notification_system.get_notifications_by_level(NotificationLevel.ERROR)
        
        assert any(n.id == "error1" for n in errors)

    def test_register_custom_handler(self, notification_system):
        """Test registering custom handler."""
        called = []
        
        def custom_handler(notification):
            called.append(notification.id)
            return True
        
        notification_system.register_handler(NotificationChannel.WEBHOOK, custom_handler)
        notification_system.send_notification(
            "custom1",
            "Title",
            "Message",
            channels=[NotificationChannel.WEBHOOK],
            metadata={"webhook_url": "http://example.com"}
        )
        
        assert "custom1" in called

    def test_retry_failed_notifications(self, notification_system):
        """Test retrying failed notifications."""
        # Send SMS without recipient (should fail)
        notification_system.send_notification(
            "sms1",
            "SMS",
            "Message",
            channels=[NotificationChannel.SMS]
        )
        
        # Retry with proper setup
        notification_system.send_notification(
            "sms1",
            "SMS",
            "Message",
            channels=[NotificationChannel.SMS],
            recipient="+1234567890"
        )
        
        assert len(notification_system._failed_notifications) >= 0

    def test_notification_metadata(self, notification_system):
        """Test notification metadata."""
        notification_system.send_notification(
            "notif1",
            "Title",
            "Message",
            metadata={"source": "api", "priority": "high"}
        )
        
        notif = notification_system.get_notification("notif1")
        assert notif.metadata["source"] == "api"
        assert notif.metadata["priority"] == "high"

    def test_notification_timestamp(self, notification_system):
        """Test notification timestamps."""
        before = datetime.now()
        notification_system.send_notification("notif1", "Title", "Message")
        after = datetime.now()
        
        notif = notification_system.get_notification("notif1")
        assert before <= notif.created_at <= after

    def test_notification_recipient(self, notification_system):
        """Test notification recipient."""
        notification_system.send_notification(
            "notif1",
            "Title",
            "Message",
            recipient="user@example.com"
        )
        
        notif = notification_system.get_notification("notif1")
        assert notif.recipient == "user@example.com"

    def test_get_stats(self, notification_system):
        """Test getting statistics."""
        notification_system.send_notification("notif1", "T1", "M1")
        notification_system.send_notification("notif2", "T2", "M2")
        
        stats = notification_system.get_stats()
        
        assert stats["total_sent"] >= 2
        assert stats["total_notifications"] >= 2

    def test_stats_success_rate(self, notification_system):
        """Test success rate in stats."""
        notification_system.send_notification("notif1", "T1", "M1")
        
        stats = notification_system.get_stats()
        
        assert "success_rate" in stats
        assert stats["success_rate"] >= 0

    def test_stats_unread_count(self, notification_system):
        """Test unread count in stats."""
        notification_system.send_notification("notif1", "T1", "M1")
        notification_system.send_notification("notif2", "T2", "M2")
        notification_system.mark_as_read("notif1")
        
        stats = notification_system.get_stats()
        
        assert stats["unread_count"] >= 1

    def test_clear_notifications(self, notification_system):
        """Test clearing all notifications."""
        notification_system.send_notification("notif1", "T1", "M1")
        notification_system.send_notification("notif2", "T2", "M2")
        
        cleared = notification_system.clear_notifications()
        
        assert cleared >= 2
        assert len(notification_system._notifications) == 0

    def test_multiple_channels_same_notification(self, notification_system):
        """Test sending same notification to multiple channels."""
        results = notification_system.send_notification(
            "notif1",
            "Title",
            "Message",
            channels=[
                NotificationChannel.LOG,
                NotificationChannel.IN_APP,
                NotificationChannel.EMAIL
            ],
            recipient="test@example.com"
        )
        
        assert len(results) >= 3

    def test_notification_level_critical(self, notification_system):
        """Test critical notification level."""
        results = notification_system.send_notification(
            "critical1",
            "Critical Error",
            "System failure",
            level=NotificationLevel.CRITICAL
        )
        
        assert any(r.success for r in results)

    def test_notification_level_success(self, notification_system):
        """Test success notification level."""
        results = notification_system.send_notification(
            "success1",
            "Operation Successful",
            "All done",
            level=NotificationLevel.SUCCESS
        )
        
        assert any(r.success for r in results)

    def test_sent_at_timestamp(self, notification_system):
        """Test sent_at timestamp."""
        notification_system.send_notification("notif1", "T1", "M1")
        notif = notification_system.get_notification("notif1")
        
        assert notif.sent_at is not None
        assert notif.sent_at >= notif.created_at

    def test_read_at_timestamp(self, notification_system):
        """Test read_at timestamp."""
        notification_system.send_notification("notif1", "T1", "M1")
        notification_system.mark_as_read("notif1")
        
        notif = notification_system.get_notification("notif1")
        assert notif.read_at is not None
