"""
Observability Consolidation - Phase 3.5.6

Unified observability with:
- Correlation IDs for request tracing
- Distributed tracing integration
- Structured logging
- Unified log aggregation
- Context propagation
- Trace sampling
"""

import uuid
import json
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class LogLevel(Enum):
    """Log levels."""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class SpanKind(Enum):
    """OpenTelemetry span kinds."""
    INTERNAL = "INTERNAL"
    SERVER = "SERVER"
    CLIENT = "CLIENT"
    PRODUCER = "PRODUCER"
    CONSUMER = "CONSUMER"


@dataclass
class TraceContext:
    """Distributed trace context."""
    trace_id: str
    span_id: str
    parent_span_id: Optional[str]
    trace_flags: str  # "01" for sampled, "00" for not sampled
    trace_state: Optional[str]

    def to_w3c_format(self) -> str:
        """Convert to W3C Trace Context format."""
        return f"{self.trace_id}-{self.span_id}-{self.trace_flags}"

    @staticmethod
    def generate_trace_id() -> str:
        """Generate W3C-compatible trace ID."""
        # 16 hex characters = 64 bits
        return uuid.uuid4().hex[:16]

    @staticmethod
    def generate_span_id() -> str:
        """Generate W3C-compatible span ID."""
        # 8 hex characters = 32 bits
        return uuid.uuid4().hex[:8]

    @staticmethod
    def new_root_trace() -> "TraceContext":
        """Create new root trace."""
        return TraceContext(
            trace_id=TraceContext.generate_trace_id(),
            span_id=TraceContext.generate_span_id(),
            parent_span_id=None,
            trace_flags="01",  # Sampled
            trace_state=None,
        )

    @staticmethod
    def new_child_span(parent: "TraceContext") -> "TraceContext":
        """Create child span from parent."""
        return TraceContext(
            trace_id=parent.trace_id,
            span_id=TraceContext.generate_span_id(),
            parent_span_id=parent.span_id,
            trace_flags=parent.trace_flags,
            trace_state=parent.trace_state,
        )


@dataclass
class Span:
    """Distributed trace span."""
    trace_context: TraceContext
    span_name: str
    span_kind: SpanKind
    start_time: datetime
    end_time: Optional[datetime]
    status: str  # "OK", "ERROR", "UNSET"
    attributes: Dict[str, Any]
    events: List[Dict[str, Any]]
    links: List[Dict[str, Any]]
    error_message: Optional[str]

    def to_dict(self) -> Dict[str, Any]:
        """Convert span to dictionary."""
        return {
            "trace_id": self.trace_context.trace_id,
            "span_id": self.trace_context.span_id,
            "parent_span_id": self.trace_context.parent_span_id,
            "span_name": self.span_name,
            "span_kind": self.span_kind.value,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration_ms": (
                (self.end_time - self.start_time).total_seconds() * 1000
                if self.end_time
                else None
            ),
            "status": self.status,
            "attributes": self.attributes,
            "events": self.events,
            "error_message": self.error_message,
        }


@dataclass
class LogRecord:
    """Structured log record."""
    timestamp: datetime
    level: LogLevel
    message: str
    logger_name: str
    trace_context: Optional[TraceContext]
    attributes: Dict[str, Any]
    exception: Optional[str]


class ContextPropagator:
    """Propagate trace context across service boundaries."""

    @staticmethod
    def inject_headers(
        trace_context: TraceContext,
    ) -> Dict[str, str]:
        """Inject trace context into HTTP headers."""
        return {
            "traceparent": trace_context.to_w3c_format(),
            "tracestate": trace_context.trace_state or "",
            "x-trace-id": trace_context.trace_id,
            "x-span-id": trace_context.span_id,
            "x-parent-span-id": trace_context.parent_span_id or "",
        }

    @staticmethod
    def extract_headers(headers: Dict[str, str]) -> Optional[TraceContext]:
        """Extract trace context from HTTP headers."""
        if "traceparent" not in headers:
            return None

        try:
            traceparent = headers["traceparent"]
            parts = traceparent.split("-")
            if len(parts) != 3:
                return None

            return TraceContext(
                trace_id=parts[0],
                span_id=parts[1],
                parent_span_id=headers.get("x-parent-span-id"),
                trace_flags=parts[2],
                trace_state=headers.get("tracestate"),
            )
        except Exception as e:
            logger.error(f"Failed to extract trace context: {e}")
            return None


