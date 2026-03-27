#!/usr/bin/env python3
"""
Unified Webhook Adapter for multiple webhook formats

Converts AlertManager, Linear, and Mesh events into a normalized format,
then routes to appropriate handlers (Slack, webhooks, email, etc).

Supports:
- AlertManager webhooks (Prometheus alerts)
- Linear webhooks (issue updates, creations)
- NATS Mesh events (coordination, provider updates)
- Custom event formats

The AlertEnvelope is the normalized format used throughout.
"""

from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Any
from enum import Enum
from datetime import datetime, timezone
import json
import logging

logger = logging.getLogger(__name__)


class AlertSeverity(str, Enum):
    """Alert severity levels"""

    CRITICAL = "critical"
    WARNING = "warning"
    INFO = "info"
    DEBUG = "debug"


class EventKind(str, Enum):
    """Type of event"""

    ALERT = "alert"
    EVENT = "event"
    NOTIFICATION = "notification"


class EventSource(str, Enum):
    """Source of the event"""

    ALERTMANAGER = "alertmanager"
    LINEAR = "linear"
    MESH = "mesh"
    CUSTOM = "custom"


@dataclass
class AlertEnvelope:
    """
    Normalized alert/event format for unified webhook handling.

    All webhook sources are converted to this format before processing.
    This enables routing, filtering, and handling to be source-agnostic.
    """

    # Core identity
    kind: EventKind  # alert, event, notification
    topic: str  # e.g., "mesh.coordinator.down", "linear.issue_update"
    severity: AlertSeverity  # critical, warning, info, debug
    source: EventSource  # Where did this come from?

    # Content
    message: str  # Human-readable summary
    labels: Dict[str, str] = field(default_factory=dict)  # Context labels
    annotations: Dict[str, str] = field(default_factory=dict)  # Additional info

    # Tracing & correlation
    trace_id: str = ""  # For distributed tracing
    message_id: str = ""  # Unique message ID

    # Timing
    timestamp: float = field(
        default_factory=lambda: datetime.now(timezone.utc).timestamp()
    )

    def __post_init__(self):
        """Validate envelope after creation"""
        if not self.message:
            raise ValueError("message is required")
        if not self.topic:
            raise ValueError("topic is required")

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            "kind": self.kind.value,
            "topic": self.topic,
            "severity": self.severity.value,
            "source": self.source.value,
            "message": self.message,
            "labels": self.labels,
            "annotations": self.annotations,
            "trace_id": self.trace_id,
            "message_id": self.message_id,
            "timestamp": self.timestamp,
        }

    @staticmethod
    def from_alertmanager(payload: Dict[str, Any]) -> "AlertEnvelope":
        """
        Convert AlertManager webhook to AlertEnvelope.

        AlertManager sends:
        {
            "status": "firing" | "resolved",
            "alerts": [
                {
                    "labels": {"alertname": "...", "severity": "...", ...},
                    "annotations": {"summary": "...", "description": "..."},
                    "startsAt": "2026-03-27T21:30:00Z",
                    "endsAt": "0001-01-01T00:00:00Z",
                }
            ],
            "groupLabels": {...},
            "commonLabels": {...},
            "commonAnnotations": {...},
            "externalURL": "...",
            "version": "4",
            "groupKey": "...",
        }
        """
        alerts = payload.get("alerts", [])
        if not alerts:
            raise ValueError("AlertManager payload must have at least one alert")

        # Use first alert (most alerts are grouped)
        alert = alerts[0]
        labels = alert.get("labels", {})
        annotations = alert.get("annotations", {})

        # Extract severity
        severity_str = labels.get("severity", "info").lower()
        try:
            severity = AlertSeverity(severity_str)
        except ValueError:
            severity = AlertSeverity.INFO

        # Extract alert name (becomes topic)
        alert_name = labels.get("alertname", "unknown")
        topic = f"alertmanager.{alert_name.lower()}"

        # Determine status
        status = payload.get("status", "firing")

        # Build message
        summary = annotations.get("summary", "")
        description = annotations.get("description", "")
        message = f"{alert_name}: {summary}" if summary else alert_name
        if description:
            message += f" - {description}"

        return AlertEnvelope(
            kind=EventKind.ALERT,
            topic=topic,
            severity=severity,
            source=EventSource.ALERTMANAGER,
            message=message,
            labels=labels,
            annotations=annotations,
            message_id=payload.get("groupKey", ""),
            trace_id=labels.get("trace_id", ""),
        )

    @staticmethod
    def from_linear(payload: Dict[str, Any]) -> "AlertEnvelope":
        """
        Convert Linear webhook to AlertEnvelope.

        Linear sends:
        {
            "action": "create" | "update" | "delete",
            "type": "Issue",
            "createdAt": "2026-03-27T21:30:00Z",
            "data": {
                "id": "TEAM-123",
                "title": "Issue title",
                "state": {"name": "In Progress"},
                "priority": {"name": "Urgent"},
                "assignee": {...},
            },
            "url": "https://linear.app/issues/TEAM-123",
        }
        """
        action = payload.get("action", "update")
        data = payload.get("data", {})
        issue_id = data.get("id", "unknown")
        title = data.get("title", "")

        # Map Linear priority to severity
        priority = data.get("priority", {}).get("name", "").lower()
        severity_map = {
            "urgent": AlertSeverity.CRITICAL,
            "high": AlertSeverity.WARNING,
            "medium": AlertSeverity.INFO,
            "low": AlertSeverity.DEBUG,
        }
        severity = severity_map.get(priority, AlertSeverity.INFO)

        # Topic includes action
        topic = f"linear.issue_{action}"

        message = f"Linear Issue {issue_id}: {title}"

        return AlertEnvelope(
            kind=EventKind.EVENT,
            topic=topic,
            severity=severity,
            source=EventSource.LINEAR,
            message=message,
            labels={
                "issue_id": issue_id,
                "action": action,
                "priority": priority,
                "state": data.get("state", {}).get("name", ""),
            },
            annotations={
                "url": payload.get("url", ""),
                "description": title,
            },
            message_id=issue_id,
            trace_id="",  # Linear doesn't provide trace ID
        )

    @staticmethod
    def from_mesh_event(event: Dict[str, Any]) -> "AlertEnvelope":
        """
        Convert NATS Mesh event to AlertEnvelope.

        Mesh sends (from Library/contracts/events/event_envelope.schema.json):
        {
            "kind": "event",
            "topic": "mesh.capability.registered",
            "message_id": "uuid",
            "trace_id": "uuid",
            "emitted_utc": "2026-03-27T21:30:00Z",
            "version": "1",
            "payload": {...}
        }
        """
        topic = event.get("topic", "mesh.unknown")

        # Map mesh topics to alert severity
        severity_map = {
            "mesh.coordinator.down": AlertSeverity.CRITICAL,
            "mesh.provider.heartbeat_timeout": AlertSeverity.CRITICAL,
            "mesh.consensus.lag_high": AlertSeverity.WARNING,
            "mesh.capability.register_failed": AlertSeverity.WARNING,
            "mesh.capability.registered": AlertSeverity.INFO,
            "mesh.provider.recovered": AlertSeverity.INFO,
        }

        # Default to warning for unknown events
        severity = severity_map.get(topic, AlertSeverity.WARNING)

        payload = event.get("payload", {})
        message = f"Mesh Event: {topic}"

        return AlertEnvelope(
            kind=EventKind.ALERT,
            topic=topic,
            severity=severity,
            source=EventSource.MESH,
            message=message,
            labels={
                **payload,  # Include all payload fields as labels
                "topic": topic,
            },
            annotations={},
            message_id=event.get("message_id", ""),
            trace_id=event.get("trace_id", ""),
        )


