"""
Structured Logging System for Multi-Agent Workflows

This module provides a comprehensive structured logging system designed specifically
for debugging and monitoring multi-agent coordination in the AAS project.

Features:
- JSON-structured logs for easy parsing and analysis
- Agent-specific context tracking
- Workflow execution tracing
- Performance metrics collection
- Error correlation across agents
- Log aggregation and filtering capabilities
"""

import json
import logging
import os
import sys
import time
import uuid
from datetime import datetime, UTC
from enum import Enum
from pathlib import Path
from typing import Any, Dict, Optional, Union
from dataclasses import dataclass, field, asdict

loguru_logger = None
LOGURU_AVAILABLE = False


def _is_stub_loguru(module: Any) -> bool:
    module_path = getattr(module, "__file__", "")
    if not module_path:
        return False
    return Path(module_path).name == "loguru.py"


try:
    import loguru as _loguru_module
    from loguru import logger as _loguru_logger

    if not _is_stub_loguru(_loguru_module):
        LOGURU_AVAILABLE = True
        loguru_logger = _loguru_logger
    else:
        loguru_logger = None
except Exception:
    loguru_logger = None
    LOGURU_AVAILABLE = False


class _AutoCloseFileHandler(logging.Handler):
    def __init__(self, filename: str, encoding: str = "utf-8") -> None:
        super().__init__()
        self.filename = filename
        self.encoding = encoding

    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = self.format(record)
            with open(self.filename, "a", encoding=self.encoding) as handle:
                handle.write(msg + "\n")
        except Exception:
            self.handleError(record)


class LogLevel(Enum):
    """Log levels for structured logging"""

    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class WorkflowStage(Enum):
    """Workflow stages for tracking execution flow"""

    INITIALIZATION = "initialization"
    PLANNING = "planning"
    EXECUTION = "execution"
    COORDINATION = "coordination"
    COMMUNICATION = "communication"
    COMPLETION = "completion"
    ERROR = "error"


_TRUTHY = {"1", "true", "yes", "y", "on"}


def _is_truthy(value: Optional[str]) -> bool:
    return value is not None and value.strip().lower() in _TRUTHY


def _resolve_log_level(value: Optional[str]) -> str:
    if value:
        return value.strip().upper()
    raw = os.getenv("AAS_LOG_LEVEL") or os.getenv("LOG_LEVEL")
    if raw:
        return raw.strip().upper()
    return "DEBUG"


def _resolve_log_file(value: Optional[str]) -> Optional[str]:
    if value is not None:
        stripped = value.strip()
        return stripped or None
    raw = os.getenv("AAS_STRUCTURED_LOG_FILE") or os.getenv("AAS_LOG_FILE")
    if raw is not None:
        stripped = raw.strip()
        return stripped or None
    return "logs/aas_structured.log"


def _resolve_json_format(value: Optional[bool]) -> bool:
    if value is not None:
        return value
    raw_format = os.getenv("AAS_LOG_FORMAT")
    if raw_format:
        return raw_format.strip().lower() == "json"
    structured_flag = os.getenv("AAS_STRUCTURED_LOGGING")
    if structured_flag is not None:
        return _is_truthy(structured_flag)
    return True


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


@dataclass
class AgentContext:
    """Agent context information for structured logging"""

    agent_id: str
    agent_type: str
    current_task: Optional[str] = None
    workflow_id: Optional[str] = None
    session_id: Optional[str] = None
    capabilities: list = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class WorkflowContext:
    """Workflow context information for structured logging"""

    workflow_id: str
    workflow_type: str
    stage: WorkflowStage
    parent_workflow_id: Optional[str] = None
    child_workflows: list = field(default_factory=list)
    start_time: float = field(default_factory=time.time)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["stage"] = self.stage.name
        return data