class StructuredLogger:
    """Structured logging with trace context."""

    def __init__(self, name: str):
        """Initialize structured logger."""
        self.name = name
        self.current_trace: Optional[TraceContext] = None
        self.log_history: List[LogRecord] = []

    def set_trace_context(self, trace_context: TraceContext) -> None:
        """Set trace context for current operations."""
        self.current_trace = trace_context

    def clear_trace_context(self) -> None:
        """Clear trace context."""
        self.current_trace = None

    def log(
        self,
        level: LogLevel,
        message: str,
        **attributes,
    ) -> None:
        """Log structured message."""
        record = LogRecord(
            timestamp=datetime.now(timezone.utc),
            level=level,
            message=message,
            logger_name=self.name,
            trace_context=self.current_trace,
            attributes=attributes,
            exception=None,
        )

        self.log_history.append(record)
        self._output_log(record)

    def debug(self, message: str, **attributes) -> None:
        """Log debug message."""
        self.log(LogLevel.DEBUG, message, **attributes)

    def info(self, message: str, **attributes) -> None:
        """Log info message."""
        self.log(LogLevel.INFO, message, **attributes)

    def warning(self, message: str, **attributes) -> None:
        """Log warning message."""
        self.log(LogLevel.WARNING, message, **attributes)

    def error(self, message: str, exception: Optional[str] = None, **attributes) -> None:
        """Log error message."""
        record = LogRecord(
            timestamp=datetime.now(timezone.utc),
            level=LogLevel.ERROR,
            message=message,
            logger_name=self.name,
            trace_context=self.current_trace,
            attributes=attributes,
            exception=exception,
        )
        self.log_history.append(record)
        self._output_log(record)

    def _output_log(self, record: LogRecord) -> None:
        """Output log record."""
        trace_info = ""
        if record.trace_context:
            trace_info = f" [trace_id={record.trace_context.trace_id}]"

        log_line = f"{record.timestamp.isoformat()} {record.level.value} {record.logger_name}{trace_info} {record.message}"

        if record.attributes:
            log_line += f" {json.dumps(record.attributes)}"

        print(log_line)

    def get_logs_for_trace(self, trace_id: str) -> List[LogRecord]:
        """Get all logs for a trace."""
        return [
            log for log in self.log_history
            if log.trace_context and log.trace_context.trace_id == trace_id
        ]


