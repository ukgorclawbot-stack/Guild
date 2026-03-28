"""Webhook module for handling multiple webhook formats"""

from .unified_adapter import (
    AlertEnvelope,
    AlertSeverity,
    EventKind,
    EventSource,
    WebhookRouter,
    detect_and_convert,
)

from .handlers import (
    WebhookHandler,
    HandlerResult,
    SlackHandler,
    MetricsHandler,
    EventBusHandler,
    LinearForwarder,
    WebhookHandlerRouter,
)

__all__ = [
    "AlertEnvelope",
    "AlertSeverity",
    "EventKind",
    "EventSource",
    "WebhookRouter",
    "detect_and_convert",
    "WebhookHandler",
    "HandlerResult",
    "SlackHandler",
    "MetricsHandler",
    "EventBusHandler",
    "LinearForwarder",
    "WebhookHandlerRouter",
]