@dataclass
class LogEntry:
    """Structured log entry with full context"""

    timestamp: str
    level: LogLevel
    message: str
    agent_context: Optional[AgentContext] = None
    workflow_context: Optional[WorkflowContext] = None
    correlation_id: Optional[str] = None
    trace_id: Optional[str] = None
    span_id: Optional[str] = None
    duration_ms: Optional[float] = None
    error_details: Optional[Dict[str, Any]] = None
    performance_metrics: Optional[Dict[str, Any]] = None
    custom_fields: Dict[str, Any] = field(default_factory=dict)

    def __init__(
        self,
        timestamp: str,
        level: LogLevel,
        message: str,
        agent_context: Optional[AgentContext] = None,
        workflow_context: Optional[WorkflowContext] = None,
        correlation_id: Optional[str] = None,
        trace_id: Optional[str] = None,
        span_id: Optional[str] = None,
        duration_ms: Optional[float] = None,
        error_details: Optional[Dict[str, Any]] = None,
        performance_metrics: Optional[Dict[str, Any]] = None,
        custom_fields: Optional[Dict[str, Any]] = None,
        **kwargs,
    ):
        self.timestamp = timestamp
        self.level = level
        self.message = message
        self.agent_context = agent_context
        self.workflow_context = workflow_context
        self.correlation_id = correlation_id
        self.trace_id = trace_id
        self.span_id = span_id
        self.duration_ms = duration_ms
        self.error_details = error_details
        self.performance_metrics = performance_metrics
        merged_fields: Dict[str, Any] = {}
        if custom_fields:
            merged_fields.update(custom_fields)
        if kwargs:
            merged_fields.update(kwargs)
        self.custom_fields = merged_fields

    def to_dict(self) -> Dict[str, Any]:
        """Convert log entry to dictionary for JSON serialization"""
        data = asdict(self)
        data["level"] = self.level.value
        if self.agent_context:
            data["agent_context"] = self.agent_context.to_dict()
        if self.workflow_context:
            data["workflow_context"] = self.workflow_context.to_dict()
        custom_fields = data.pop("custom_fields", {}) or {}
        data.update(custom_fields)
        return data


