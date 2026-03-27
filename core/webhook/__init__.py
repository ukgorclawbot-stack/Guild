"""Webhook module for handling multiple webhook formats"""

from .unified_adapter import (
    AlertEnvelope,
    AlertSeverity,
    EventKind,
    EventSource,
    WebhookRouter,
    detect_and_convert,
)

__all__ = [
    "AlertEnvelope",
    "AlertSeverity",
    "EventKind",
    "EventSource",
    "WebhookRouter",
    "detect_and_convert",
]
