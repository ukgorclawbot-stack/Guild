"""
Guild Integration for Structured Logging

This module provides integration between the structured logging system
and the Guild task management system, enabling comprehensive
monitoring of multi-agent workflows.
"""

from typing import Dict, Any, Optional
from .structured_logging import (
    StructuredLogger,
    AgentContext,
    WorkflowContext,
    WorkflowStage,
    get_structured_logger,
    LogLevel,
)


class GuildLoggingIntegration:
    """
    Integration layer between Guild system and structured logging

    Automatically logs Guild events (task assignments, completions,
    agent check-ins) with rich context for debugging multi-agent workflows.
    """

    def __init__(self, logger: Optional[StructuredLogger] = None):
        self.logger = logger or get_structured_logger()
        self._guild_agents: Dict[str, Dict[str, Any]] = {}
        self._task_metadata: Dict[str, Dict[str, Any]] = {}

    def log_agent_checkin(self, agent_id: str, checkin_result: Dict[str, Any]):
        """Log agent check-in with Guild system"""
        # Register agent context
        agent_context = AgentContext(
            agent_id=agent_id,
            agent_type=self._infer_agent_type(agent_id),
            current_task=checkin_result.get("current_task"),
            session_id=checkin_result.get("session_id"),
            capabilities=self._get_agent_capabilities(agent_id),
        )
        self.logger.register_agent(agent_context)

        # Store Guild agent info
        self._guild_agents[agent_id] = checkin_result

        # Log check-in event
        self.logger.info(
            f"Guild agent check-in: {agent_id}",
            agent_id=agent_id,
            event_type="guild_checkin",
            agent_status=checkin_result.get("agent_status"),
            available_tasks_count=len(checkin_result.get("available_tasks", [])),
            guild_message=checkin_result.get("guild_message"),
        )

    def log_task_assignment(
        self, agent_id: str, task_id: str, task_title: str, success: bool, message: str
    ):
        """Log task assignment from Guild system"""
        if success:
            # Update agent context with current task
            if agent_id in self._guild_agents:
                self._guild_agents[agent_id]["current_task"] = task_id

            # Update registered agent context
            active_agents = self.logger.get_active_agents()
            if agent_id in active_agents:
                active_agents[agent_id].current_task = task_id

            self.logger.log_task_assignment(agent_id, task_id, task_title)

            # Start workflow for task execution
            workflow_context = WorkflowContext(
                workflow_id=f"task-{task_id}",
                workflow_type="guild_task_execution",
                stage=WorkflowStage.EXECUTION,
                metadata={
                    "task_id": task_id,
                    "task_title": task_title,
                    "assigned_agent": agent_id,
                },
            )
            self.logger.start_workflow(workflow_context)
        else:
            self.logger.warning(
                f"Failed task assignment: {task_id} to {agent_id} - {message}",
                agent_id=agent_id,
                task_id=task_id,
                event_type="task_assignment_failed",
                error_message=message,
            )

    def log_task_completion(
        self, agent_id: str, task_id: str, task_title: str, success: bool, message: str
    ):
        """Log task completion from Guild system"""
        if success:
            # Update agent context
            if agent_id in self._guild_agents:
                self._guild_agents[agent_id]["current_task"] = None

            # Update registered agent context
            active_agents = self.logger.get_active_agents()
            if agent_id in active_agents:
                active_agents[agent_id].current_task = None

            self.logger.log_task_completion(agent_id, task_id, task_title, success)

            # End task execution workflow
            self.logger.end_workflow(f"task-{task_id}", success)

            # Log completion details
            self.logger.info(
                f"Guild task completed: {task_id} by {agent_id}",
                agent_id=agent_id,
                task_id=task_id,
                event_type="guild_task_completion",
                completion_message=message,
            )
        else:
            self.logger.error(
                f"Failed task completion: {task_id} by {agent_id} - {message}",
                agent_id=agent_id,
                task_id=task_id,
                event_type="task_completion_failed",
                error_message=message,
            )

    def log_guild_status(self, guild_status: Dict[str, Any]):
        """Log overall Guild status"""
        task_counts = guild_status.get("task_counts", {})
        agent_counts = guild_status.get("agent_counts", {})
        progress_percent = guild_status.get("progress_percent", 0)

        self.logger.info(
            f"Guild status report: {progress_percent:.1f}% complete",
            event_type="guild_status_report",
            progress_percent=progress_percent,
            task_counts=task_counts,
            agent_counts=agent_counts,
            active_assignments=guild_status.get("active_assignments", []),
        )

    def log_agent_communication(
        self, from_agent: str, to_agent: str, message_type: str, content: Any
    ):
        """Log communication between agents"""
        self.logger.log_agent_communication(
            from_agent=from_agent,
            to_agent=to_agent,
            message=str(content),
            communication_type=message_type,
        )

    def log_workflow_coordination(
        self, workflow_id: str, coordinator: str, participants: list, action: str
    ):
        """Log workflow coordination events"""
        self.logger.info(
            f"Workflow coordination: {action} by {coordinator}",
            workflow_id=workflow_id,
            coordinator=coordinator,
            participants=participants,
            action=action,
            event_type="workflow_coordination",
        )

        # Start/update coordination workflow
        if action == "started":
            workflow_context = WorkflowContext(
                workflow_id=f"coordination-{workflow_id}",
                workflow_type="agent_coordination",
                stage=WorkflowStage.COORDINATION,
                metadata={"coordinator": coordinator, "participants": participants},
            )
            self.logger.start_workflow(workflow_context)
        elif action == "completed":
            self.logger.end_workflow(f"coordination-{workflow_id}", success=True)

    def log_dependency_resolution(
        self, task_id: str, dependencies: list, resolved: list, blocked: list
    ):
        """Log task dependency resolution"""
        self.logger.info(
            f"Dependency resolution for {task_id}",
            task_id=task_id,
            event_type="dependency_resolution",
            dependencies=dependencies,
            resolved_dependencies=resolved,
            blocking_dependencies=blocked,
            all_dependencies_resolved=len(blocked) == 0,
        )

    def log_performance_metrics(self, agent_id: str, metrics: Dict[str, Any]):
        """Log agent performance metrics"""
        for metric_name, metric_value in metrics.items():
            self.logger.log_performance_metric(
                metric_name=f"{agent_id}_{metric_name}",
                metric_value=metric_value,
                agent_id=agent_id,
            )

    def log_error_with_context(
        self,
        agent_id: str,
        task_id: Optional[str],
        error: Exception,
        context: Dict[str, Any],
    ):
        """Log error with full agent and task context"""
        self.logger.error(
            f"Agent error: {type(error).__name__}: {str(error)}",
            agent_id=agent_id,
            task_id=task_id,
            error=error,
            event_type="agent_error",
            error_context=context,
        )

    def _infer_agent_type(self, agent_id: str) -> str:
        """Infer agent type from agent ID"""
        if "claude" in agent_id.lower():
            return "ai_assistant"
        elif "codex" in agent_id.lower():
            return "code_generator"
        elif "android" in agent_id.lower():
            return "mobile_developer"
        elif "copilot" in agent_id.lower():
            return "coding_assistant"
        elif "sixth" in agent_id.lower():
            return "general_agent"
        elif "kiro" in agent_id.lower():
            return "orchestrator"
        else:
            return "unknown"

    def _get_agent_capabilities(self, agent_id: str) -> list:
        """Get capabilities based on agent type"""
        agent_type = self._infer_agent_type(agent_id)

        capabilities_map = {
            "ai_assistant": ["analysis", "planning", "coordination"],
            "code_generator": ["code_generation", "file_operations", "testing"],
            "mobile_developer": ["android_development", "mobile_ui", "mobile_testing"],
            "coding_assistant": ["code_completion", "debugging", "refactoring"],
            "general_agent": ["general_development", "task_execution", "learning"],
            "orchestrator": ["workflow_coordination", "task_management", "monitoring"],
            "unknown": ["general"],
        }

        return capabilities_map.get(agent_type, ["general"])