class StructuredLogger:
    """
    Main structured logging system for multi-agent workflows

    Provides comprehensive logging capabilities with agent context tracking,
    workflow tracing, and performance monitoring.
    """

    def __init__(
        self,
        log_file: Optional[str] = None,
        enable_console: bool = True,
        json_format: Optional[bool] = None,
        log_level: Optional[str] = None,
        rotation: str = "10 MB",
        retention: str = "7 days",
        compression: str = "gz",
    ):
        self.log_file = _resolve_log_file(log_file)
        self.enable_console = enable_console
        self.json_format = _resolve_json_format(json_format)
        self.log_level = _resolve_log_level(log_level)
        self.rotation = rotation
        self.retention = retention
        self.compression = compression
        self._loguru_sink_ids: list[int] = []

        # Ensure log directory exists
        if self.log_file:
            Path(self.log_file).parent.mkdir(parents=True, exist_ok=True)

        # Initialize loggers
        self._setup_loggers()

        # Active contexts
        self._active_agents: Dict[str, AgentContext] = {}
        self._active_workflows: Dict[str, WorkflowContext] = {}

        # Performance tracking
        self._performance_timers: Dict[str, float] = {}

        self.info(
            "Structured logging system initialized",
            system="aas_structured_logging",
            log_file=self.log_file,
        )

    def _setup_loggers(self):
        """Setup loguru or standard logging based on availability"""
        if LOGURU_AVAILABLE:
            self._setup_loguru()
        else:
            self._setup_standard_logging()

    def _setup_loguru(self):
        """Setup loguru logger with structured formatting"""
        try:
            # Remove default handlers
            loguru_logger.remove()
            self._loguru_sink_ids = []

            # Console handler
            if self.enable_console:
                if self.json_format:
                    sink_id = loguru_logger.add(
                        sys.stdout, format="{message}", serialize=True, level="DEBUG"
                    )
                else:
                    format_string = (
                        "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
                        "<level>{level: <8}</level> | "
                        "<cyan>{extra[agent_id]}</cyan>:"
                        "<cyan>{extra[workflow_id]}</cyan> | {message}"
                    )
                    sink_id = loguru_logger.add(
                        sys.stdout,
                        format=format_string,
                        level="DEBUG",
                    )
                self._loguru_sink_ids.append(sink_id)

            # File handler
            if self.log_file:
                sink_id = loguru_logger.add(
                    lambda message: self._write_loguru_to_file(message),
                    format="{message}",
                    serialize=True,
                    level="DEBUG",
                )
                self._loguru_sink_ids.append(sink_id)

            self.logger = loguru_logger
        except Exception as e:
            print(f"Failed to setup loguru: {e}")
            self.logger = None

    def _setup_standard_logging(self):
        """Setup standard logging as fallback"""
        self.logger = logging.getLogger("aas_structured")
        self.logger.setLevel(self.log_level)

        # Clear existing handlers (close them first to avoid ResourceWarnings)
        for handler in list(self.logger.handlers):
            try:
                handler.flush()
            except Exception:
                pass
            try:
                handler.close()
            except Exception:
                pass
            self.logger.removeHandler(handler)

        # Create formatter
        if self.json_format:
            formatter = logging.Formatter("%(message)s")
        else:
            formatter = logging.Formatter(
                "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
            )

        # Console handler
        if self.enable_console:
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setFormatter(formatter)
            console_handler.setLevel(self.log_level)
            self.logger.addHandler(console_handler)

        # File handler
        if self.log_file:
            file_handler = _AutoCloseFileHandler(self.log_file)
            file_handler.setFormatter(formatter)
            file_handler.setLevel(self.log_level)
            self.logger.addHandler(file_handler)

    def _write_loguru_to_file(self, message: Any) -> None:
        if not self.log_file:
            return
        text = str(message)
        if not text.endswith("\n"):
            text += "\n"
        with open(self.log_file, "a", encoding="utf-8") as handle:
            handle.write(text)

    def close(self) -> None:
        if LOGURU_AVAILABLE and loguru_logger is not None:
            for sink_id in self._loguru_sink_ids:
                try:
                    loguru_logger.remove(sink_id)
                except Exception:
                    pass
            self._loguru_sink_ids = []
        if self.logger and hasattr(self.logger, "handlers"):
            for handler in list(self.logger.handlers):
                try:
                    handler.flush()
                except Exception:
                    pass
                try:
                    handler.close()
                except Exception:
                    pass
                self.logger.removeHandler(handler)

    def _create_log_entry(
        self,
        level: LogLevel,
        message: str,
        agent_id: Optional[str] = None,
        workflow_id: Optional[str] = None,
        correlation_id: Optional[str] = None,
        trace_id: Optional[str] = None,
        span_id: Optional[str] = None,
        duration_ms: Optional[float] = None,
        error_details: Optional[Dict[str, Any]] = None,
        performance_metrics: Optional[Dict[str, Any]] = None,
        **kwargs,
    ) -> LogEntry:
        """Create a structured log entry"""

        # Auto-generate correlation ID if not provided
        if correlation_id is None:
            correlation_id = str(uuid.uuid4())

        # Get agent context
        agent_context = None
        if agent_id and agent_id in self._active_agents:
            agent_context = self._active_agents[agent_id]

        # Get workflow context
        workflow_context = None
        if workflow_id and workflow_id in self._active_workflows:
            workflow_context = self._active_workflows[workflow_id]

        return LogEntry(
            timestamp=_utc_now_iso(),
            level=level,
            message=message,
            agent_context=agent_context,
            workflow_context=workflow_context,
            correlation_id=correlation_id,
            trace_id=trace_id,
            span_id=span_id,
            duration_ms=duration_ms,
            error_details=error_details,
            performance_metrics=performance_metrics,
            custom_fields=kwargs,
        )

    def _log(self, level: LogLevel, log_entry: LogEntry):
        """Internal logging method"""
        log_data = log_entry.to_dict()

        if LOGURU_AVAILABLE and self.logger is not None:
            # Bind extra context for non-JSON format
            agent_id = (
                log_entry.agent_context.agent_id
                if log_entry.agent_context
                else "system"
            )
            workflow_id = (
                log_entry.workflow_context.workflow_id
                if log_entry.workflow_context
                else "none"
            )

            # Use appropriate log level for loguru
            level_map = {
                "DEBUG": "DEBUG",
                "INFO": "INFO",
                "WARNING": "WARNING",
                "ERROR": "ERROR",
                "CRITICAL": "CRITICAL",
            }

            log_level = level_map.get(level.value, "INFO")
            message = json.dumps(log_data) if self.json_format else log_entry.message

            self.logger.bind(
                agent_id=agent_id,
                workflow_id=workflow_id,
                correlation_id=log_entry.correlation_id,
                trace_id=log_entry.trace_id,
                span_id=log_entry.span_id,
            ).log(log_level, message)
        elif self.logger is not None:
            # Standard logging fallback - convert string level to integer
            import logging

            level_map = {
                "DEBUG": logging.DEBUG,
                "INFO": logging.INFO,
                "WARNING": logging.WARNING,
                "ERROR": logging.ERROR,
                "CRITICAL": logging.CRITICAL,
            }
            log_level = level_map.get(level.value, logging.INFO)

            if self.json_format:
                self.logger.log(log_level, json.dumps(log_data))
            else:
                self.logger.log(log_level, log_entry.message)
        else:
            # Fallback to print if no logger available
            print(f"{level.value}: {log_entry.message}")

    # Public API methods

    def register_agent(self, agent_context: AgentContext):
        """Register an agent for context tracking"""
        self._active_agents[agent_context.agent_id] = agent_context
        self.info(
            f"Agent registered: {agent_context.agent_id}",
            agent_id=agent_context.agent_id,
            agent_type=agent_context.agent_type,
            capabilities=agent_context.capabilities,
        )

    def unregister_agent(self, agent_id: str):
        """Unregister an agent"""
        if agent_id in self._active_agents:
            del self._active_agents[agent_id]
            self.info(f"Agent unregistered: {agent_id}", agent_id=agent_id)

    def start_workflow(self, workflow_context: WorkflowContext):
        """Start tracking a workflow"""
        self._active_workflows[workflow_context.workflow_id] = workflow_context
        self.info(
            f"Workflow started: {workflow_context.workflow_id}",
            workflow_id=workflow_context.workflow_id,
            workflow_type=workflow_context.workflow_type,
            stage=workflow_context.stage.value,
        )

    def update_workflow_stage(self, workflow_id: str, stage: WorkflowStage):
        """Update workflow stage"""
        if workflow_id in self._active_workflows:
            self._active_workflows[workflow_id].stage = stage
            self.info(
                f"Workflow stage updated: {workflow_id} -> {stage.value}",
                workflow_id=workflow_id,
                stage=stage.value,
            )

    def end_workflow(self, workflow_id: str, success: bool = True):
        """End workflow tracking"""
        if workflow_id in self._active_workflows:
            workflow = self._active_workflows[workflow_id]
            duration_ms = (time.time() - workflow.start_time) * 1000

            self.info(
                f"Workflow ended: {workflow_id}",
                workflow_id=workflow_id,
                success=success,
                duration_ms=duration_ms,
            )

            del self._active_workflows[workflow_id]

    def start_timer(self, timer_name: str):
        """Start a performance timer"""
        self._performance_timers[timer_name] = time.time()

    def end_timer(self, timer_name: str) -> Optional[float]:
        """End a performance timer and return duration"""
        if timer_name in self._performance_timers:
            duration_ms = (time.time() - self._performance_timers[timer_name]) * 1000
            del self._performance_timers[timer_name]
            return duration_ms
        return None

    def debug(self, message: str, **kwargs):
        """Log debug message"""
        log_entry = self._create_log_entry(LogLevel.DEBUG, message, **kwargs)
        self._log(LogLevel.DEBUG, log_entry)

    def info(self, message: str, **kwargs):
        """Log info message"""
        log_entry = self._create_log_entry(LogLevel.INFO, message, **kwargs)
        self._log(LogLevel.INFO, log_entry)

    def warning(self, message: str, **kwargs):
        """Log warning message"""
        log_entry = self._create_log_entry(LogLevel.WARNING, message, **kwargs)
        self._log(LogLevel.WARNING, log_entry)

    def error(self, message: str, error: Optional[Exception] = None, **kwargs):
        """Log error message with optional exception details"""
        error_details = None
        if error:
            error_details = {
                "type": type(error).__name__,
                "message": str(error),
                "traceback": str(error.__traceback__) if error.__traceback__ else None,
            }

        log_entry = self._create_log_entry(
            LogLevel.ERROR, message, error_details=error_details, **kwargs
        )
        self._log(LogLevel.ERROR, log_entry)

    def critical(self, message: str, error: Optional[Exception] = None, **kwargs):
        """Log critical message with optional exception details"""
        error_details = None
        if error:
            error_details = {
                "type": type(error).__name__,
                "message": str(error),
                "traceback": str(error.__traceback__) if error.__traceback__ else None,
            }

        log_entry = self._create_log_entry(
            LogLevel.CRITICAL, message, error_details=error_details, **kwargs
        )
        self._log(LogLevel.CRITICAL, log_entry)

    def log_agent_communication(
        self,
        from_agent: str,
        to_agent: str,
        message: str,
        communication_type: str = "message",
        **kwargs,
    ):
        """Log agent communication"""
        self.info(
            f"Agent communication: {from_agent} -> {to_agent}",
            from_agent=from_agent,
            to_agent=to_agent,
            communication_type=communication_type,
            communication_content=message,
            **kwargs,
        )

    def log_task_assignment(
        self, agent_id: str, task_id: str, task_title: str, **kwargs
    ):
        """Log task assignment"""
        self.info(
            f"Task assigned: {task_id} to {agent_id}",
            agent_id=agent_id,
            task_id=task_id,
            task_title=task_title,
            event_type="task_assignment",
            **kwargs,
        )

    def log_task_completion(
        self,
        agent_id: str,
        task_id: str,
        task_title: str,
        success: bool = True,
        **kwargs,
    ):
        """Log task completion"""
        self.info(
            f"Task completed: {task_id} by {agent_id}",
            agent_id=agent_id,
            task_id=task_id,
            task_title=task_title,
            success=success,
            event_type="task_completion",
            **kwargs,
        )

    def log_performance_metric(
        self,
        metric_name: str,
        metric_value: Union[int, float],
        unit: str = "ms",
        **kwargs,
    ):
        """Log performance metric"""
        self.info(
            f"Performance metric: {metric_name} = {metric_value}{unit}",
            metric_name=metric_name,
            metric_value=metric_value,
            unit=unit,
            event_type="performance_metric",
            **kwargs,
        )

    def log_system_event(self, event_type: str, event_data: Dict[str, Any], **kwargs):
        """Log system event with structured data"""
        self.info(
            f"System event: {event_type}",
            event_type=event_type,
            event_data=event_data,
            **kwargs,
        )

    def get_active_agents(self) -> Dict[str, AgentContext]:
        """Get all currently active agents"""
        return self._active_agents.copy()

    def get_active_workflows(self) -> Dict[str, WorkflowContext]:
        """Get all currently active workflows"""
        return self._active_workflows.copy()

    def export_logs(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        agent_id: Optional[str] = None,
        workflow_id: Optional[str] = None,
        level: Optional[LogLevel] = None,
    ) -> list:
        """
        Export filtered logs from the log file
        This is a placeholder - in production, you'd use a proper log aggregation system
        """
        # Placeholder implementation - would integrate with log analysis system
        return []


