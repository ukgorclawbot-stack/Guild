#!/usr/bin/env python3
"""
Structured Logging System Demo

This script demonstrates the comprehensive structured logging system
implemented for AAS multi-agent workflows.

Features demonstrated:
- Agent context tracking
- Workflow execution tracing
- Performance monitoring
- Error correlation
- Guild integration
- JSON structured output
"""

import sys
import time
import random
from pathlib import Path

# Add project root to Python path
sys.path.insert(0, ".")

try:
    from core.structured_logging import (
        StructuredLogger,
        AgentContext,
        WorkflowContext,
        WorkflowStage,
        setup_structured_logging,
        get_structured_logger,
    )
    from core.structured_logging_config import get_development_config
    from core.guild_logging_integration import GuildLoggingIntegration

    DEMO_AVAILABLE = True
except ImportError as e:
    print(f"Error: Could not import structured logging modules: {e}")
    print("Please ensure the structured logging system is properly implemented.")
    DEMO_AVAILABLE = False


def demo_basic_logging():
    """Demonstrate basic structured logging functionality"""
    print("🚀 Starting Basic Logging Demo")
    print("=" * 50)

    # Setup logger with demo configuration
    config = get_development_config()
    config.log_file = "logs/demo_basic.log"
    config.enable_console = True
    config.json_format = True

    logger = setup_structured_logging(
        log_file=config.log_file,
        enable_console=config.enable_console,
        json_format=config.json_format,
    )

    # Log basic events
    logger.info("Structured logging system initialized", system="aas_demo")
    logger.debug("Debug message for detailed tracing", debug_level="verbose")
    logger.warning("Warning message for potential issues", warning_type="configuration")

    # Log with custom fields
    logger.info(
        "Custom log entry with additional context",
        custom_field_1="value1",
        custom_field_2=42,
        metadata={"nested": "data", "array": [1, 2, 3]},
    )

    print("✅ Basic logging demo completed\n")


def demo_agent_tracking():
    """Demonstrate agent context tracking"""
    print("🤖 Starting Agent Tracking Demo")
    print("=" * 50)

    logger = get_structured_logger()

    # Register multiple agents
    agents = [
        AgentContext(
            agent_id="orchestrator-001",
            agent_type="orchestrator",
            capabilities=["coordination", "task_management", "monitoring"],
        ),
        AgentContext(
            agent_id="developer-001",
            agent_type="code_generator",
            current_task="AAS-005",
            capabilities=["code_generation", "testing", "documentation"],
        ),
        AgentContext(
            agent_id="analyst-001",
            agent_type="ai_assistant",
            capabilities=["analysis", "planning", "code_review"],
        ),
    ]

    for agent in agents:
        logger.register_agent(agent)
        logger.info(
            f"Agent registered: {agent.agent_id}",
            agent_type=agent.agent_type,
            capabilities=agent.capabilities,
        )

    # Simulate agent activity
    logger.info(
        "Starting collaborative development session",
        session_id="session-001",
        participants=[agent.agent_id for agent in agents],
    )

    # Update agent tasks
    active_agents = logger.get_active_agents()
    if "developer-001" in active_agents:
        active_agents["developer-001"].current_task = "AAS-006"
        logger.info(
            "Developer agent task updated", agent_id="developer-001", new_task="AAS-006"
        )

    # Unregister agents
    for agent in agents:
        logger.unregister_agent(agent.agent_id)

    print("✅ Agent tracking demo completed\n")


def demo_workflow_execution():
    """Demonstrate workflow execution tracing"""
    print("🔄 Starting Workflow Execution Demo")
    print("=" * 50)

    logger = get_structured_logger()

    # Start main workflow
    main_workflow = WorkflowContext(
        workflow_id="feature-development-001",
        workflow_type="feature_development",
        stage=WorkflowStage.INITIALIZATION,
        metadata={
            "feature": "structured_logging",
            "priority": "high",
            "estimated_duration": "2 hours",
        },
    )
    logger.start_workflow(main_workflow)

    # Simulate workflow stages
    stages = [
        (WorkflowStage.PLANNING, "Planning feature implementation"),
        (WorkflowStage.EXECUTION, "Implementing core functionality"),
        (WorkflowStage.COORDINATION, "Coordinating with other agents"),
        (WorkflowStage.COMPLETION, "Finalizing implementation"),
    ]

    for stage, description in stages:
        time.sleep(0.5)  # Simulate work
        logger.update_workflow_stage(main_workflow.workflow_id, stage)
        logger.info(
            description, workflow_id=main_workflow.workflow_id, stage=stage.value
        )

    # End workflow
    logger.end_workflow(main_workflow.workflow_id, success=True)

    # Start nested workflow
    nested_workflow = WorkflowContext(
        workflow_id="testing-001",
        workflow_type="testing",
        stage=WorkflowStage.EXECUTION,
        parent_workflow_id=main_workflow.workflow_id,
        metadata={"test_type": "unit_tests", "coverage_target": "90%"},
    )
    logger.start_workflow(nested_workflow)

    time.sleep(0.3)
    logger.end_workflow(nested_workflow.workflow_id, success=True)

    print("✅ Workflow execution demo completed\n")


