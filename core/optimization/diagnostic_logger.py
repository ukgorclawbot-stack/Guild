"""
Diagnostic logging infrastructure for AAS optimization.

This module provides structured logging capabilities for optimization operations,
performance tracking, and troubleshooting as required by Requirements 5.5.
"""

import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, asdict
import traceback
import threading
from collections import deque


@dataclass
class DiagnosticEvent:
    """Structured diagnostic event."""

    timestamp: datetime
    level: str
    component: str
    operation: str
    message: str
    context: Dict[str, Any]
    duration_ms: Optional[float] = None
    error: Optional[str] = None
    stack_trace: Optional[str] = None


class OptimizationDiagnosticLogger:
    """
    Diagnostic logging system for optimization operations.

    Provides detailed diagnostic information for troubleshooting
    as required by Requirements 5.5.
    """

    def __init__(self, log_dir: str = "artifacts/optimization/logs"):
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)

        # Event storage
        self.events: deque = deque(maxlen=10000)
        self.events_lock = threading.Lock()

        # Setup structured logging
        self._setup_logging()

        # Performance tracking
        self.operation_timers: Dict[str, float] = {}
        self.operation_counts: Dict[str, int] = {}

    def _setup_logging(self):
        """Setup structured logging configuration."""
        # Create formatters
        json_formatter = logging.Formatter(
            '{"timestamp": "%(asctime)s", "level": "%(levelname)s", "component": "optimization", "message": "%(message)s"}'
        )

        console_formatter = logging.Formatter(
            "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
        )

        # Setup file handler for JSON logs
        json_handler = logging.FileHandler(self.log_dir / "optimization.jsonl")
        json_handler.setFormatter(json_formatter)
        json_handler.setLevel(logging.DEBUG)

        # Setup console handler
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(console_formatter)
        console_handler.setLevel(logging.INFO)

        # Setup logger
        self.logger = logging.getLogger("optimization")
        self.logger.setLevel(logging.DEBUG)
        self.logger.addHandler(json_handler)
        self.logger.addHandler(console_handler)

        # Prevent duplicate logs
        self.logger.propagate = False

    def log_operation_start(
        self, component: str, operation: str, context: Dict[str, Any] = None
    ) -> str:
        """Log the start of an optimization operation."""
        operation_id = f"{component}_{operation}_{datetime.now().timestamp()}"

        event = DiagnosticEvent(
            timestamp=datetime.now(timezone.utc),
            level="INFO",
            component=component,
            operation=operation,
            message=f"Starting operation: {operation}",
            context=context or {},
        )

        self._store_event(event)
        self.operation_timers[operation_id] = datetime.now().timestamp()

        self.logger.info(
            f"[{component}] Starting {operation}",
            extra={"operation_id": operation_id, "context": context},
        )

        return operation_id

    def log_operation_end(
        self, operation_id: str, success: bool = True, result: Dict[str, Any] = None
    ):
        """Log the end of an optimization operation."""
        end_time = datetime.now().timestamp()
        start_time = self.operation_timers.pop(operation_id, end_time)
        duration_ms = (end_time - start_time) * 1000

        # Parse operation info from ID
        parts = operation_id.split("_")
        component = parts[0] if len(parts) > 0 else "unknown"
        operation = parts[1] if len(parts) > 1 else "unknown"

        level = "INFO" if success else "ERROR"
        message = (
            f"Completed operation: {operation}"
            if success
            else f"Failed operation: {operation}"
        )

        event = DiagnosticEvent(
            timestamp=datetime.now(timezone.utc),
            level=level,
            component=component,
            operation=operation,
            message=message,
            context=result or {},
            duration_ms=duration_ms,
        )

        self._store_event(event)

        # Update operation counts
        count_key = f"{component}_{operation}"
        self.operation_counts[count_key] = self.operation_counts.get(count_key, 0) + 1

        log_method = self.logger.info if success else self.logger.error
        log_method(
            f"[{component}] {message} (duration: {duration_ms:.2f}ms)",
            extra={
                "operation_id": operation_id,
                "duration_ms": duration_ms,
                "success": success,
                "result": result,
            },
        )

    def log_performance_issue(
        self, component: str, issue_type: str, details: Dict[str, Any]
    ):
        """Log a performance issue with diagnostic details."""
        event = DiagnosticEvent(
            timestamp=datetime.now(timezone.utc),
            level="WARNING",
            component=component,
            operation="performance_issue",
            message=f"Performance issue detected: {issue_type}",
            context={"issue_type": issue_type, "details": details},
        )

        self._store_event(event)

        self.logger.warning(
            f"[{component}] Performance issue: {issue_type}",
            extra={"issue_type": issue_type, "details": details},
        )

    def log_optimization_result(
        self,
        component: str,
        optimization_type: str,
        before: Dict[str, Any],
        after: Dict[str, Any],
    ):
        """Log optimization results with before/after comparison."""
        # Calculate improvements
        improvements = {}
        for key in before.keys():
            if (
                key in after
                and isinstance(before[key], (int, float))
                and isinstance(after[key], (int, float))
            ):
                if before[key] != 0:
                    improvement_pct = ((before[key] - after[key]) / before[key]) * 100
                    improvements[f"{key}_improvement_pct"] = improvement_pct

        event = DiagnosticEvent(
            timestamp=datetime.now(timezone.utc),
            level="INFO",
            component=component,
            operation="optimization_result",
            message=f"Optimization completed: {optimization_type}",
            context={
                "optimization_type": optimization_type,
                "before": before,
                "after": after,
                "improvements": improvements,
            },
        )

        self._store_event(event)

        self.logger.info(
            f"[{component}] Optimization result: {optimization_type}",
            extra={
                "optimization_type": optimization_type,
                "before": before,
                "after": after,
                "improvements": improvements,
            },
        )

    def log_error(
        self,
        component: str,
        operation: str,
        error: Exception,
        context: Dict[str, Any] = None,
    ):
        """Log an error with full diagnostic information."""
        error_details = {
            "error_type": type(error).__name__,
            "error_message": str(error),
            "stack_trace": traceback.format_exc(),
        }

        event = DiagnosticEvent(
            timestamp=datetime.now(timezone.utc),
            level="ERROR",
            component=component,
            operation=operation,
            message=f"Error in {operation}: {str(error)}",
            context=context or {},
            error=str(error),
            stack_trace=traceback.format_exc(),
        )

        self._store_event(event)

        self.logger.error(
            f"[{component}] Error in {operation}: {str(error)}",
            extra={"error_details": error_details, "context": context},
        )

    def log_configuration_change(
        self, component: str, change_type: str, old_value: Any, new_value: Any
    ):
        """Log configuration changes for audit purposes."""
        event = DiagnosticEvent(
            timestamp=datetime.now(timezone.utc),
            level="INFO",
            component=component,
            operation="configuration_change",
            message=f"Configuration changed: {change_type}",
            context={
                "change_type": change_type,
                "old_value": old_value,
                "new_value": new_value,
            },
        )

        self._store_event(event)

        self.logger.info(
            f"[{component}] Configuration changed: {change_type}",
            extra={
                "change_type": change_type,
                "old_value": old_value,
                "new_value": new_value,
            },
        )

    def get_diagnostic_summary(
        self, component: str = None, hours: int = 24
    ) -> Dict[str, Any]:
        """Get diagnostic summary for troubleshooting."""
        cutoff_time = datetime.now(timezone.utc).timestamp() - (hours * 3600)

        with self.events_lock:
            recent_events = [
                event
                for event in self.events
                if event.timestamp.timestamp() > cutoff_time
                and (component is None or event.component == component)
            ]

        if not recent_events:
            return {"message": "No recent diagnostic events"}

        # Analyze events
        error_events = [e for e in recent_events if e.level == "ERROR"]
        warning_events = [e for e in recent_events if e.level == "WARNING"]
        performance_issues = [
            e for e in recent_events if e.operation == "performance_issue"
        ]

        # Calculate operation statistics
        operation_stats = {}
        for event in recent_events:
            if event.duration_ms is not None:
                key = f"{event.component}_{event.operation}"
                if key not in operation_stats:
                    operation_stats[key] = {
                        "count": 0,
                        "total_duration": 0,
                        "avg_duration": 0,
                    }

                operation_stats[key]["count"] += 1
                operation_stats[key]["total_duration"] += event.duration_ms
                operation_stats[key]["avg_duration"] = (
                    operation_stats[key]["total_duration"]
                    / operation_stats[key]["count"]
                )

        summary = {
            "period_hours": hours,
            "total_events": len(recent_events),
            "error_count": len(error_events),
            "warning_count": len(warning_events),
            "performance_issue_count": len(performance_issues),
            "operation_statistics": operation_stats,
            "recent_errors": [
                {
                    "timestamp": e.timestamp.isoformat(),
                    "component": e.component,
                    "operation": e.operation,
                    "error": e.error,
                    "message": e.message,
                }
                for e in error_events[-5:]  # Last 5 errors
            ],
            "performance_issues": [
                {
                    "timestamp": e.timestamp.isoformat(),
                    "component": e.component,
                    "message": e.message,
                    "context": e.context,
                }
                for e in performance_issues[-5:]  # Last 5 performance issues
            ],
        }

        return summary

    def export_diagnostic_data(self, component: str = None, hours: int = 24) -> str:
        """Export diagnostic data for external analysis."""
        cutoff_time = datetime.now(timezone.utc).timestamp() - (hours * 3600)

        with self.events_lock:
            events_to_export = [
                asdict(event)
                for event in self.events
                if event.timestamp.timestamp() > cutoff_time
                and (component is None or event.component == component)
            ]

        export_data = {
            "export_timestamp": datetime.now(timezone.utc).isoformat(),
            "period_hours": hours,
            "component_filter": component,
            "event_count": len(events_to_export),
            "events": events_to_export,
            "operation_counts": dict(self.operation_counts),
        }

        return json.dumps(export_data, indent=2, default=str)

    def _store_event(self, event: DiagnosticEvent):
        """Store diagnostic event in memory."""
        with self.events_lock:
            self.events.append(event)

    def get_recent_events(self, limit: int = 50) -> List[DiagnosticEvent]:
        """Get recent diagnostic events."""
        with self.events_lock:
            return list(self.events)[-limit:]

    def log_event(
        self, level: str, component: str, message: str, metadata: Dict[str, Any] = None
    ):
        """Log a diagnostic event."""
        event = DiagnosticEvent(
            timestamp=datetime.now(timezone.utc),
            level=level.upper(),
            component=component,
            operation="manual_log",
            message=message,
            context=metadata or {},
        )

        self._store_event(event)

        # Also log to standard logger
        log_method = getattr(self.logger, level.lower(), self.logger.info)
        log_method(f"[{component}] {message}", extra={"metadata": metadata})

    @property
    def log_level(self):
        """Get current log level."""
        return logging.getLevelName(self.logger.level)


# Global diagnostic logger instance
diagnostic_logger = OptimizationDiagnosticLogger()
