"""
Pattern Handler - Receives remediation patterns from synthesizer and routes to executors.

Implements the Merlin integration point for incident.pattern.extract.v1 events.
Handles:
- Pattern receipt and validation
- Action plan generation from patterns
- Execution strategy selection (automatic, manual, approval)
- Pattern lifecycle tracking (received, processed, resolved)
"""

import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Optional, List, Dict, Callable
from enum import Enum


class PatternStatus(Enum):
    """Status of remediation pattern processing."""

    RECEIVED = "received"
    VALIDATING = "validating"
    APPROVED = "approved"
    EXECUTING = "executing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ExecutionStrategy(Enum):
    """How to execute remediation actions."""

    AUTOMATIC = "automatic"  # Execute immediately
    MANUAL = "manual"  # Require human intervention
    APPROVAL = "approval"  # Require approval before execution


@dataclass
class RemediationAction:
    """Individual remediation action from pattern."""

    action_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    action_type: str = ""  # restart, scale, isolate, etc.
    target_service: str = ""
    target_region: str = ""
    parameters: Dict = field(default_factory=dict)
    severity: str = "warning"  # critical, warning, info
    priority: int = 5  # 1-10, higher = more urgent

    def to_dict(self) -> Dict:
        """Serialize action to dict."""
        return asdict(self)


@dataclass
class ActionPlan:
    """Complete plan derived from remediation pattern."""

    plan_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    pattern_id: str = ""
    root_cause: str = ""
    actions: List[RemediationAction] = field(default_factory=list)
    strategy: ExecutionStrategy = ExecutionStrategy.APPROVAL
    estimated_recovery_time_sec: int = 0
    rollback_plan: Optional[str] = None
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")

    def to_dict(self) -> Dict:
        """Serialize plan to dict."""
        d = asdict(self)
        d["strategy"] = self.strategy.value
        d["actions"] = [a.to_dict() for a in self.actions]
        return d

    @staticmethod
    def from_pattern(pattern_data: Dict) -> "ActionPlan":
        """Create action plan from remediation pattern."""
        plan = ActionPlan(
            pattern_id=pattern_data.get("pattern_id", ""),
            root_cause=pattern_data.get("root_cause", ""),
        )

        # Determine strategy based on severity
        severity = pattern_data.get("severity", "warning")
        if severity == "critical":
            plan.strategy = ExecutionStrategy.APPROVAL
        elif severity == "warning":
            plan.strategy = ExecutionStrategy.APPROVAL
        else:
            plan.strategy = ExecutionStrategy.MANUAL

        # Generate actions based on root cause
        root_cause_type = pattern_data.get("root_cause_type", "UNKNOWN")
        affected_components = pattern_data.get("affected_components", [])
        service = pattern_data.get("service", "unknown")
        region = pattern_data.get("region", "unknown")

        if root_cause_type == "RESOURCE_EXHAUSTION":
            plan.actions.append(
                RemediationAction(
                    action_type="scale",
                    target_service=service,
                    target_region=region,
                    parameters={"scale_factor": 1.5, "components": affected_components},
                    severity=severity,
                    priority=9 if severity == "critical" else 7,
                )
            )
            plan.estimated_recovery_time_sec = 120

        elif root_cause_type == "CASCADING_FAILURE":
            cascade_path = pattern_data.get("cascade_path", [])
            # Isolate the primary service to prevent cascading
            if cascade_path:
                primary = cascade_path[0]
                plan.actions.append(
                    RemediationAction(
                        action_type="isolate",
                        target_service=primary,
                        target_region=region,
                        parameters={
                            "isolation_mode": "circuit_break",
                            "duration_sec": 300,
                        },
                        severity=severity,
                        priority=10 if severity == "critical" else 8,
                    )
                )
                plan.estimated_recovery_time_sec = 300

        elif root_cause_type == "LATENCY_DEGRADATION":
            plan.actions.append(
                RemediationAction(
                    action_type="cache_flush",
                    target_service=service,
                    target_region=region,
                    parameters={"cache_type": "all"},
                    severity=severity,
                    priority=6 if severity == "warning" else 5,
                )
            )
            plan.estimated_recovery_time_sec = 30

        else:
            # Unknown cause - suggest manual investigation
            plan.strategy = ExecutionStrategy.MANUAL
            plan.actions.append(
                RemediationAction(
                    action_type="investigate",
                    target_service=service,
                    target_region=region,
                    parameters={"incident_ids": pattern_data.get("incident_ids", [])},
                    severity=severity,
                    priority=5,
                )
            )
            plan.estimated_recovery_time_sec = 600

        return plan


@dataclass
class PatternHandlerEvent:
    """Event representing pattern handler state change."""

    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    pattern_id: str = ""
    status: PatternStatus = PatternStatus.RECEIVED
    action_plan: Optional[ActionPlan] = None
    error_message: Optional[str] = None
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")

    def to_dict(self) -> Dict:
        """Serialize event to dict."""
        d = asdict(self)
        d["status"] = self.status.value
        if self.action_plan:
            d["action_plan"] = self.action_plan.to_dict()
        return d


