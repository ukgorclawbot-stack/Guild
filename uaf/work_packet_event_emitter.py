"""
Work Packet Event Emitter: Dual-write event tracking for runtime convergence

This module provides event emission and dual-write capability to track work packets
through the execution lifecycle, enabling runtime convergence and observability.

Author: GitHub Copilot
Date: 2026-03-07
Version: 1.0.0 (Lane C: Runtime Convergence)
"""

from __future__ import annotations

import hashlib
import json
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

try:
    from kernel.reliability.metrics import get_collector as _get_metrics_collector
except Exception:
    _get_metrics_collector = None


class EventType(str, Enum):
    """Work packet event types."""

    WORK_PACKET_CREATED = "work_packet_created"
    WORK_PACKET_ASSIGNED = "work_packet_assigned"
    WORK_PACKET_STARTED = "work_packet_started"
    WORK_PACKET_EXECUTING = "work_packet_executing"
    WORK_PACKET_COMPLETED = "work_packet_completed"
    WORK_PACKET_FAILED = "work_packet_failed"
    WORK_PACKET_ESCALATED = "work_packet_escalated"
    DECISION_MADE = "decision_made"
    GATE_PASSED = "gate_passed"
    GATE_FAILED = "gate_failed"


class SourceSystem(str, Enum):
    """Source system for event emission."""

    POLICY_ORCHESTRATOR = "policy_orchestrator"
    QUALITY_GATE_ENGINE = "quality_gate_engine"
    ROUTING_ENGINE = "routing_engine"
    EXECUTION_ENGINE = "execution_engine"
    TELEMETRY_COLLECTOR = "telemetry_collector"


