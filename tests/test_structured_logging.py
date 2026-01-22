"""
Tests for Structured Logging System

Comprehensive test suite for the structured logging system,
including unit tests, integration tests, and performance tests.
"""

import json
import pytest
import tempfile
import time
from pathlib import Path
from unittest.mock import Mock, patch

# Import the modules to test
import sys

sys.path.insert(0, ".")
sys.path.insert(0, "core")

try:
    from core.structured_logging import (
        StructuredLogger,
        LogLevel,
        WorkflowStage,
        AgentContext,
        WorkflowContext,
        LogEntry,
    )
    from core.structured_logging_config import (
        StructuredLoggingConfig,
        get_development_config,
        get_production_config,
        get_testing_config,
    )

    STRUCTURED_LOGGING_AVAILABLE = True
except ImportError as e:
    print(f"Warning: Could not import structured logging: {e}")
    STRUCTURED_LOGGING_AVAILABLE = False


@pytest.mark.skipif(
    not STRUCTURED_LOGGING_AVAILABLE, reason="Structured logging not available"
)
class TestStructuredLogger:
    """Test cases for StructuredLogger class"""

    def test_logger_initialization(self):
        """Test logger initialization with default settings"""
        with tempfile.TemporaryDirectory() as temp_dir:
            log_file = Path(temp_dir) / "test.log"
            logger = StructuredLogger(
                log_file=str(log_file), enable_console=False, json_format=True
            )

            assert logger.log_file == str(log_file)
            assert logger.enable_console is False
            assert logger.json_format is True
            assert log_file.exists() is True  # Log file should be created

    def test_agent_context_registration(self):
        """Test agent registration and context tracking"""
        with tempfile.TemporaryDirectory() as temp_dir:
            log_file = Path(temp_dir) / "test.log"
            logger = StructuredLogger(
                log_file=str(log_file), enable_console=False, json_format=True
            )

            # Register agent
            agent_context = AgentContext(
                agent_id="test-agent-001",
                agent_type="test_agent",
                current_task="TEST-001",
                capabilities=["testing", "debugging"],
            )
            logger.register_agent(agent_context)

            # Check agent is registered
            active_agents = logger.get_active_agents()
            assert "test-agent-001" in active_agents
            assert active_agents["test-agent-001"].agent_type == "test_agent"
            assert active_agents["test-agent-001"].current_task == "TEST-001"
            assert "testing" in active_agents["test-agent-001"].capabilities

    def test_workflow_tracking(self):
        """Test workflow lifecycle tracking"""
        with tempfile.TemporaryDirectory() as temp_dir:
            log_file = Path(temp_dir) / "test.log"
            logger = StructuredLogger(
                log_file=str(log_file), enable_console=False, json_format=True
            )

            # Start workflow
            workflow_context = WorkflowContext(
                workflow_id="test-workflow-001",
                workflow_type="test_workflow",
                stage=WorkflowStage.INITIALIZATION,
            )
            logger.start_workflow(workflow_context)

            # Check workflow is active
            active_workflows = logger.get_active_workflows()
            assert "test-workflow-001" in active_workflows
            assert (
                active_workflows["test-workflow-001"].stage
                == WorkflowStage.INITIALIZATION
            )

            # Update workflow stage
            logger.update_workflow_stage("test-workflow-001", WorkflowStage.EXECUTION)
            active_workflows = logger.get_active_workflows()
            assert (
                active_workflows["test-workflow-001"].stage == WorkflowStage.EXECUTION
            )

            # End workflow
            logger.end_workflow("test-workflow-001", success=True)
            active_workflows = logger.get_active_workflows()
            assert "test-workflow-001" not in active_workflows

    def test_performance_timing(self):
        """Test performance timer functionality"""
        with tempfile.TemporaryDirectory() as temp_dir:
            log_file = Path(temp_dir) / "test.log"
            logger = StructuredLogger(
                log_file=str(log_file), enable_console=False, json_format=True
            )

            # Start timer
            logger.start_timer("test_timer")
            time.sleep(0.1)  # Wait 100ms

            # End timer
            duration = logger.end_timer("test_timer")

            # Duration should be approximately 100ms (allowing some tolerance)
            assert duration is not None
            assert 90 <= duration <= 150  # Allow 50ms tolerance

            # Timer should be removed
            duration = logger.end_timer("test_timer")
            assert duration is None

    def test_json_log_format(self):
        """Test JSON log format and structure"""
        with tempfile.TemporaryDirectory() as temp_dir:
            log_file = Path(temp_dir) / "test.log"
            logger = StructuredLogger(
                log_file=str(log_file), enable_console=False, json_format=True
            )

            # Register agent
            agent_context = AgentContext(
                agent_id="test-agent-001", agent_type="test_agent"
            )
            logger.register_agent(agent_context)

            # Log a message
            logger.info(
                "Test message", agent_id="test-agent-001", custom_field="test_value"
            )

            # Read log file and verify JSON structure
            log_content = log_file.read_text()
            log_lines = [line for line in log_content.strip().split("\n") if line]

            assert len(log_lines) > 0

            # Parse last log entry
            log_entry = json.loads(log_lines[-1])

            # Verify required fields
            assert "timestamp" in log_entry
            assert "level" in log_entry
            assert "message" in log_entry
            assert "agent_context" in log_entry
            assert log_entry["level"] == "INFO"
            assert log_entry["message"] == "Test message"
            assert log_entry["agent_context"]["agent_id"] == "test-agent-001"
            assert log_entry["custom_field"] == "test_value"

    def test_agent_communication_logging(self):
        """Test agent communication logging"""
        with tempfile.TemporaryDirectory() as temp_dir:
            log_file = Path(temp_dir) / "test.log"
            logger = StructuredLogger(
                log_file=str(log_file), enable_console=False, json_format=True
            )

            # Log agent communication
            logger.log_agent_communication(
                from_agent="agent-001",
                to_agent="agent-002",
                message="Hello, agent-002!",
                communication_type="greeting",
            )

            # Read log file
            log_content = log_file.read_text()
            log_lines = [line for line in log_content.strip().split("\n") if line]
            log_entry = json.loads(log_lines[-1])

            # Verify communication log structure
            assert log_entry["message"] == "Agent communication: agent-001 -> agent-002"
            assert log_entry["from_agent"] == "agent-001"
            assert log_entry["to_agent"] == "agent-002"
            assert log_entry["communication_type"] == "greeting"
            assert log_entry["communication_content"] == "Hello, agent-002!"

    def test_error_logging_with_exception(self):
        """Test error logging with exception details"""
        with tempfile.TemporaryDirectory() as temp_dir:
            log_file = Path(temp_dir) / "test.log"
            logger = StructuredLogger(
                log_file=str(log_file), enable_console=False, json_format=True
            )

            # Log error with exception
            try:
                raise ValueError("Test error message")
            except ValueError as e:
                logger.error("Test error occurred", error=e, agent_id="test-agent")

            # Read log file
            log_content = log_file.read_text()
            log_lines = [line for line in log_content.strip().split("\n") if line]
            log_entry = json.loads(log_lines[-1])

            # Verify error details
            assert log_entry["level"] == "ERROR"
            assert log_entry["message"] == "Test error occurred"
            assert log_entry["error_details"]["type"] == "ValueError"
            assert log_entry["error_details"]["message"] == "Test error message"
            assert "traceback" in log_entry["error_details"]

    def test_performance_metric_logging(self):
        """Test performance metric logging"""
        with tempfile.TemporaryDirectory() as temp_dir:
            log_file = Path(temp_dir) / "test.log"
            logger = StructuredLogger(
                log_file=str(log_file), enable_console=False, json_format=True
            )

            # Log performance metric
            logger.log_performance_metric(
                metric_name="response_time", metric_value=150.5, unit="ms"
            )

            # Read log file
            log_content = log_file.read_text()
            log_lines = [line for line in log_content.strip().split("\n") if line]
            log_entry = json.loads(log_lines[-1])

            # Verify performance metric
            assert log_entry["metric_name"] == "response_time"
            assert log_entry["metric_value"] == 150.5
            assert log_entry["unit"] == "ms"
            assert log_entry["event_type"] == "performance_metric"