class PatternHandler:
    """
    Processes remediation patterns and generates action plans.

    Receives incident.pattern.extract.v1 events from Merlin and:
    1. Validates pattern structure and completeness
    2. Generates remediation action plan
    3. Routes to executor based on execution strategy
    4. Tracks pattern lifecycle
    """

    def __init__(self):
        self._patterns: Dict[str, Dict] = {}
        self._action_plans: Dict[str, ActionPlan] = {}
        self._events: List[PatternHandlerEvent] = []
        self._handlers: Dict[PatternStatus, List[Callable]] = {
            status: [] for status in PatternStatus
        }

    def receive_pattern(self, pattern_data: Dict) -> ActionPlan:
        """
        Receive and process a remediation pattern.

        Args:
            pattern_data: Pattern dict from incident.pattern.extract.v1

        Returns:
            Generated ActionPlan

        Raises:
            ValueError: If pattern is invalid
        """
        pattern_id = pattern_data.get("pattern_id")
        if not pattern_id:
            raise ValueError("Pattern missing required field: pattern_id")

        # Record received status
        self._emit_event(
            PatternHandlerEvent(pattern_id=pattern_id, status=PatternStatus.RECEIVED)
        )

        # Validate pattern
        self._validate_pattern(pattern_data)

        # Store pattern
        self._patterns[pattern_id] = pattern_data

        # Generate action plan
        action_plan = ActionPlan.from_pattern(pattern_data)
        self._action_plans[pattern_id] = action_plan

        # Record plan generation
        self._emit_event(
            PatternHandlerEvent(
                pattern_id=pattern_id,
                status=PatternStatus.APPROVED,
                action_plan=action_plan,
            )
        )

        return action_plan

    def _validate_pattern(self, pattern_data: Dict) -> None:
        """
        Validate pattern structure.

        Args:
            pattern_data: Pattern to validate

        Raises:
            ValueError: If validation fails
        """
        required_fields = [
            "pattern_id",
            "incident_ids",
            "service",
            "region",
            "root_cause",
            "affected_components",
            "cascade_path",
            "severity",
            "timestamp",
        ]

        for field_name in required_fields:
            if field_name not in pattern_data:
                raise ValueError(f"Pattern missing required field: {field_name}")

        # Validate severity
        valid_severities = ["critical", "warning", "info"]
        if pattern_data["severity"] not in valid_severities:
            raise ValueError(f"Invalid severity: {pattern_data['severity']}")

        # Validate incident_ids is non-empty list
        if not isinstance(pattern_data["incident_ids"], list):
            raise ValueError("incident_ids must be a list")
        if len(pattern_data["incident_ids"]) == 0:
            raise ValueError("incident_ids must not be empty")

    def get_action_plan(self, pattern_id: str) -> Optional[ActionPlan]:
        """Get action plan for pattern."""
        return self._action_plans.get(pattern_id)

    def get_pattern(self, pattern_id: str) -> Optional[Dict]:
        """Get stored pattern by ID."""
        return self._patterns.get(pattern_id)

    def mark_executing(self, pattern_id: str) -> None:
        """Mark pattern as executing."""
        if pattern_id in self._action_plans:
            self._emit_event(
                PatternHandlerEvent(
                    pattern_id=pattern_id, status=PatternStatus.EXECUTING
                )
            )

    def mark_completed(self, pattern_id: str) -> None:
        """Mark pattern as completed."""
        if pattern_id in self._action_plans:
            self._emit_event(
                PatternHandlerEvent(
                    pattern_id=pattern_id, status=PatternStatus.COMPLETED
                )
            )

    def mark_failed(self, pattern_id: str, error_message: str) -> None:
        """Mark pattern as failed."""
        self._emit_event(
            PatternHandlerEvent(
                pattern_id=pattern_id,
                status=PatternStatus.FAILED,
                error_message=error_message,
            )
        )

    def _emit_event(self, event: PatternHandlerEvent) -> None:
        """Emit and store event."""
        self._events.append(event)

        # Call registered handlers for this status
        if event.status in self._handlers:
            for handler in self._handlers[event.status]:
                handler(event)

    def register_status_handler(self, status: PatternStatus, handler: Callable) -> None:
        """Register handler for status change."""
        if status in self._handlers:
            self._handlers[status].append(handler)

    def get_events(self, pattern_id: Optional[str] = None) -> List[PatternHandlerEvent]:
        """Get events, optionally filtered by pattern_id."""
        if pattern_id:
            return [e for e in self._events if e.pattern_id == pattern_id]
        return self._events

    def get_stats(self) -> Dict:
        """Get handler statistics."""
        return {
            "total_patterns": len(self._patterns),
            "total_action_plans": len(self._action_plans),
            "total_events": len(self._events),
            "events_by_status": {
                status.value: len([e for e in self._events if e.status == status])
                for status in PatternStatus
            },
        }


# Global singleton
_handler_instance: Optional[PatternHandler] = None


def get_handler() -> PatternHandler:
    """Get or create global PatternHandler instance."""
    global _handler_instance
    if _handler_instance is None:
        _handler_instance = PatternHandler()
    return _handler_instance