class WebhookRouter:
    """
    Routes normalized webhooks to handlers based on rules.

    Routing rules can consider:
    - Severity level (critical → immediate, info → daily)
    - Topic (mesh topics → different handlers than linear)
    - Labels (custom filtering)
    - Time-based rules (quiet hours, weekends)
    """

    def __init__(self):
        """Initialize router with default rules"""
        self.rules = self._default_rules()

    def _default_rules(self) -> Dict[str, Dict[str, Any]]:
        """
        Default routing rules.

        Can be loaded from config/webhook_routes.yaml
        """
        return {
            "critical": {
                "handlers": ["slack", "email", "alertmanager"],
                "repeat_interval": 300,  # 5 minutes
                "description": "Critical alerts go everywhere immediately",
            },
            "warning": {
                "handlers": ["slack", "alertmanager"],
                "repeat_interval": 3600,  # 1 hour
                "description": "Warnings go to Slack and AlertManager",
            },
            "info": {
                "handlers": ["log"],
                "repeat_interval": 86400,  # 1 day
                "description": "Info level alerts just logged",
            },
            "debug": {
                "handlers": ["log"],
                "repeat_interval": None,  # No repeat
                "description": "Debug alerts logged once only",
            },
        }

    def get_handlers_for(self, envelope: AlertEnvelope) -> List[str]:
        """
        Determine which handlers should process this envelope.

        Returns list of handler names to invoke.
        """
        # Start with severity-based routing
        handlers = self.rules.get(envelope.severity.value, {}).get("handlers", [])

        # Topic-based overrides
        if envelope.topic.startswith("linear"):
            # Linear events route differently - maybe to a webhook
            handlers = list(set(handlers + ["webhook"]))

        if envelope.topic.startswith("mesh"):
            # Mesh events to AlertManager for cross-hive coordination
            if "alertmanager" not in handlers:
                handlers.append("alertmanager")

        return handlers

    async def route(self, envelope: AlertEnvelope) -> Dict[str, Any]:
        """
        Route the envelope to appropriate handlers.

        Returns routing result with details on where it was sent.
        """
        handlers = self.get_handlers_for(envelope)
        results = {
            "envelope": envelope.to_dict(),
            "handlers": handlers,
            "sent_to": {},
        }

        for handler_name in handlers:
            try:
                # In real implementation, invoke handler
                # await self._invoke_handler(handler_name, envelope)
                results["sent_to"][handler_name] = "queued"
            except Exception as e:
                logger.error(f"Error routing to {handler_name}: {e}")
                results["sent_to"][handler_name] = f"error: {str(e)}"

        return results


