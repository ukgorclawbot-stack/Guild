#!/usr/bin/env python3
"""
Event processing module for mesh alerting and correlation.

Exports:
- EventAlertGenerator: Converts metrics to alerts based on configurable rules
- AlertRule: Configuration for alert generation
- EventCorrelator: Detects cascading failure patterns
- CorrelationPattern: Represents detected alert correlations
- MeshEventSubscriber: Listens to NATS mesh events and updates topology
"""

from core.events.alert_generator import (
    EventAlertGenerator,
    AlertRule,
    get_alert_generator,
    reset_alert_generator,
)
from core.events.event_correlator import (
    EventCorrelator,
    CorrelationPattern,
    get_event_correlator,
    reset_event_correlator,
)
from core.events.mesh_event_subscriber import (
    MeshEventSubscriber,
    MeshEventIntegration,
    get_mesh_event_subscriber,
    reset_mesh_event_subscriber,
)

__all__ = [
    "EventAlertGenerator",
    "AlertRule",
    "get_alert_generator",
    "reset_alert_generator",
    "EventCorrelator",
    "CorrelationPattern",
    "get_event_correlator",
    "reset_event_correlator",
    "MeshEventSubscriber",
    "MeshEventIntegration",
    "get_mesh_event_subscriber",
    "reset_mesh_event_subscriber",
]