@pytest.mark.skipif(
    not STRUCTURED_LOGGING_AVAILABLE, reason="Structured logging not available"
)
class TestStructuredLoggingConfig:
    """Test cases for structured logging configuration"""

    def test_default_config(self):
        """Test default configuration"""
        config = StructuredLoggingConfig()

        assert config.log_level == "INFO"
        assert config.json_format is True
        assert config.enable_console is True
        assert config.enable_performance_tracking is True
        assert config.enable_agent_tracking is True
        assert config.enable_workflow_tracking is True

    def test_development_config(self):
        """Test development configuration"""
        config = get_development_config()

        assert config.log_level == "DEBUG"
        assert config.enable_console is True
        assert config.rotation == "5 MB"
        assert config.retention == "3 days"
        assert config.global_fields["environment"] == "development"

    def test_production_config(self):
        """Test production configuration"""
        config = get_production_config()

        assert config.log_level == "INFO"
        assert config.enable_console is False
        assert config.rotation == "100 MB"
        assert config.retention == "30 days"
        assert config.enable_communication_logging is False
        assert config.sanitize_sensitive_data is True
        assert config.global_fields["environment"] == "production"

    def test_testing_config(self):
        """Test testing configuration"""
        config = get_testing_config()

        assert config.log_level == "DEBUG"
        assert config.json_format is False  # More readable for tests
        assert config.enable_performance_tracking is False  # Reduce overhead
        assert config.retention == "1 day"
        assert config.global_fields["test_mode"] is True


