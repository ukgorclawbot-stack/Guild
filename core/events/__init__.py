#!/usr/bin/env python3
"""
Event processing module for mesh alerting and correlation.

Exports:
- EventAlertGenerator: Converts metrics to alerts based on configurable rules
- AlertRule: Configuration for alert generation
- EventCorrelator: Detects cascading failure patterns
- IncidentGroup: Represents grouped incidents
- PatternSynthesizer: Extracts remediation patterns
- RemediationPattern: Extracted remediation patterns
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
    IncidentGroup,
    IncidentReference,
    CorrelationLink,
    CorrelationType,
    get_event_correlator,
)
from core.events.pattern_synthesizer import (
    PatternSynthesizer,
    RemediationPattern,
    RootCauseAnalysis,
    PatternType,
    get_pattern_synthesizer,
)
from core.events.mesh_event_subscriber import (
    MeshEventSubscriber,
    MeshEventIntegration,
    get_mesh_event_subscriber,
    reset_mesh_event_subscriber,
)
from core.events.pattern_handler import (
    PatternHandler,
    RemediationAction,
    ActionPlan,
    PatternHandlerEvent,
    PatternStatus,
    ExecutionStrategy,
    get_handler,
)
from core.events.action_executor import (
    ActionExecutor,
    ActionExecution,
    ExecutionResult,
    ExecutionMetrics,
    get_executor,
)
from core.events.approval_manager import (
    ApprovalManager,
    ApprovalRequest,
    ApprovalPolicy,
    ApprovalStatus,
    get_approval_manager,
)

__all__ = [
    "EventAlertGenerator",
    "AlertRule",
    "get_alert_generator",
    "reset_alert_generator",
    "EventCorrelator",
    "IncidentGroup",
    "IncidentReference",
    "CorrelationLink",
    "CorrelationType",
    "get_event_correlator",
    "PatternSynthesizer",
    "RemediationPattern",
    "RootCauseAnalysis",
    "PatternType",
    "get_pattern_synthesizer",
    "MeshEventSubscriber",
    "MeshEventIntegration",
    "get_mesh_event_subscriber",
    "reset_mesh_event_subscriber",
    "PatternHandler",
    "RemediationAction",
    "ActionPlan",
    "PatternHandlerEvent",
    "PatternStatus",
    "ExecutionStrategy",
    "get_handler",
    "ActionExecutor",
    "ActionExecution",
    "ExecutionResult",
    "ExecutionMetrics",
    "get_executor",
    "ApprovalManager",
    "ApprovalRequest",
    "ApprovalPolicy",
    "ApprovalStatus",
    "get_approval_manager",
]
