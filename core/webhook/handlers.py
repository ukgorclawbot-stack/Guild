#!/usr/bin/env python3
"""
Webhook Handlers - Process AlertEnvelope events with pluggable handlers

Implements handlers for:
- SlackHandler: Posts formatted messages to Slack webhooks
- MetricsHandler: Emits Prometheus metrics for webhook events
- EventBusHandler: Publishes to NATS event bus
- LinearForwarder: Routes alerts to Linear API for issue creation/updates
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, List, Optional, Any
from datetime import datetime, timezone
import json
import logging
import asyncio

try:
    import httpx

    HTTPX_AVAILABLE = True
except ImportError:
    HTTPX_AVAILABLE = False

try:
    from prometheus_client import Counter, Histogram

    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False

from .unified_adapter import AlertEnvelope, AlertSeverity, EventSource

logger = logging.getLogger(__name__)

# Global singleton for metrics to avoid registry conflicts
_METRICS_INSTANCE = None


def get_metrics_instance():
    """Get singleton metrics instance."""
    global _METRICS_INSTANCE
    if _METRICS_INSTANCE is None and PROMETHEUS_AVAILABLE:
        try:
            _METRICS_INSTANCE = {
                "webhook_total": Counter(
                    "webhook_events_total",
                    "Total webhook events processed",
                    ["source", "severity"],
                ),
                "webhook_errors": Counter(
                    "webhook_errors_total",
                    "Total webhook processing errors",
                    ["source", "handler"],
                ),
                "webhook_duration": Histogram(
                    "webhook_processing_duration_ms",
                    "Webhook processing duration in milliseconds",
                    ["source"],
                ),
            }
        except ValueError:
            # Metrics already registered in this process
            _METRICS_INSTANCE = {}
    return _METRICS_INSTANCE or {}


@dataclass
class HandlerResult:
    """Result from webhook handler execution."""

    handler_name: str
    success: bool
    message: str
    error: Optional[str] = None
    duration_ms: float = 0.0
    trace_id: str = ""


class WebhookHandler(ABC):
    """Base class for webhook handlers."""

    @abstractmethod
    async def handle(self, envelope: AlertEnvelope) -> HandlerResult:
        """Process an alert envelope.

        Args:
            envelope: The normalized alert envelope

        Returns:
            HandlerResult with success status and details
        """
        pass


class SlackHandler(WebhookHandler):
    """Posts formatted alerts to Slack webhook."""

    def __init__(self, webhook_url: Optional[str] = None):
        """Initialize Slack handler.

        Args:
            webhook_url: Slack incoming webhook URL (or from env var SLACK_WEBHOOK_URL)
        """
        self.webhook_url = webhook_url or ""
        self.name = "SlackHandler"

    async def handle(self, envelope: AlertEnvelope) -> HandlerResult:
        """Send alert to Slack."""
        start = datetime.now(timezone.utc).timestamp()

        if not self.webhook_url:
            logger.warning("Slack webhook URL not configured, skipping")
            return HandlerResult(
                handler_name=self.name,
                success=False,
                message="Slack webhook URL not configured",
                error="No webhook_url provided",
                trace_id=envelope.trace_id,
            )

        try:
            # Format message for Slack
            color = self._get_color_for_severity(envelope.severity)
            blocks = [
                {
                    "type": "header",
                    "text": {
                        "type": "plain_text",
                        "text": f"Alert: {envelope.topic}",
                    },
                },
                {
                    "type": "section",
                    "fields": [
                        {
                            "type": "mrkdwn",
                            "text": f"*Severity*\n{envelope.severity.value.upper()}",
                        },
                        {
                            "type": "mrkdwn",
                            "text": f"*Source*\n{envelope.source.value}",
                        },
                    ],
                },
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": f"*Message*\n{envelope.message}",
                    },
                },
            ]

            # Add labels if present
            if envelope.labels:
                labels_text = "\n".join(
                    [f"• {k}: {v}" for k, v in envelope.labels.items()]
                )
                blocks.append(
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": f"*Labels*\n{labels_text}",
                        },
                    }
                )

            payload = {
                "attachments": [
                    {
                        "color": color,
                        "blocks": blocks,
                        "footer": f"trace_id: {envelope.trace_id}",
                        "ts": int(envelope.timestamp),
                    }
                ]
            }

            if not HTTPX_AVAILABLE:
                logger.error("httpx not available, cannot send to Slack")
                return HandlerResult(
                    handler_name=self.name,
                    success=False,
                    message="httpx library not available",
                    error="Missing dependency",
                    trace_id=envelope.trace_id,
                )

            # Send to Slack
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.webhook_url,
                    json=payload,
                    timeout=10.0,
                )
                response.raise_for_status()

            duration = (datetime.now(timezone.utc).timestamp() - start) * 1000

            return HandlerResult(
                handler_name=self.name,
                success=True,
                message="Posted to Slack",
                duration_ms=duration,
                trace_id=envelope.trace_id,
            )

        except Exception as e:
            logger.error(f"Failed to send to Slack: {e}")
            duration = (datetime.now(timezone.utc).timestamp() - start) * 1000
            return HandlerResult(
                handler_name=self.name,
                success=False,
                message=f"Slack delivery failed",
                error=str(e),
                duration_ms=duration,
                trace_id=envelope.trace_id,
            )

    @staticmethod
    def _get_color_for_severity(severity: AlertSeverity) -> str:
        """Get Slack color for severity level."""
        colors = {
            AlertSeverity.CRITICAL: "danger",  # Red
            AlertSeverity.WARNING: "warning",  # Orange/Yellow
            AlertSeverity.INFO: "good",  # Green
            AlertSeverity.DEBUG: "#808080",  # Gray
        }
        return colors.get(severity, "#808080")


class MetricsHandler(WebhookHandler):
    """Emits Prometheus metrics for webhook events."""

    def __init__(self):
        """Initialize metrics handler."""
        self.name = "MetricsHandler"
        self.metrics = get_metrics_instance()
        self.metrics_available = bool(self.metrics)

    async def handle(self, envelope: AlertEnvelope) -> HandlerResult:
        """Record metrics for this event."""
        start = datetime.now(timezone.utc).timestamp()

        try:
            if self.metrics_available and "webhook_total" in self.metrics:
                self.metrics["webhook_total"].labels(
                    source=envelope.source.value,
                    severity=envelope.severity.value,
                ).inc()

            duration = (datetime.now(timezone.utc).timestamp() - start) * 1000

            return HandlerResult(
                handler_name=self.name,
                success=True,
                message="Metrics recorded",
                duration_ms=duration,
                trace_id=envelope.trace_id,
            )

        except Exception as e:
            logger.error(f"Failed to record metrics: {e}")
            duration = (datetime.now(timezone.utc).timestamp() - start) * 1000
            return HandlerResult(
                handler_name=self.name,
                success=False,
                message="Metrics recording failed",
                error=str(e),
                duration_ms=duration,
                trace_id=envelope.trace_id,
            )


class EventBusHandler(WebhookHandler):
    """Publishes alerts to NATS event bus."""

    def __init__(self, nats_url: Optional[str] = None):
        """Initialize event bus handler.

        Args:
            nats_url: NATS server URL (e.g., "nats://localhost:4222")
        """
        self.nats_url = nats_url or "nats://localhost:4222"
        self.name = "EventBusHandler"
        self.nats_conn = None

    async def handle(self, envelope: AlertEnvelope) -> HandlerResult:
        """Publish alert to NATS."""
        start = datetime.now(timezone.utc).timestamp()

        try:
            # Try to import nats-py
            try:
                import nats
            except ImportError:
                logger.warning("nats-py not available, skipping NATS publish")
                return HandlerResult(
                    handler_name=self.name,
                    success=False,
                    message="nats-py not available",
                    error="Missing dependency",
                    trace_id=envelope.trace_id,
                )

            # Connect to NATS if not already connected
            if self.nats_conn is None or not self.nats_conn.is_connected:
                try:
                    self.nats_conn = await nats.connect(self.nats_url)
                except Exception as e:
                    logger.error(f"Failed to connect to NATS: {e}")
                    return HandlerResult(
                        handler_name=self.name,
                        success=False,
                        message="NATS connection failed",
                        error=str(e),
                        trace_id=envelope.trace_id,
                    )

            # Publish to NATS subject
            subject = f"alerts.{envelope.source.value}.{envelope.severity.value}"
            payload = json.dumps(envelope.to_dict()).encode()

            await self.nats_conn.publish(subject, payload)

            duration = (datetime.now(timezone.utc).timestamp() - start) * 1000

            return HandlerResult(
                handler_name=self.name,
                success=True,
                message=f"Published to {subject}",
                duration_ms=duration,
                trace_id=envelope.trace_id,
            )

        except Exception as e:
            logger.error(f"Failed to publish to NATS: {e}")
            duration = (datetime.now(timezone.utc).timestamp() - start) * 1000
            return HandlerResult(
                handler_name=self.name,
                success=False,
                message="NATS publishing failed",
                error=str(e),
                duration_ms=duration,
                trace_id=envelope.trace_id,
            )

    async def close(self) -> None:
        """Close NATS connection."""
        if self.nats_conn is not None:
            await self.nats_conn.close()


class LinearForwarder(WebhookHandler):
    """Forwards critical alerts to Linear API for issue creation/updates."""

    def __init__(
        self, api_token: Optional[str] = None, project_id: Optional[str] = None
    ):
        """Initialize Linear forwarder.

        Args:
            api_token: Linear API token (or from env var LINEAR_API_TOKEN)
            project_id: Linear project ID for issue creation
        """
        self.api_token = api_token or ""
        self.project_id = project_id or ""
        self.name = "LinearForwarder"
        self.api_url = "https://api.linear.app/graphql"

    async def handle(self, envelope: AlertEnvelope) -> HandlerResult:
        """Forward critical alerts to Linear."""
        start = datetime.now(timezone.utc).timestamp()

        # Only forward critical alerts
        if envelope.severity != AlertSeverity.CRITICAL:
            duration = (datetime.now(timezone.utc).timestamp() - start) * 1000
            return HandlerResult(
                handler_name=self.name,
                success=True,
                message=f"Skipping {envelope.severity.value} severity alert",
                duration_ms=duration,
                trace_id=envelope.trace_id,
            )

        if not self.api_token or not self.project_id:
            logger.warning("Linear API token or project_id not configured, skipping")
            return HandlerResult(
                handler_name=self.name,
                success=False,
                message="Linear credentials not configured",
                error="Missing api_token or project_id",
                trace_id=envelope.trace_id,
            )

        try:
            if not HTTPX_AVAILABLE:
                logger.error("httpx not available, cannot send to Linear")
                return HandlerResult(
                    handler_name=self.name,
                    success=False,
                    message="httpx library not available",
                    error="Missing dependency",
                    trace_id=envelope.trace_id,
                )

            # Create Linear issue via GraphQL
            query = """
            mutation CreateIssue($input: IssueCreateInput!) {
                issueCreate(input: $input) {
                    issue {
                        id
                        identifier
                        title
                    }
                }
            }
            """

            variables = {
                "input": {
                    "teamId": self.project_id,
                    "title": f"Alert: {envelope.topic}",
                    "description": f"{envelope.message}\n\nTrace ID: {envelope.trace_id}",
                    "priority": 1 if envelope.severity == AlertSeverity.CRITICAL else 2,
                }
            }

            headers = {
                "Authorization": f"Bearer {self.api_token}",
                "Content-Type": "application/json",
            }

            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.api_url,
                    json={"query": query, "variables": variables},
                    headers=headers,
                    timeout=10.0,
                )
                response.raise_for_status()
                result = response.json()

            if result.get("errors"):
                error_msg = str(result["errors"])
                logger.error(f"Linear API error: {error_msg}")
                duration = (datetime.now(timezone.utc).timestamp() - start) * 1000
                return HandlerResult(
                    handler_name=self.name,
                    success=False,
                    message="Linear API returned error",
                    error=error_msg,
                    duration_ms=duration,
                    trace_id=envelope.trace_id,
                )

            issue_id = (
                result.get("data", {}).get("issueCreate", {}).get("issue", {}).get("id")
            )
            duration = (datetime.now(timezone.utc).timestamp() - start) * 1000

            return HandlerResult(
                handler_name=self.name,
                success=True,
                message=f"Created Linear issue {issue_id}",
                duration_ms=duration,
                trace_id=envelope.trace_id,
            )

        except Exception as e:
            logger.error(f"Failed to forward to Linear: {e}")
            duration = (datetime.now(timezone.utc).timestamp() - start) * 1000
            return HandlerResult(
                handler_name=self.name,
                success=False,
                message="Linear forwarding failed",
                error=str(e),
                duration_ms=duration,
                trace_id=envelope.trace_id,
            )


class WebhookHandlerRouter:
    """Routes alerts through multiple handlers."""

    def __init__(self):
        """Initialize router with default handlers."""
        self.handlers: Dict[str, WebhookHandler] = {}
        self._setup_default_handlers()

    def _setup_default_handlers(self) -> None:
        """Set up default handlers."""
        self.handlers["metrics"] = MetricsHandler()
        # Slack and other handlers are optional and configured separately

    def register_handler(self, name: str, handler: WebhookHandler) -> None:
        """Register a handler.

        Args:
            name: Handler name
            handler: Handler instance
        """
        self.handlers[name] = handler
        logger.info(f"Registered handler: {name}")

    async def route(self, envelope: AlertEnvelope) -> Dict[str, HandlerResult]:
        """Route envelope through all registered handlers.

        Args:
            envelope: Alert envelope to route

        Returns:
            Dictionary of handler_name -> HandlerResult
        """
        results = {}

        for name, handler in self.handlers.items():
            try:
                result = await handler.handle(envelope)
                results[name] = result
            except Exception as e:
                logger.error(f"Handler {name} raised exception: {e}")
                results[name] = HandlerResult(
                    handler_name=name,
                    success=False,
                    message="Handler raised exception",
                    error=str(e),
                    trace_id=envelope.trace_id,
                )

        return results

    async def close(self) -> None:
        """Close all handlers."""
        for handler in self.handlers.values():
            if hasattr(handler, "close"):
                try:
                    await handler.close()
                except Exception as e:
                    logger.error(f"Error closing handler: {e}")