# Enhanced Guild check-in functions with structured logging integration
def guild_check_in_with_logging(agent_id: str) -> Dict[str, Any]:
    """
    Enhanced Guild check-in with structured logging

    This function wraps the original Guild check-in and automatically
    logs the event with rich context.
    """
    try:
        # Import here to avoid circular imports
        from meta_learning.orchestration.utils.guild_checkin_system import (
            guild_check_in,
        )

        # Perform original check-in
        result = guild_check_in(agent_id)

        # Log with structured logging
        integration = GuildLoggingIntegration()
        integration.log_agent_checkin(agent_id, result)

        return result

    except Exception as e:
        # Log error even if check-in fails
        logger = get_structured_logger()
        logger.error(
            f"Guild check-in failed for {agent_id}",
            agent_id=agent_id,
            error=e,
            event_type="guild_checkin_error",
        )
        raise


def guild_assign_task_with_logging(agent_id: str, task_id: str) -> tuple:
    """
    Enhanced Guild task assignment with structured logging
    """
    try:
        from meta_learning.orchestration.utils.guild_checkin_system import (
            guild_assign_task,
        )

        success, message = guild_assign_task(agent_id, task_id)

        # Get task title from result or use task ID
        task_title = task_id  # Could be enhanced to fetch actual title

        integration = GuildLoggingIntegration()
        integration.log_task_assignment(agent_id, task_id, task_title, success, message)

        return success, message

    except Exception as e:
        logger = get_structured_logger()
        logger.error(
            f"Guild task assignment failed: {task_id} to {agent_id}",
            agent_id=agent_id,
            task_id=task_id,
            error=e,
            event_type="guild_assignment_error",
        )
        raise


