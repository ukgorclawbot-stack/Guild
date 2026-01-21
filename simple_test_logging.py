#!/usr/bin/env python3
"""
Simple test for structured logging system
"""

import json
import sys
from pathlib import Path

# Add project root to Python path
sys.path.insert(0, ".")


def test_basic_functionality():
    """Test basic structured logging functionality"""
    print("Testing basic structured logging functionality...")

    try:
        # Test import
        from core.structured_logging import (
            StructuredLogger,
            AgentContext,
            WorkflowContext,
            WorkflowStage,
        )

        print("Import successful")

        # Test logger creation
        logger = StructuredLogger(
            log_file="logs/simple_test.log", enable_console=True, json_format=True
        )
        print("Logger creation successful")

        # Test agent registration
        agent_context = AgentContext(
            agent_id="test-agent-001",
            agent_type="test_agent",
            capabilities=["testing", "debugging"],
        )
        logger.register_agent(agent_context)
        print("Agent registration successful")

        # Test workflow tracking
        workflow_context = WorkflowContext(
            workflow_id="test-workflow-001",
            workflow_type="test_workflow",
            stage=WorkflowStage.EXECUTION,
        )
        logger.start_workflow(workflow_context)
        print("Workflow start successful")

        # Test basic logging
        logger.info(
            "Test message from structured logging",
            agent_id="test-agent-001",
            test_field="test_value",
        )
        print("Basic logging successful")

        # Test performance metric
        logger.log_performance_metric("test_metric", 42.5, "ms")
        print("Performance metric logging successful")

        # Test workflow end
        logger.end_workflow("test-workflow-001", success=True)
        print("Workflow end successful")

        # Test agent unregistration
        logger.unregister_agent("test-agent-001")
        print("Agent unregistration successful")

        # Check log file
        log_file = Path("logs/simple_test.log")
        if log_file.exists():
            content = log_file.read_text()
            lines = [line.strip() for line in content.split("\n") if line.strip()]

            print(f"Log file created with {len(lines)} entries")

            # Parse and validate JSON structure
            for i, line in enumerate(
                lines[-3:], len(lines) - 2
            ):  # Check last 3 entries
                try:
                    entry = json.loads(line)
                    required_fields = ["timestamp", "level", "message"]
                    for field in required_fields:
                        if field not in entry:
                            print(f"❌ Missing field {field} in log entry {i}")
                            return False
                    print(f"Log entry {i} has valid JSON structure")
                except json.JSONDecodeError as e:
                    print(f"Invalid JSON in log entry {i}: {e}")
                    return False

        else:
            print("Log file not created")
            return False

        print("All basic functionality tests passed!")
        return True

    except Exception as e:
        print(f"Test failed: {e}")
        import traceback

        traceback.print_exc()
        return False


def test_guild_integration():
    """Test Guild integration functionality"""
    print("\nTesting Guild integration...")

    try:
        from core.guild_logging_integration import GuildLoggingIntegration

        print("Guild integration import successful")

        # Test integration creation
        integration = GuildLoggingIntegration()
        print("Guild integration creation successful")

        # Test agent check-in logging
        checkin_result = {
            "agent_id": "test-agent-001",
            "agent_status": "available",
            "current_task": None,
            "available_tasks": [{"task_id": "TEST-001", "title": "Test Task"}],
            "guild_message": "Welcome to the Guild!",
        }

        integration.log_agent_checkin("test-agent-001", checkin_result)
        print("Agent check-in logging successful")

        # Test task assignment logging
        integration.log_task_assignment(
            "test-agent-001",
            "TEST-001",
            "Test Task",
            True,
            "Task assigned successfully",
        )
        print("Task assignment logging successful")

        print("Guild integration tests passed!")
        return True

    except Exception as e:
        print(f"Guild integration test failed: {e}")
        import traceback

        traceback.print_exc()
        return False


def main():
    """Run all tests"""
    print("Structured Logging System - Simple Test Suite")
    print("=" * 60)

    # Ensure logs directory exists
    Path("logs").mkdir(exist_ok=True)

    # Run tests
    basic_success = test_basic_functionality()
    guild_success = test_guild_integration()

    if basic_success and guild_success:
        print("\nAll tests passed successfully!")
        print("\nCheck 'logs/simple_test.log' for example output")
        print("\nStructured logging system is ready for production use!")
    else:
        print("\n❌ Some tests failed. Please check the implementation.")
        return 1

    return 0


if __name__ == "__main__":
    exit(main())