# Global logger instance
_global_logger: Optional[StructuredLogger] = None


def get_structured_logger() -> StructuredLogger:
    """Get the global structured logger instance"""
    global _global_logger
    if _global_logger is None:
        _global_logger = StructuredLogger()
    return _global_logger


def setup_structured_logging(
    log_file: Optional[str] = None,
    enable_console: bool = True,
    json_format: bool = True,
    **kwargs,
) -> StructuredLogger:
    """Setup and return a structured logger instance"""
    global _global_logger
    _global_logger = StructuredLogger(
        log_file=log_file,
        enable_console=enable_console,
        json_format=json_format,
        **kwargs,
    )
    return _global_logger


# Convenience functions for quick access
def register_agent(agent_id: str, agent_type: str, **kwargs):
    """Register an agent with the global logger"""
    logger = get_structured_logger()
    agent_context = AgentContext(agent_id=agent_id, agent_type=agent_type, **kwargs)
    logger.register_agent(agent_context)


def start_workflow(
    workflow_id: str,
    workflow_type: str,
    stage: WorkflowStage = WorkflowStage.INITIALIZATION,
    **kwargs,
):
    """Start a workflow with the global logger"""
    logger = get_structured_logger()
    workflow_context = WorkflowContext(
        workflow_id=workflow_id, workflow_type=workflow_type, stage=stage, **kwargs
    )
    logger.start_workflow(workflow_context)


