#!/usr/bin/env python3
"""
Minimal Structured Logging Implementation

A simplified version that demonstrates the structured logging concept
without complex dependencies.
"""

import json
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional
from dataclasses import dataclass, field, asdict
from enum import Enum


class LogLevel(Enum):
    """Log levels"""

    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class WorkflowStage(Enum):
    """Workflow stages"""

    INITIALIZATION = "initialization"
    PLANNING = "planning"
    EXECUTION = "execution"
    COORDINATION = "coordination"
    COMPLETION = "completion"


@dataclass
class AgentContext:
    """Agent context"""

    agent_id: str
    agent_type: str
    current_task: Optional[str] = None
    capabilities: list = field(default_factory=list)


@dataclass
class WorkflowContext:
    """Workflow context"""

    workflow_id: str
    workflow_type: str
    stage: WorkflowStage
    metadata: Dict[str, Any] = field(default_factory=dict)


class MinimalStructuredLogger:
    """Minimal structured logging implementation"""

    def __init__(self, log_file: str = "logs/minimal_structured.log"):
        self.log_file = Path(log_file)
        self.log_file.parent.mkdir(parents=True, exist_ok=True)
        self._active_agents: Dict[str, AgentContext] = {}
        self._active_workflows: Dict[str, WorkflowContext] = {}

    def register_agent(self, agent_context: AgentContext):
        """Register agent"""
        self._active_agents[agent_context.agent_id] = agent_context
        self.info(
            f"Agent registered: {agent_context.agent_id}",
            agent_id=agent_context.agent_id,
            agent_type=agent_context.agent_type,
            capabilities=agent_context.capabilities,
            event_type="agent_registered",
        )

    def unregister_agent(self, agent_id: str):
        """Unregister agent"""
        if agent_id in self._active_agents:
            del self._active_agents[agent_id]
            self.info(
                f"Agent unregistered: {agent_id}",
                agent_id=agent_id,
                event_type="agent_unregistered",
            )

    def start_workflow(self, workflow_context: WorkflowContext):
        """Start workflow"""
        self._active_workflows[workflow_context.workflow_id] = workflow_context
        self.info(
            f"Workflow started: {workflow_context.workflow_id}",
            workflow_id=workflow_context.workflow_id,
            workflow_type=workflow_context.workflow_type,
            stage=workflow_context.stage.value,
            event_type="workflow_started",
        )

    def end_workflow(self, workflow_id: str, success: bool = True):
        """End workflow"""
        if workflow_id in self._active_workflows:
            del self._active_workflows[workflow_id]
            self.info(
                f"Workflow ended: {workflow_id}",
                workflow_id=workflow_id,
                success=success,
                event_type="workflow_ended",
            )

    def _create_log_entry(self, level: LogLevel, message: str, **kwargs):
        """Create log entry"""
        entry = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": level.value,
            "message": message,
            "correlation_id": str(uuid.uuid4()),
            **kwargs,
        }

        # Add agent context if available
        if "agent_id" in kwargs and kwargs["agent_id"] in self._active_agents:
            entry["agent_context"] = asdict(self._active_agents[kwargs["agent_id"]])

        # Add workflow context if available
        if "workflow_id" in kwargs and kwargs["workflow_id"] in self._active_workflows:
            workflow_dict = asdict(self._active_workflows[kwargs["workflow_id"]])
            # Convert enum to string for JSON serialization
            workflow_dict["stage"] = workflow_dict["stage"].value
            entry["workflow_context"] = workflow_dict

        return entry

    def _log(self, level: LogLevel, message: str, **kwargs):
        """Internal logging method"""
        log_entry = self._create_log_entry(level, message, **kwargs)
        json_line = json.dumps(log_entry)

        # Write to file
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(json_line + "\n")

        # Also print to console
        print(f"[{level.value}] {message}")

    def info(self, message: str, **kwargs):
        """Log info message"""
        self._log(LogLevel.INFO, message, **kwargs)

    def error(self, message: str, **kwargs):
        """Log error message"""
        self._log(LogLevel.ERROR, message, **kwargs)

    def log_agent_communication(self, from_agent: str, to_agent: str, message: str):
        """Log agent communication"""
        self.info(
            f"Agent communication: {from_agent} -> {to_agent}",
            from_agent=from_agent,
            to_agent=to_agent,
            communication_content=message,
            event_type="agent_communication",
        )

    def log_task_assignment(self, agent_id: str, task_id: str, task_title: str):
        """Log task assignment"""
        self.info(
            f"Task assigned: {task_id} to {agent_id}",
            agent_id=agent_id,
            task_id=task_id,
            task_title=task_title,
            event_type="task_assignment",
        )

    def log_task_completion(
        self, agent_id: str, task_id: str, task_title: str, success: bool = True
    ):
        """Log task completion"""
        self.info(
            f"Task completed: {task_id} by {agent_id}",
            agent_id=agent_id,
            task_id=task_id,
            task_title=task_title,
            success=success,
            event_type="task_completion",
        )

    def log_performance_metric(
        self, metric_name: str, metric_value: float, unit: str = "ms"
    ):
        """Log performance metric"""
        self.info(
            f"Performance metric: {metric_name} = {metric_value}{unit}",
            metric_name=metric_name,
            metric_value=metric_value,
            unit=unit,
            event_type="performance_metric",
        )


def test_minimal_implementation():
    """Test the minimal implementation"""
    print("Testing minimal structured logging implementation...")

    # Create logger
    logger = MinimalStructuredLogger()

    # Register agent
    agent_context = AgentContext(
        agent_id="test-agent-001",
        agent_type="test_agent",
        capabilities=["testing", "debugging"],
    )
    logger.register_agent(agent_context)

    # Start workflow
    workflow_context = WorkflowContext(
        workflow_id="test-workflow-001",
        workflow_type="test_workflow",
        stage=WorkflowStage.EXECUTION,
        metadata={"test": True},
    )
    logger.start_workflow(workflow_context)

    # Log various events
    logger.log_task_assignment("test-agent-001", "TEST-001", "Test Task")
    logger.log_agent_communication("test-agent-001", "test-agent-002", "Hello!")
    logger.log_performance_metric("response_time", 45.2)
    logger.log_task_completion("test-agent-001", "TEST-001", "Test Task", True)

    # End workflow and unregister agent
    logger.end_workflow("test-workflow-001", True)
    logger.unregister_agent("test-agent-001")

    print("Test completed successfully!")

    # Show sample log output
    if logger.log_file.exists():
        print("\nSample log output:")
        print("=" * 50)
        with open(logger.log_file, "r") as f:
            lines = f.readlines()
            for i, line in enumerate(lines[-5:], 1):
                entry = json.loads(line.strip())
                print(f"{i}. {entry['level']}: {entry['message']}")
                if "event_type" in entry:
                    print(f"   Event: {entry['event_type']}")
                print()


if __name__ == "__main__":
    test_minimal_implementation()
