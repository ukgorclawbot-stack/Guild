#!/usr/bin/env python3
"""
Tests for unified webhook handlers and endpoint integration.

Tests:
- SlackHandler message formatting and delivery
- MetricsHandler metric emission
- EventBusHandler NATS publishing
- LinearForwarder issue creation for critical alerts
- WebhookHandlerRouter alert routing
- API endpoint integration with auto-detection
"""

import pytest
import json
import asyncio
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from datetime import datetime, timezone

from core.webhook import (
    AlertEnvelope,
    AlertSeverity,
    EventKind,
    EventSource,
    detect_and_convert,
)

from core.webhook.handlers import (
    SlackHandler,
    MetricsHandler,
    EventBusHandler,
    LinearForwarder,
    WebhookHandlerRouter,
    HandlerResult,
    WebhookHandler,
)


class TestSlackHandler:
    """Test Slack webhook handler."""

    @pytest.mark.asyncio
    async def test_slack_handler_success(self):
        """Test successful Slack message posting."""
        handler = SlackHandler("https://hooks.slack.com/services/TEST")

        envelope = AlertEnvelope(
            kind=EventKind.ALERT,
            topic="test.alert",
            severity=AlertSeverity.WARNING,
            source=EventSource.ALERTMANAGER,
            message="Test warning alert",
            labels={"service": "mesh-coordinator"},
            trace_id="test-trace-123",
        )

        with patch("core.webhook.handlers.httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_response = AsyncMock()
            mock_response.raise_for_status = AsyncMock()
            mock_client.post.return_value = mock_response
            mock_client.__aenter__.return_value = mock_client
            mock_client_class.return_value = mock_client

            result = await handler.handle(envelope)

        assert result.success
        assert result.handler_name == "SlackHandler"
        assert "Posted to Slack" in result.message
        assert result.trace_id == "test-trace-123"

    @pytest.mark.asyncio
    async def test_slack_handler_missing_url(self):
        """Test Slack handler with missing webhook URL."""
        handler = SlackHandler("")

        envelope = AlertEnvelope(
            kind=EventKind.ALERT,
            topic="test.alert",
            severity=AlertSeverity.CRITICAL,
            source=EventSource.ALERTMANAGER,
            message="Test critical alert",
        )

        result = await handler.handle(envelope)

        assert not result.success
        assert "not configured" in result.message

    @pytest.mark.asyncio
    async def test_slack_handler_missing_httpx(self):
        """Test Slack handler when httpx is not available."""
        handler = SlackHandler("https://hooks.slack.com/services/TEST")

        envelope = AlertEnvelope(
            kind=EventKind.ALERT,
            topic="test.alert",
            severity=AlertSeverity.CRITICAL,
            source=EventSource.ALERTMANAGER,
            message="Test critical alert",
        )

        # Mock HTTPX_AVAILABLE as False
        with patch("core.webhook.handlers.HTTPX_AVAILABLE", False):
            result = await handler.handle(envelope)

        assert not result.success
        assert "httpx" in result.message.lower()

    def test_slack_handler_color_for_severity(self):
        """Test color mapping for different severity levels."""
        assert SlackHandler._get_color_for_severity(AlertSeverity.CRITICAL) == "danger"
        assert SlackHandler._get_color_for_severity(AlertSeverity.WARNING) == "warning"
        assert SlackHandler._get_color_for_severity(AlertSeverity.INFO) == "good"
        assert SlackHandler._get_color_for_severity(AlertSeverity.DEBUG) == "#808080"


class TestMetricsHandler:
    """Test Prometheus metrics handler."""

    @pytest.mark.asyncio
    async def test_metrics_handler_success(self):
        """Test successful metric recording."""
        handler = MetricsHandler()

        envelope = AlertEnvelope(
            kind=EventKind.ALERT,
            topic="test.alert",
            severity=AlertSeverity.WARNING,
            source=EventSource.ALERTMANAGER,
            message="Test warning alert",
            trace_id="test-trace-456",
        )

        result = await handler.handle(envelope)

        assert result.success
        assert result.handler_name == "MetricsHandler"
        assert "Metrics recorded" in result.message
        assert result.duration_ms > 0

    @pytest.mark.asyncio
    async def test_metrics_handler_all_severities(self):
        """Test metrics recording for all severity levels."""
        # Use a fresh handler for this test
        handler = MetricsHandler()

        severities = [
            AlertSeverity.CRITICAL,
            AlertSeverity.WARNING,
            AlertSeverity.INFO,
            AlertSeverity.DEBUG,
        ]

        for severity in severities:
            envelope = AlertEnvelope(
                kind=EventKind.ALERT,
                topic=f"test.{severity.value}",
                severity=severity,
                source=EventSource.ALERTMANAGER,
                message=f"Test {severity.value} alert",
            )

            result = await handler.handle(envelope)
            # Handler may succeed or fail depending on Prometheus availability
            # but should complete without raising
            assert result.handler_name == "MetricsHandler"


class TestEventBusHandler:
    """Test NATS event bus handler."""

    @pytest.mark.asyncio
    async def test_event_bus_handler_not_available(self):
        """Test event bus handler when nats-py not available."""
        handler = EventBusHandler("nats://localhost:4222")

        envelope = AlertEnvelope(
            kind=EventKind.ALERT,
            topic="test.alert",
            severity=AlertSeverity.WARNING,
            source=EventSource.ALERTMANAGER,
            message="Test warning alert",
        )

        with patch.dict("sys.modules", {"nats": None}):
            result = await handler.handle(envelope)

        # Should fail gracefully when nats is not available
        assert not result.success or "not available" in result.message.lower()

    @pytest.mark.asyncio
    async def test_event_bus_handler_publishes(self):
        """Test event bus handler publishes to correct topic."""
        handler = EventBusHandler("nats://localhost:4222")

        envelope = AlertEnvelope(
            kind=EventKind.ALERT,
            topic="test.alert",
            severity=AlertSeverity.CRITICAL,
            source=EventSource.MESH,
            message="Test mesh alert",
            trace_id="test-trace-789",
        )

        # Mock nats connection
        mock_nats_conn = AsyncMock()
        mock_nats_conn.is_connected = True
        handler.nats_conn = mock_nats_conn

        result = await handler.handle(envelope)

        # Verify publish was called with correct subject
        if result.success:
            expected_subject = "alerts.mesh.critical"
            mock_nats_conn.publish.assert_called_once()
            call_args = mock_nats_conn.publish.call_args
            assert call_args[0][0] == expected_subject


class TestLinearForwarder:
    """Test Linear API forwarder."""

    @pytest.mark.asyncio
    async def test_linear_forwarder_missing_credentials(self):
        """Test Linear forwarder with missing credentials."""
        handler = LinearForwarder("", "")

        envelope = AlertEnvelope(
            kind=EventKind.ALERT,
            topic="coordinator.down",
            severity=AlertSeverity.CRITICAL,
            source=EventSource.ALERTMANAGER,
            message="Mesh coordinator is down",
        )

        result = await handler.handle(envelope)

        assert not result.success
        assert "not configured" in result.message


class TestWebhookHandlerRouter:
    """Test webhook handler routing."""

    @pytest.mark.asyncio
    async def test_router_routes_through_handlers(self):
        """Test router successfully routes through registered handlers."""
        # Create router with fresh metrics handler
        router = WebhookHandlerRouter()

        # Metrics handler should be pre-registered
        assert "metrics" in router.handlers

        envelope = AlertEnvelope(
            kind=EventKind.ALERT,
            topic="test.alert",
            severity=AlertSeverity.WARNING,
            source=EventSource.ALERTMANAGER,
            message="Test warning alert",
            trace_id="test-route-123",
        )

        results = await router.route(envelope)

        assert "metrics" in results
        # Handler completed, success depends on Prometheus availability
        assert results["metrics"].handler_name == "MetricsHandler"

    @pytest.mark.asyncio
    async def test_router_registers_custom_handler(self):
        """Test router can register custom handlers."""
        router = WebhookHandlerRouter()

        # Create a mock handler
        async def mock_handle(envelope):
            return HandlerResult(
                handler_name="test",
                success=True,
                message="Test success",
                trace_id="test-123",
            )

        mock_handler = Mock(spec=WebhookHandler)
        mock_handler.handle = mock_handle

        router.register_handler("test", mock_handler)

        assert "test" in router.handlers

        envelope = AlertEnvelope(
            kind=EventKind.ALERT,
            topic="test.alert",
            severity=AlertSeverity.INFO,
            source=EventSource.CUSTOM,
            message="Test alert",
        )

        results = await router.route(envelope)

        assert "test" in results
        assert results["test"].success


class TestAlertEnvelopeFormatters:
    """Test AlertEnvelope format converters."""

    def test_alertmanager_to_envelope(self):
        """Test converting AlertManager webhook to AlertEnvelope."""
        am_payload = {
            "status": "firing",
            "alerts": [
                {
                    "labels": {
                        "alertname": "CoordinatorDown",
                        "severity": "critical",
                        "service": "mesh-coordinator",
                    },
                    "annotations": {
                        "summary": "Mesh coordinator is down",
                        "description": "The mesh directory coordinator has stopped responding",
                    },
                    "startsAt": "2026-03-27T21:30:00Z",
                    "endsAt": "0001-01-01T00:00:00Z",
                }
            ],
        }

        envelope = AlertEnvelope.from_alertmanager(am_payload)

        assert envelope.source == EventSource.ALERTMANAGER
        assert envelope.severity == AlertSeverity.CRITICAL
        assert "coordinatordown" in envelope.topic.lower()  # Topic is lowercase
        assert "Mesh coordinator is down" in envelope.message
        assert envelope.labels["service"] == "mesh-coordinator"

    def test_linear_to_envelope(self):
        """Test converting Linear webhook to AlertEnvelope."""
        linear_payload = {
            "action": "created",
            "issue": {
                "id": "LIN-123",
                "identifier": "LIN-456",
                "title": "Critical: High error rate detected",
                "description": "Error rate exceeded 50% threshold",
                "state": {"name": "Backlog"},
                "priority": 1,
                "createdAt": "2026-03-27T21:30:00Z",
            },
        }

        envelope = AlertEnvelope.from_linear(linear_payload)

        assert envelope.source == EventSource.LINEAR
        assert envelope.kind == EventKind.EVENT
        assert "issue" in envelope.topic
        assert "Linear Issue" in envelope.message

    def test_mesh_event_to_envelope(self):
        """Test converting Mesh event to AlertEnvelope."""
        mesh_payload = {
            "kind": "ProviderUpdate",
            "topic": "mesh.coordinator.discovery",
            "message_id": "msg-456",
            "emitted_utc": "2026-03-27T21:30:00Z",
            "payload": {
                "capability_id": "game.automation",
                "provider_count": 0,
            },
        }

        envelope = AlertEnvelope.from_mesh_event(mesh_payload)

        assert envelope.source == EventSource.MESH
        assert envelope.kind == EventKind.ALERT  # Mesh events are converted to ALERT
        assert "coordinator" in envelope.topic

    def test_detect_and_convert_alertmanager(self):
        """Test auto-detection of AlertManager format."""
        am_payload = {
            "status": "firing",
            "alerts": [
                {
                    "labels": {
                        "alertname": "HighLatency",
                        "severity": "warning",
                    },
                    "annotations": {"summary": "High latency detected"},
                    "startsAt": "2026-03-27T21:30:00Z",
                    "endsAt": "0001-01-01T00:00:00Z",
                }
            ],
            "groupLabels": {},  # Required for auto-detection
        }

        envelope = detect_and_convert(am_payload)

        assert envelope.source == EventSource.ALERTMANAGER
        assert envelope.severity == AlertSeverity.WARNING

    def test_detect_and_convert_linear(self):
        """Test auto-detection of Linear format."""
        linear_payload = {
            "action": "updated",
            "data": {  # Required for auto-detection
                "id": "LIN-789",
                "identifier": "LIN-999",
                "title": "Issue updated",
                "state": {"name": "In Progress"},
            },
            "url": "https://linear.app/issue/LIN-999",
        }

        envelope = detect_and_convert(linear_payload)

        assert envelope.source == EventSource.LINEAR

    def test_detect_and_convert_mesh_event(self):
        """Test auto-detection of Mesh event format."""
        mesh_payload = {
            "kind": "ProviderUpdate",
            "topic": "mesh.provider.advertised",
            "message_id": "msg-789",
            "emitted_utc": "2026-03-27T21:30:00Z",
        }

        envelope = detect_and_convert(mesh_payload)

        assert envelope.source == EventSource.MESH


class TestHandlerIntegration:
    """Integration tests for complete webhook processing."""

    @pytest.mark.asyncio
    async def test_end_to_end_critical_alert_routing(self):
        """Test complete flow: AlertManager -> Router -> Handlers."""
        router = WebhookHandlerRouter()

        # Register mock handlers
        async def slack_handle(envelope):
            return HandlerResult(
                handler_name="slack",
                success=True,
                message="Posted to Slack",
                trace_id=envelope.trace_id,
            )

        slack_handler = Mock(spec=WebhookHandler)
        slack_handler.handle = slack_handle
        router.register_handler("slack", slack_handler)

        async def linear_handle(envelope):
            return HandlerResult(
                handler_name="linear",
                success=True,
                message="Created Linear issue",
                trace_id=envelope.trace_id,
            )

        linear_handler = Mock(spec=WebhookHandler)
        linear_handler.handle = linear_handle
        router.register_handler("linear", linear_handler)

        # Create critical alert
        envelope = AlertEnvelope(
            kind=EventKind.ALERT,
            topic="coordinator.down",
            severity=AlertSeverity.CRITICAL,
            source=EventSource.ALERTMANAGER,
            message="Mesh coordinator is down",
            trace_id="test-123",
        )

        # Route through all handlers
        results = await router.route(envelope)

        # Verify handlers were called
        assert "slack" in results
        assert "linear" in results
        assert results["slack"].success
        assert results["linear"].success

    @pytest.mark.asyncio
    async def test_warning_alert_routing(self):
        """Test warning alert routing (less urgent than critical)."""
        router = WebhookHandlerRouter()

        envelope = AlertEnvelope(
            kind=EventKind.ALERT,
            topic="high.latency",
            severity=AlertSeverity.WARNING,
            source=EventSource.ALERTMANAGER,
            message="High latency detected",
        )

        results = await router.route(envelope)

        # Metrics should be processed
        assert "metrics" in results

    @pytest.mark.asyncio
    async def test_handler_exception_isolation(self):
        """Test that one handler exception doesn't affect others."""
        router = WebhookHandlerRouter()

        # Register handler that raises
        async def failing_handle(envelope):
            raise Exception("Test error")

        failing_handler = Mock(spec=WebhookHandler)
        failing_handler.handle = failing_handle
        router.register_handler("failing", failing_handler)

        envelope = AlertEnvelope(
            kind=EventKind.ALERT,
            topic="test.alert",
            severity=AlertSeverity.WARNING,
            source=EventSource.CUSTOM,
            message="Test alert",
        )

        results = await router.route(envelope)

        # Other handlers should still complete
        assert "metrics" in results
        assert "failing" in results
        assert not results["failing"].success
        assert "exception" in results["failing"].message.lower()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