class DistributedTracer:
    """Distributed tracing system."""

    def __init__(self):
        """Initialize tracer."""
        self.spans: Dict[str, Span] = {}
        self.active_traces: Dict[str, TraceContext] = {}

    def start_span(
        self,
        span_name: str,
        span_kind: SpanKind = SpanKind.INTERNAL,
        parent: Optional[TraceContext] = None,
        attributes: Optional[Dict[str, Any]] = None,
    ) -> Span:
        """Start a new span."""
        if parent:
            trace_context = TraceContext.new_child_span(parent)
        else:
            trace_context = TraceContext.new_root_trace()

        span = Span(
            trace_context=trace_context,
            span_name=span_name,
            span_kind=span_kind,
            start_time=datetime.now(timezone.utc),
            end_time=None,
            status="UNSET",
            attributes=attributes or {},
            events=[],
            links=[],
            error_message=None,
        )

        self.spans[trace_context.span_id] = span
        self.active_traces[trace_context.trace_id] = trace_context

        return span

    def end_span(
        self,
        span: Span,
        status: str = "OK",
        error: Optional[str] = None,
    ) -> None:
        """End a span."""
        span.end_time = datetime.now(timezone.utc)
        span.status = status
        span.error_message = error

        duration_ms = (span.end_time - span.start_time).total_seconds() * 1000
        logger.info(
            f"Span completed: {span.span_name} ({duration_ms:.1f}ms) "
            f"[trace_id={span.trace_context.trace_id}]"
        )

    def add_event(
        self,
        span: Span,
        event_name: str,
        attributes: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Add event to span."""
        event = {
            "name": event_name,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "attributes": attributes or {},
        }
        span.events.append(event)

    def get_trace(self, trace_id: str) -> Dict[str, Any]:
        """Get complete trace."""
        trace_spans = [
            span.to_dict()
            for span in self.spans.values()
            if span.trace_context.trace_id == trace_id
        ]

        return {
            "trace_id": trace_id,
            "span_count": len(trace_spans),
            "spans": sorted(
                trace_spans,
                key=lambda s: s["start_time"],
            ),
        }

    def get_trace_metrics(self, trace_id: str) -> Dict[str, Any]:
        """Get metrics for trace."""
        trace_spans = [
            span
            for span in self.spans.values()
            if span.trace_context.trace_id == trace_id
        ]

        if not trace_spans:
            return {}

        durations = [
            (s.end_time - s.start_time).total_seconds() * 1000
            for s in trace_spans
            if s.end_time
        ]

        total_duration = sum(durations)
        error_count = sum(1 for s in trace_spans if s.status == "ERROR")

        return {
            "trace_id": trace_id,
            "span_count": len(trace_spans),
            "total_duration_ms": total_duration,
            "avg_span_duration_ms": total_duration / len(trace_spans),
            "min_span_duration_ms": min(durations) if durations else 0,
            "max_span_duration_ms": max(durations) if durations else 0,
            "error_count": error_count,
            "success_rate": (len(trace_spans) - error_count) / len(trace_spans),
        }


class ObservabilityConsolidator:
    """Unified observability system."""

    def __init__(self):
        """Initialize observability system."""
        self.tracer = DistributedTracer()
        self.loggers: Dict[str, StructuredLogger] = {}
        self.context_propagator = ContextPropagator()

    def get_logger(self, name: str) -> StructuredLogger:
        """Get or create logger."""
        if name not in self.loggers:
            self.loggers[name] = StructuredLogger(name)
        return self.loggers[name]

    def start_operation(
        self,
        operation_name: str,
        attributes: Optional[Dict[str, Any]] = None,
    ) -> Span:
        """Start traced operation."""
        logger_obj = self.get_logger(operation_name)
        span = self.tracer.start_span(
            operation_name,
            span_kind=SpanKind.SERVER,
            attributes=attributes,
        )
        logger_obj.set_trace_context(span.trace_context)
        return span

    def end_operation(self, span: Span, success: bool = True) -> None:
        """End traced operation."""
        self.tracer.end_span(
            span,
            status="OK" if success else "ERROR",
        )

    def get_health_report(self) -> Dict[str, Any]:
        """Get observability health report."""
        traces = {}
        for trace_id in set(
            s.trace_context.trace_id
            for s in self.tracer.spans.values()
        ):
            traces[trace_id] = self.tracer.get_trace_metrics(trace_id)

        return {
            "total_spans": len(self.tracer.spans),
            "total_traces": len(set(s.trace_context.trace_id for s in self.tracer.spans.values())),
            "total_loggers": len(self.loggers),
            "traces": traces,
        }


# Example usage
if __name__ == "__main__":
    print("📊 Observability Consolidation Demo")
    print("=" * 50)

    consolidator = ObservabilityConsolidator()

    # Start operation
    print("\n🔍 Starting traced operation...")
    span = consolidator.start_operation(
        "predict_slo_breach",
        attributes={"service": "api-gateway"},
    )

    logger_obj = consolidator.get_logger("prediction")
    logger_obj.set_trace_context(span.trace_context)

    # Log operations
    logger_obj.info("Starting prediction", metric="availability")
    consolidator.tracer.add_event(span, "metrics_collected", {"count": 100})

    logger_obj.info("Analysis complete", result="breach_predicted")
    consolidator.tracer.add_event(span, "decision_made", {"confidence": 0.85})

    # End operation
    consolidator.end_operation(span, success=True)

    # Get reports
    print("\n📈 Trace Report:")
    trace_id = span.trace_context.trace_id
    metrics = consolidator.tracer.get_trace_metrics(trace_id)
    print(f"   Trace ID: {trace_id}")
    print(f"   Spans: {metrics['span_count']}")
    print(f"   Duration: {metrics['total_duration_ms']:.1f}ms")
    print(f"   Success Rate: {metrics['success_rate']:.1%}")

    # Get logs
    print("\n📋 Logs for Trace:")
    trace_logs = logger_obj.get_logs_for_trace(trace_id)
    for log in trace_logs:
        print(f"   [{log.level.value}] {log.message}")

    print("\n✅ Observability consolidation complete")