def guild_complete_task_with_logging(agent_id: str, task_id: str) -> tuple:
    """
    Enhanced Guild task completion with structured logging
    """
    try:
        from meta_learning.orchestration.utils.guild_checkin_system import (
            guild_complete_task,
        )

        success, message = guild_complete_task(agent_id, task_id)

        # Get task title from result or use task ID
        task_title = task_id  # Could be enhanced to fetch actual title

        integration = GuildLoggingIntegration()
        integration.log_task_completion(agent_id, task_id, task_title, success, message)

        return success, message

    except Exception as e:
        logger = get_structured_logger()
        logger.error(
            f"Guild task completion failed: {task_id} by {agent_id}",
            agent_id=agent_id,
            task_id=task_id,
            error=e,
            event_type="guild_completion_error",
        )
        raise


def guild_status_with_logging() -> Dict[str, Any]:
    """
    Enhanced Guild status with structured logging
    """
    try:
        from meta_learning.orchestration.utils.guild_checkin_system import guild_status

        status = guild_status()

        integration = GuildLoggingIntegration()
        integration.log_guild_status(status)

        return status

    except Exception as e:
        logger = get_structured_logger()
        logger.error(
            "Guild status check failed", error=e, event_type="guild_status_error"
        )
        raise


if __name__ == "__main__":
    # Demo usage
    logger = get_structured_logger()
    integration = GuildLoggingIntegration(logger)

    # Simulate agent check-in
    checkin_result = {
        "agent_id": "demo-agent-001",
        "agent_status": "available",
        "current_task": None,
        "available_tasks": [
            {"task_id": "AAS-005", "title": "Implement Structured Logging"},
            {"task_id": "AAS-006", "title": "Add Health Check Endpoints"},
        ],
        "guild_message": "Welcome to the Guild! 2 tasks available.",
    }

    integration.log_agent_checkin("demo-agent-001", checkin_result)

    # Simulate task assignment
    integration.log_task_assignment(
        "demo-agent-001",
        "AAS-005",
        "Implement Structured Logging",
        True,
        "Task assigned successfully",
    )

    # Simulate agent communication
    integration.log_agent_communication(
        "demo-agent-001",
        "guild-system",
        "task_update",
        {"task_id": "AAS-005", "status": "in_progress", "progress": 75},
    )

    # Simulate task completion
    integration.log_task_completion(
        "demo-agent-001",
        "AAS-005",
        "Implement Structured Logging",
        True,
        "Task completed successfully",
    )

    print("Guild integration demo complete!")