def demo_performance_monitoring():
    """Demonstrate performance monitoring capabilities"""
    print("📊 Starting Performance Monitoring Demo")
    print("=" * 50)

    logger = get_structured_logger()

    # Monitor various operations
    operations = [
        ("database_query", 45.2, "ms"),
        ("api_request", 234.7, "ms"),
        ("file_processing", 1234.5, "ms"),
        ("memory_usage", 512, "MB"),
        ("cpu_usage", 67.8, "%"),
    ]

    for operation_name, value, unit in operations:
        logger.log_performance_metric(operation_name, value, unit)

    # Use timing functions
    logger.start_timer("complex_operation")
    time.sleep(0.2)  # Simulate complex operation
    duration = logger.end_timer("complex_operation")

    if duration:
        logger.log_performance_metric("complex_operation_duration", duration, "ms")

    # Log batch performance metrics
    logger.info(
        "Performance batch completed",
        performance_metrics={
            "total_operations": len(operations),
            "avg_response_time": 459.3,
            "success_rate": 98.5,
            "error_count": 2,
        },
    )

    print("✅ Performance monitoring demo completed\n")


def demo_agent_communication():
    """Demonstrate agent communication logging"""
    print("💬 Starting Agent Communication Demo")
    print("=" * 50)

    logger = get_structured_logger()

    # Register agents for communication
    orchestrator = AgentContext(agent_id="orchestrator-001", agent_type="orchestrator")
    developer = AgentContext(agent_id="developer-001", agent_type="code_generator")

    logger.register_agent(orchestrator)
    logger.register_agent(developer)

    # Simulate agent communications
    communications = [
        (
            "orchestrator-001",
            "developer-001",
            "task_assignment",
            {
                "task_id": "AAS-005",
                "task_title": "Implement Structured Logging",
                "priority": "high",
                "deadline": "2024-01-15",
            },
        ),
        (
            "developer-001",
            "orchestrator-001",
            "status_update",
            {
                "task_id": "AAS-005",
                "status": "in_progress",
                "completion_percentage": 75,
                "estimated_completion": "2024-01-14",
            },
        ),
        (
            "orchestrator-001",
            "developer-001",
            "guidance",
            {
                "type": "code_review_suggestion",
                "focus_area": "error_handling",
                "priority": "medium",
            },
        ),
        (
            "developer-001",
            "orchestrator-001",
            "completion",
            {
                "task_id": "AAS-005",
                "status": "completed",
                "deliverables": ["code", "tests", "documentation"],
                "quality_score": 95,
            },
        ),
    ]

    for from_agent, to_agent, comm_type, content in communications:
        logger.log_agent_communication(
            from_agent=from_agent,
            to_agent=to_agent,
            message=str(content),
            communication_type=comm_type,
        )
        time.sleep(0.2)  # Simulate communication delay

    # Log coordination summary
    logger.info(
        "Agent coordination session completed",
        coordination_summary={
            "total_messages": len(communications),
            "agents_involved": 2,
            "duration_seconds": 0.8,
            "tasks_completed": 1,
        },
    )

    print("✅ Agent communication demo completed\n")


def demo_error_handling():
    """Demonstrate error handling and correlation"""
    print("❌ Starting Error Handling Demo")
    print("=" * 50)

    logger = get_structured_logger()

    # Register agent for error simulation
    agent_context = AgentContext(
        agent_id="developer-001", agent_type="code_generator", current_task="AAS-005"
    )
    logger.register_agent(agent_context)

    # Simulate various error scenarios
    error_scenarios = [
        {
            "type": "connection_error",
            "message": "Failed to connect to database",
            "severity": "error",
            "context": {"database": "primary", "timeout": 30},
        },
        {
            "type": "validation_error",
            "message": "Invalid input data received",
            "severity": "warning",
            "context": {"input_field": "email", "value": "invalid-email"},
        },
        {
            "type": "timeout_error",
            "message": "API request timed out",
            "severity": "critical",
            "context": {"endpoint": "/api/v1/tasks", "timeout": 5000},
        },
    ]

    for scenario in error_scenarios:
        try:
            # Simulate different types of errors
            if scenario["type"] == "connection_error":
                raise ConnectionError(scenario["message"])
            elif scenario["type"] == "validation_error":
                raise ValueError(scenario["message"])
            elif scenario["type"] == "timeout_error":
                raise TimeoutError(scenario["message"])

        except Exception as e:
            logger.error(
                scenario["message"],
                error=e,
                agent_id="developer-001",
                task_id="AAS-005",
                error_type=scenario["type"],
                error_context=scenario["context"],
                severity=scenario["severity"],
            )

    # Log error recovery
    logger.info(
        "Error recovery completed",
        agent_id="developer-001",
        recovery_actions=["retry_connection", "validate_input", "increase_timeout"],
        recovery_success=True,
    )

    print("✅ Error handling demo completed\n")