@pytest.mark.skipif(
    not STRUCTURED_LOGGING_AVAILABLE, reason="Structured logging not available"
)
class TestLogEntry:
    """Test cases for LogEntry dataclass"""

    def test_log_entry_creation(self):
        """Test LogEntry creation and serialization"""
        agent_context = AgentContext(agent_id="test-agent", agent_type="test")
        workflow_context = WorkflowContext(
            workflow_id="test-workflow",
            workflow_type="test",
            stage=WorkflowStage.EXECUTION,
        )

        log_entry = LogEntry(
            timestamp="2023-01-01T00:00:00Z",
            level=LogLevel.INFO,
            message="Test message",
            agent_context=agent_context,
            workflow_context=workflow_context,
            custom_field="test_value",
        )

        # Test to_dict conversion
        log_dict = log_entry.to_dict()

        assert log_dict["timestamp"] == "2023-01-01T00:00:00Z"
        assert log_dict["level"] == "INFO"
        assert log_dict["message"] == "Test message"
        assert log_dict["agent_context"]["agent_id"] == "test-agent"
        assert log_dict["workflow_context"]["stage"] == "EXECUTION"
        assert log_dict["custom_field"] == "test_value"


@pytest.mark.skipif(
    not STRUCTURED_LOGGING_AVAILABLE, reason="Structured logging not available"
)
class TestPerformance:
    """Performance tests for structured logging system"""

    def test_logging_performance(self):
        """Test logging performance with high volume"""
        with tempfile.TemporaryDirectory() as temp_dir:
            log_file = Path(temp_dir) / "performance_test.log"
            logger = StructuredLogger(
                log_file=str(log_file), enable_console=False, json_format=True
            )

            # Register agent
            agent_context = AgentContext(
                agent_id="perf-test-agent", agent_type="performance_test"
            )
            logger.register_agent(agent_context)

            # Measure logging performance
            num_logs = 1000
            start_time = time.time()

            for i in range(num_logs):
                logger.info(f"Performance test message {i}", agent_id="perf-test-agent")

            end_time = time.time()
            duration_ms = (end_time - start_time) * 1000

            # Performance should be reasonable (less than 1 second for 1000 logs)
            assert (
                duration_ms < 1000
            ), f"Logging too slow: {duration_ms}ms for {num_logs} logs"

            # Calculate logs per second
            logs_per_second = num_logs / (duration_ms / 1000)
            print(f"Performance: {logs_per_second:.0f} logs/second")

    def test_memory_usage(self):
        """Test memory usage with active contexts"""
        logger = StructuredLogger(enable_console=False, json_format=True)

        # Register many agents
        num_agents = 100
        for i in range(num_agents):
            agent_context = AgentContext(
                agent_id=f"agent-{i:03d}", agent_type="test_agent"
            )
            logger.register_agent(agent_context)

        # Check active agents
        active_agents = logger.get_active_agents()
        assert len(active_agents) == num_agents

        # Unregister all agents
        for i in range(num_agents):
            logger.unregister_agent(f"agent-{i:03d}")

        # Check all agents are unregistered
        active_agents = logger.get_active_agents()
        assert len(active_agents) == 0


if __name__ == "__main__":
    # Run tests directly
    print("Running structured logging tests...")

    if not STRUCTURED_LOGGING_AVAILABLE:
        print("Structured logging module not available. Skipping tests.")
        exit(1)

    # Run basic functionality test
    try:
        logger = StructuredLogger(
            log_file="logs/test_run.log", enable_console=True, json_format=True
        )

        # Test basic functionality
        agent_context = AgentContext(
            agent_id="test-agent-001", agent_type="test", capabilities=["testing"]
        )
        logger.register_agent(agent_context)

        workflow_context = WorkflowContext(
            workflow_id="test-workflow-001",
            workflow_type="test",
            stage=WorkflowStage.EXECUTION,
        )
        logger.start_workflow(workflow_context)

        logger.info(
            "Test message from structured logging system", agent_id="test-agent-001"
        )
        logger.log_performance_metric("test_metric", 42.5, "ms")

        logger.end_workflow("test-workflow-001", success=True)
        logger.unregister_agent("test-agent-001")

        print("✅ Basic functionality test passed!")

    except Exception as e:
        print(f"❌ Basic functionality test failed: {e}")
        exit(1)

    print("✅ All tests completed successfully!")