def log_agent_communication(from_agent: str, to_agent: str, message: str, **kwargs):
    """Log agent communication with the global logger"""
    logger = get_structured_logger()
    logger.log_agent_communication(from_agent, to_agent, message, **kwargs)


def log_task_assignment(agent_id: str, task_id: str, task_title: str, **kwargs):
    """Log task assignment with the global logger"""
    logger = get_structured_logger()
    logger.log_task_assignment(agent_id, task_id, task_title, **kwargs)


def log_task_completion(agent_id: str, task_id: str, task_title: str, **kwargs):
    """Log task completion with the global logger"""
    logger = get_structured_logger()
    logger.log_task_completion(agent_id, task_id, task_title, **kwargs)


if __name__ == "__main__":
    # Demo usage
    logger = StructuredLogger(
        log_file="logs/demo_structured.log", enable_console=True, json_format=True
    )

    # Register an agent
    agent_context = AgentContext(
        agent_id="demo-agent-001",
        agent_type="orchestrator",
        current_task="AAS-005",
        capabilities=["logging", "coordination", "monitoring"],
    )
    logger.register_agent(agent_context)

    # Start a workflow
    workflow_context = WorkflowContext(
        workflow_id="demo-workflow-001",
        workflow_type="structured_logging_implementation",
        stage=WorkflowStage.EXECUTION,
    )
    logger.start_workflow(workflow_context)

    # Log various events
    logger.log_task_assignment(
        agent_id="demo-agent-001",
        task_id="AAS-005",
        task_title="Implement Structured Logging",
    )

    logger.start_timer("implementation_timer")
    time.sleep(0.1)  # Simulate work
    duration = logger.end_timer("implementation_timer")

    logger.log_performance_metric("implementation_time", duration, "ms")

    logger.log_agent_communication(
        from_agent="demo-agent-001",
        to_agent="guild-system",
        message="Task AAS-005 completed successfully",
    )

    logger.log_task_completion(
        agent_id="demo-agent-001",
        task_id="AAS-005",
        task_title="Implement Structured Logging",
        success=True,
    )

    logger.end_workflow("demo-workflow-001", success=True)
    logger.unregister_agent("demo-agent-001")

    print("\nDemo complete! Check 'logs/demo_structured.log' for structured output.")