@dataclass
class WorkPacketEvent:
    """Single work packet event for runtime convergence."""

    schema_version: int = 2
    event_id: str = ""
    work_packet_id: str = ""
    event_type: EventType = EventType.WORK_PACKET_CREATED
    timestamp_utc: str = ""
    source_system: SourceSystem = SourceSystem.POLICY_ORCHESTRATOR
    task_id: str = ""
    complexity: str = ""
    routing_profile: str = ""
    selected_model: Optional[str] = None
    policy_decision_id: Optional[str] = None
    gate_name: Optional[str] = None
    gate_result: Optional[str] = None
    execution_time_ms: Optional[float] = None
    error_message: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    tenant_id: str = "default"
    correlation_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert event to dictionary, excluding None values."""
        result = {
            "schema_version": self.schema_version,
            "event_id": self.event_id,
            "work_packet_id": self.work_packet_id,
            "event_type": self.event_type.value,
            "timestamp_utc": self.timestamp_utc,
            "source_system": self.source_system.value,
            "task_id": self.task_id,
            "complexity": self.complexity,
            "routing_profile": self.routing_profile,
            "tenant_id": self.tenant_id,
        }
        if self.selected_model:
            result["selected_model"] = self.selected_model
        if self.policy_decision_id:
            result["policy_decision_id"] = self.policy_decision_id
        if self.gate_name:
            result["gate_name"] = self.gate_name
        if self.gate_result:
            result["gate_result"] = self.gate_result
        if self.execution_time_ms is not None:
            result["execution_time_ms"] = self.execution_time_ms
        if self.error_message:
            result["error_message"] = self.error_message
        if self.metadata:
            result["metadata"] = self.metadata
        if self.correlation_id:
            result["correlation_id"] = self.correlation_id
        return result


class WorkPacketEventEmitter:
    """Emits and records work packet events for dual-write convergence."""

    _instance = None
    _lock = threading.Lock()

    def __init__(self):
        """Initialize emitter with in-memory event store."""
        self.events: List[WorkPacketEvent] = []
        self.event_callbacks: List[callable] = []
        self._metrics_collector = (
            _get_metrics_collector() if _get_metrics_collector else None
        )

    @classmethod
    def get_instance(cls) -> "WorkPacketEventEmitter":
        """Get singleton instance of event emitter."""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    def register_callback(self, callback: callable) -> None:
        """Register a callback to be called on every event emission."""
        self.event_callbacks.append(callback)

    def emit(
        self,
        *,
        event_type: str,
        work_packet_id: str,
        source: str,
        metadata: Optional[Dict[str, Any]] = None,
        task_id: str = "",
        complexity: str = "",
        routing_profile: str = "",
        tenant_id: str = "default",
        correlation_id: Optional[str] = None,
    ) -> WorkPacketEvent:
        """
        Generic event emission method for simple event creation.
        
        Args:
            event_type: Event type (string or EventType enum member name)
            work_packet_id: Work packet identifier
            source: Source system name
            metadata: Optional metadata dictionary
            task_id: Optional task identifier
            complexity: Optional complexity indicator
            routing_profile: Optional routing profile
            tenant_id: Tenant identifier (default: "default")
            correlation_id: Optional correlation identifier
            
        Returns:
            Emitted WorkPacketEvent
        """
        timestamp = datetime.now(timezone.utc).isoformat()
        event_key = f"{work_packet_id}:{event_type}:{timestamp}"
        event_hash = hashlib.sha256(event_key.encode("utf-8")).hexdigest()[:16]
        
        # Convert string event_type to EventType enum
        if isinstance(event_type, str):
            try:
                event_type_enum = EventType[event_type]
            except KeyError:
                # Default to WORK_PACKET_EXECUTING if not found
                event_type_enum = EventType.WORK_PACKET_EXECUTING
        else:
            event_type_enum = event_type
        
        # Convert source string to SourceSystem enum
        source_map = {
            "local_agent_host": SourceSystem.EXECUTION_ENGINE,
            "policy_orchestrator": SourceSystem.POLICY_ORCHESTRATOR,
            "quality_gate_engine": SourceSystem.QUALITY_GATE_ENGINE,
            "routing_engine": SourceSystem.ROUTING_ENGINE,
            "telemetry_collector": SourceSystem.TELEMETRY_COLLECTOR,
        }
        source_system = source_map.get(source, SourceSystem.EXECUTION_ENGINE)
        
        event = WorkPacketEvent(
            schema_version=2,
            event_id=f"evt-{event_hash}",
            work_packet_id=work_packet_id,
            event_type=event_type_enum,
            timestamp_utc=timestamp,
            source_system=source_system,
            task_id=task_id,
            complexity=complexity,
            routing_profile=routing_profile,
            metadata=metadata,
            tenant_id=tenant_id,
            correlation_id=correlation_id,
        )
        
        self._record_event(event)
        return event

    def emit_decision_made_event(
        self,
        *,
        task_id: str,
        work_packet_id: str,
        complexity: str,
        routing_profile: str,
        selected_model: str,
        policy_decision_id: str,
        metadata: Optional[Dict[str, Any]] = None,
        execution_time_ms: Optional[float] = None,
        tenant_id: str = "default",
        correlation_id: Optional[str] = None,
    ) -> WorkPacketEvent:
        """
        Emit a decision_made event.

        Args:
            task_id: Task identifier
            work_packet_id: Work packet identifier
            complexity: Task complexity level
            routing_profile: Routing profile used
            selected_model: Model selected by routing decision
            policy_decision_id: Reference to PolicyDecision envelope
            metadata: Additional context
            execution_time_ms: Time spent in decision phase
            tenant_id: Tenant identifier
            correlation_id: Trace correlation ID

        Returns:
            WorkPacketEvent that was emitted
        """
        timestamp = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        event_key = f"{task_id}:{work_packet_id}:decision:{timestamp}"
        event_hash = hashlib.sha256(event_key.encode("utf-8")).hexdigest()[:16]

        event = WorkPacketEvent(
            schema_version=2,
            event_id=f"evt-{event_hash}",
            work_packet_id=work_packet_id,
            event_type=EventType.DECISION_MADE,
            timestamp_utc=timestamp,
            source_system=SourceSystem.POLICY_ORCHESTRATOR,
            task_id=task_id,
            complexity=complexity,
            routing_profile=routing_profile,
            selected_model=selected_model,
            policy_decision_id=policy_decision_id,
            execution_time_ms=execution_time_ms,
            metadata=metadata,
            tenant_id=tenant_id,
            correlation_id=correlation_id,
        )

        self._record_event(event)
        return event

    def emit_gate_event(
        self,
        *,
        task_id: str,
        work_packet_id: str,
        complexity: str,
        routing_profile: str,
        gate_name: str,
        gate_result: str,
        metadata: Optional[Dict[str, Any]] = None,
        execution_time_ms: Optional[float] = None,
        error_message: Optional[str] = None,
        tenant_id: str = "default",
        correlation_id: Optional[str] = None,
    ) -> WorkPacketEvent:
        """
        Emit a gate_passed or gate_failed event.

        Args:
            task_id: Task identifier
            work_packet_id: Work packet identifier
            complexity: Task complexity level
            routing_profile: Routing profile used
            gate_name: Quality gate name
            gate_result: Result: passed, failed, or skipped
            metadata: Additional context
            execution_time_ms: Time spent in gate
            error_message: Error details if gate failed
            tenant_id: Tenant identifier
            correlation_id: Trace correlation ID

        Returns:
            WorkPacketEvent that was emitted
        """
        timestamp = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        event_key = f"{task_id}:{work_packet_id}:{gate_name}:{timestamp}"
        event_hash = hashlib.sha256(event_key.encode("utf-8")).hexdigest()[:16]

        event_type = EventType.GATE_PASSED if gate_result == "passed" else EventType.GATE_FAILED

        event = WorkPacketEvent(
            schema_version=2,
            event_id=f"evt-{event_hash}",
            work_packet_id=work_packet_id,
            event_type=event_type,
            timestamp_utc=timestamp,
            source_system=SourceSystem.QUALITY_GATE_ENGINE,
            task_id=task_id,
            complexity=complexity,
            routing_profile=routing_profile,
            gate_name=gate_name,
            gate_result=gate_result,
            execution_time_ms=execution_time_ms,
            error_message=error_message,
            metadata=metadata,
            tenant_id=tenant_id,
            correlation_id=correlation_id,
        )

        self._record_event(event)
        return event

    def get_events(self, work_packet_id: Optional[str] = None) -> List[WorkPacketEvent]:
        """
        Get recorded events, optionally filtered by work packet ID.

        Args:
            work_packet_id: Optional filter by work packet ID

        Returns:
            List of WorkPacketEvent objects
        """
        if work_packet_id:
            return [e for e in self.events if e.work_packet_id == work_packet_id]
        return self.events

    def _record_event(self, event: WorkPacketEvent) -> None:
        """
        Record event and invoke callbacks.

        This is the dual-write point: event is recorded in memory and also
        published to registered callbacks (which may write to external systems).
        """
        self.events.append(event)
        if self._metrics_collector is not None:
            try:
                self._metrics_collector.record_work_packet_event(
                    event_type=event.event_type.value,
                    source_system=event.source_system.value,
                )
            except Exception:
                pass
        for callback in self.event_callbacks:
            try:
                callback(event)
            except Exception:
                pass  # Suppress callback errors to not disrupt event processing


# Global emitter instance
_global_emitter: Optional[WorkPacketEventEmitter] = None


def get_work_packet_event_emitter() -> WorkPacketEventEmitter:
    """Get or create global work packet event emitter."""
    global _global_emitter
    if _global_emitter is None:
        _global_emitter = WorkPacketEventEmitter()
    return _global_emitter