def detect_and_convert(payload: Dict[str, Any]) -> AlertEnvelope:
    """
    Auto-detect webhook format and convert to AlertEnvelope.

    Returns: AlertEnvelope
    Raises: ValueError if format cannot be detected
    """
    # Detect based on payload structure
    if "alerts" in payload and "groupLabels" in payload:
        # AlertManager format
        return AlertEnvelope.from_alertmanager(payload)

    elif "action" in payload and "data" in payload and "url" in payload:
        # Linear format (has url)
        return AlertEnvelope.from_linear(payload)

    elif "kind" in payload and "topic" in payload and "emitted_utc" in payload:
        # Mesh event format (from event_envelope.schema.json)
        return AlertEnvelope.from_mesh_event(payload)

    else:
        raise ValueError(
            f"Could not detect webhook format. Payload keys: {list(payload.keys())}"
        )


# Example usage
if __name__ == "__main__":
    # Test AlertManager conversion
    alertmanager_alert = {
        "status": "firing",
        "alerts": [
            {
                "status": "firing",
                "labels": {
                    "alertname": "MeshCoordinatorDown",
                    "severity": "critical",
                },
                "annotations": {
                    "summary": "Mesh Coordinator is down",
                },
            }
        ],
        "groupLabels": {"alertname": "MeshCoordinatorDown"},
        "commonLabels": {"severity": "critical"},
        "commonAnnotations": {"summary": "Mesh Coordinator is down"},
        "externalURL": "http://alertmanager:9093",
        "version": "4",
        "groupKey": '{}:{alertname="MeshCoordinatorDown"}',
    }

    envelope = AlertEnvelope.from_alertmanager(alertmanager_alert)
    print(f"Converted: {envelope.message}")
    print(f"Severity: {envelope.severity.value}")
    print(f"Source: {envelope.source.value}")