def demo_guild_integration():
    """Demonstrate Guild system integration"""
    print("🏰 Starting Guild Integration Demo")
    print("=" * 50)

    logger = get_structured_logger()
    integration = GuildLoggingIntegration(logger)

    # Simulate Guild check-in
    checkin_result = {
        "agent_id": "demo-agent-001",
        "agent_status": "available",
        "current_task": None,
        "available_tasks": [
            {"task_id": "AAS-005", "title": "Implement Structured Logging"},
            {"task_id": "AAS-006", "title": "Add Health Check Endpoints"},
            {"task_id": "AAS-007", "title": "Implement RAG Pipeline"},
        ],
        "guild_message": "Welcome to the Guild! 3 tasks available.",
        "completed_tasks": 12,
        "total_tasks": 50,
    }

    integration.log_agent_checkin("demo-agent-001", checkin_result)

    # Simulate task assignment and completion cycle
    tasks = [
        ("AAS-005", "Implement Structured Logging"),
        ("AAS-006", "Add Health Check Endpoints"),
    ]

    for task_id, task_title in tasks:
        # Task assignment
        integration.log_task_assignment(
            "demo-agent-001",
            task_id,
            task_title,
            True,
            f"Task {task_id} assigned successfully",
        )

        time.sleep(0.3)  # Simulate work

        # Task completion
        integration.log_task_completion(
            "demo-agent-001",
            task_id,
            task_title,
            True,
            f"Task {task_id} completed successfully",
        )

    # Simulate Guild status report
    guild_status = {
        "task_counts": {
            "completed": 14,
            "assigned": 1,
            "available": 35,
            "blocked": 0,
            "total": 50,
        },
        "agent_counts": {"active": 3, "available": 2, "total": 5},
        "progress_percent": 28.0,
        "active_assignments": [
            {
                "agent_id": "demo-agent-001",
                "task_id": "AAS-007",
                "task_title": "Implement RAG Pipeline",
            }
        ],
    }

    integration.log_guild_status(guild_status)

    print("✅ Guild integration demo completed\n")


def demo_system_events():
    """Demonstrate system event logging"""
    print("⚙️ Starting System Events Demo")
    print("=" * 50)

    logger = get_structured_logger()

    # Log various system events
    system_events = [
        {
            "event_type": "system_startup",
            "event_data": {
                "startup_time": "2024-01-15T10:00:00Z",
                "version": "1.0.0",
                "components": ["guild", "structured_logging", "orchestrator"],
                "startup_duration_ms": 2340,
            },
        },
        {
            "event_type": "configuration_change",
            "event_data": {
                "changed_setting": "log_level",
                "old_value": "INFO",
                "new_value": "DEBUG",
                "changed_by": "admin",
                "timestamp": "2024-01-15T10:05:00Z",
            },
        },
        {
            "event_type": "resource_allocation",
            "event_data": {
                "resource_type": "memory",
                "allocated_mb": 1024,
                "requested_by": "orchestrator-001",
                "purpose": "workflow_execution",
            },
        },
        {
            "event_type": "security_event",
            "event_data": {
                "event": "authentication_success",
                "user": "demo-agent-001",
                "timestamp": "2024-01-15T10:10:00Z",
                "ip_address": "192.168.1.100",
            },
        },
    ]

    for event in system_events:
        logger.log_system_event(event["event_type"], event["event_data"])
        time.sleep(0.2)

    print("✅ System events demo completed\n")


def main():
    """Run all demos"""
    if not DEMO_AVAILABLE:
        print("❌ Structured logging demo not available. Please check implementation.")
        return

    print("🎯 Structured Logging System - Comprehensive Demo")
    print("=" * 60)
    print("This demo showcases the complete structured logging system")
    print("implemented for AAS multi-agent workflows.\n")

    # Ensure logs directory exists
    Path("logs").mkdir(exist_ok=True)

    try:
        # Run all demos
        demo_basic_logging()
        demo_agent_tracking()
        demo_workflow_execution()
        demo_performance_monitoring()
        demo_agent_communication()
        demo_error_handling()
        demo_guild_integration()
        demo_system_events()

        print("🎉 All demos completed successfully!")
        print("\n📁 Check the 'logs/' directory for generated log files:")
        print("   - logs/demo_basic.log - Basic logging examples")
        print("   - logs/aas_structured.log - Comprehensive system logs")

        print("\n🔍 Key Features Demonstrated:")
        print("   ✅ JSON-structured logging with rich context")
        print("   ✅ Agent lifecycle tracking and context management")
        print("   ✅ Workflow execution tracing and stage monitoring")
        print("   ✅ Performance metrics collection and timing")
        print("   ✅ Agent communication logging")
        print("   ✅ Error handling with correlation and context")
        print("   ✅ Guild system integration")
        print("   ✅ System event tracking")

        print("\n🚀 Ready for production use in AAS multi-agent workflows!")

    except Exception as e:
        print(f"❌ Demo failed with error: {e}")
        import traceback

        traceback.print_exc()


if __name__ == "__main__":
    main()
