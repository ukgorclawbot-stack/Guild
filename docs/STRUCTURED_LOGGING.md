# Structured Logging System for Multi-Agent Workflows

## Overview

This comprehensive structured logging system is specifically designed for the AaroneousAutomationSuite (AAS) project to enable debugging and monitoring of complex multi-agent workflows. It provides JSON-structured logs with rich context tracking, making it easy to analyze agent behavior, workflow execution, and system performance.

## Features

### 🔍 **Rich Context Tracking**
- **Agent Context**: Track agent lifecycle, capabilities, current tasks, and sessions
- **Workflow Context**: Monitor workflow stages, dependencies, and execution flow
- **Correlation IDs**: Link related log entries across agents and workflows

### 📊 **Performance Monitoring**
- **Timing Functions**: Built-in timers for performance measurement
- **Metrics Collection**: Log custom performance metrics with units
- **Resource Usage**: Track memory, CPU, and other system resources

### 💬 **Communication Logging**
- **Agent Communication**: Track messages between agents
- **Message Types**: Categorize communications (tasks, status, errors)
- **Content Logging**: Optionally log communication content

### 🔄 **Workflow Tracing**
- **Stage Tracking**: Monitor workflow progression through stages
- **Nested Workflows**: Support for parent-child workflow relationships
- **Dependency Resolution**: Track task dependency chains

### 🏰 **Guild Integration**
- **Automatic Logging**: Automatically log Guild events (check-ins, assignments, completions)
- **Enhanced Context**: Enrich Guild logs with structured context
- **Error Correlation**: Link errors to specific agents and tasks

### 🛠️ **Flexible Configuration**
- **Environment-Specific**: Different configs for dev, prod, testing
- **JSON Format**: Structured output for easy parsing
- **Rotation & Retention**: Automatic log file management
- **Filtering & Sampling**: Control log volume and content

## Quick Start

### Basic Usage

```python
from core.structured_logging import StructuredLogger, AgentContext, WorkflowContext, WorkflowStage

# Initialize logger
logger = StructuredLogger(
    log_file="logs/aas_structured.log",
    enable_console=True,
    json_format=True
)

# Register an agent
agent_context = AgentContext(
    agent_id="my-agent-001",
    agent_type="orchestrator",
    capabilities=["coordination", "task_management"]
)
logger.register_agent(agent_context)

# Start a workflow
workflow_context = WorkflowContext(
    workflow_id="my-workflow-001",
    workflow_type="feature_development",
    stage=WorkflowStage.EXECUTION
)
logger.start_workflow(workflow_context)

# Log events
logger.info("Starting task execution", agent_id="my-agent-001")
logger.log_performance_metric("task_duration", 150.5, "ms")
logger.log_agent_communication("my-agent-001", "guild-system", "Task completed")

# End workflow
logger.end_workflow("my-workflow-001", success=True)
```

### Guild Integration

```python
from core.guild_logging_integration import GuildLoggingIntegration

# Initialize integration
integration = GuildLoggingIntegration()

# Log Guild check-in
integration.log_agent_checkin("my-agent-001", checkin_result)

# Log task assignment
integration.log_task_assignment("my-agent-001", "AAS-005", "Implement Logging", True, "Assigned")

# Log task completion
integration.log_task_completion("my-agent-001", "AAS-005", "Implement Logging", True, "Completed")
```

### Configuration

```python
from core.structured_logging_config import get_development_config, get_production_config

# Development configuration
config = get_development_config()
logger = StructuredLogger(
    log_file=config.log_file,
    enable_console=config.enable_console,
    json_format=config.json_format
)

# Production configuration
config = get_production_config()
logger = StructuredLogger(
    log_file=config.log_file,
    enable_console=config.enable_console,
    json_format=config.json_format
)
```

## Configuration Options

### Environment-Specific Configurations

#### Development
- **Log Level**: DEBUG
- **Console Output**: Enabled
- **JSON Format**: Enabled
- **Rotation**: 5 MB
- **Retention**: 3 days
- **Performance Tracking**: Enabled

#### Production
- **Log Level**: INFO
- **Console Output**: Disabled
- **JSON Format**: Enabled
- **Rotation**: 100 MB
- **Retention**: 30 days
- **Communication Logging**: Disabled (reduced noise)

#### Testing
- **Log Level**: DEBUG
- **Console Output**: Enabled
- **JSON Format**: Disabled (more readable)
- **Rotation**: 1 MB
- **Retention**: 1 day
- **Performance Tracking**: Disabled (reduced overhead)

### Configuration File Support

Create `config/logging.yaml`:

```yaml
log_file: "logs/aas_production.log"
log_level: "INFO"
json_format: true
enable_console: false
rotation: "100 MB"
retention: "30 days"
enable_performance_tracking: true
enable_agent_tracking: true
enable_workflow_tracking: true
sanitize_sensitive_data: true
global_fields:
  environment: "production"
  service: "aas"
  version: "1.0.0"
```

## Log Structure

### JSON Schema

```json
{
  "timestamp": "2024-01-15T10:30:45.123Z",
  "level": "INFO",
  "message": "Agent communication: agent-001 -> agent-002",
  "agent_context": {
    "agent_id": "agent-001",
    "agent_type": "orchestrator",
    "current_task": "AAS-005",
    "workflow_id": "workflow-001",
    "capabilities": ["coordination", "task_management"]
  },
  "workflow_context": {
    "workflow_id": "workflow-001",
    "workflow_type": "feature_development",
    "stage": "execution",
    "parent_workflow_id": null,
    "metadata": {"feature": "structured_logging"}
  },
  "correlation_id": "uuid-v4",
  "trace_id": "trace-uuid",
  "span_id": "span-uuid",
  "duration_ms": 150.5,
  "error_details": null,
  "performance_metrics": null,
  "custom_fields": {
    "custom_field": "custom_value"
  }
}
```

### Log Levels

- **DEBUG**: Detailed debugging information
- **INFO**: General informational messages
- **WARNING**: Warning conditions that don't prevent execution
- **ERROR**: Error conditions that prevent task completion
- **CRITICAL**: Critical system failures

### Workflow Stages

- **INITIALIZATION**: Workflow setup and configuration
- **PLANNING**: Task planning and dependency resolution
- **EXECUTION**: Active task execution
- **COORDINATION**: Multi-agent coordination activities
- **COMMUNICATION**: Agent communication events
- **COMPLETION**: Workflow completion and cleanup
- **ERROR**: Error handling and recovery

## Performance Considerations

### Logging Performance
- **High Throughput**: Designed for 1000+ logs/second
- **Low Overhead**: Minimal performance impact on agent execution
- **Asynchronous**: Non-blocking log writes where supported
- **Sampling**: Optional sampling to reduce log volume

### Memory Usage
- **Context Management**: Efficient in-memory context tracking
- **Automatic Cleanup**: Contexts removed when agents/workflows end
- **Configurable Limits**: Optional limits on active contexts

### File Management
- **Log Rotation**: Automatic rotation based on size
- **Compression**: Optional gzip compression for old logs
- **Retention**: Automatic cleanup of old log files
- **Monitoring**: Built-in log file size monitoring

## Integration Examples

### With Guild System

```python
# Enhanced Guild check-in with structured logging
from core.guild_logging_integration import guild_check_in_with_logging

result = guild_check_in_with_logging("my-agent-001")
# Automatically logs check-in with rich context
```

### With Existing Code

```python
# Add structured logging to existing agent
class MyAgent:
    def __init__(self, agent_id):
        self.agent_id = agent_id
        self.logger = get_structured_logger()
        
        # Register agent context
        agent_context = AgentContext(
            agent_id=agent_id,
            agent_type="my_agent_type",
            capabilities=["my_capabilities"]
        )
        self.logger.register_agent(agent_context)
    
    def execute_task(self, task_id, task_title):
        # Log task assignment
        self.logger.log_task_assignment(self.agent_id, task_id, task_title)
        
        # Start timing
        self.logger.start_timer(f"task_{task_id}")
        
        try:
            # Execute task...
            result = self._do_work(task_id)
            
            # End timing
            duration = self.logger.end_timer(f"task_{task_id}")
            
            # Log completion
            self.logger.log_task_completion(
                self.agent_id, task_id, task_title, 
                success=True, duration_ms=duration
            )
            
            return result
            
        except Exception as e:
            # Log error with context
            self.logger.error(
                f"Task failed: {task_id}",
                error=e,
                agent_id=self.agent_id,
                task_id=task_id
            )
            raise
```

## Analysis and Monitoring

### Log Analysis Tools

```bash
# Find all errors for a specific agent
grep '"agent_id":"my-agent-001"' logs/aas_structured.log | grep '"level":"ERROR"'

# Analyze workflow execution times
jq 'select(.event_type=="workflow_completion") | {workflow_id, duration_ms}' logs/aas_structured.log

# Get performance metrics summary
jq 'select(.event_type=="performance_metric") | .performance_metrics' logs/aas_structured.log | jq -s 'group_by(.metric_name) | map({metric_name: .[0].metric_name, avg: (map(.metric_value) | add / length)})'
```

### Monitoring Dashboards

The structured JSON format is compatible with:
- **Elasticsearch + Kibana**: Log aggregation and visualization
- **Grafana + Loki**: Metrics and log analysis
- **Datadog**: APM and log management
- **CloudWatch**: AWS log analysis
- **Splunk**: Enterprise log analysis

## Troubleshooting

### Common Issues

#### Logs Not Appearing
```python
# Ensure logger is properly initialized
logger = get_structured_logger()
if not logger:
    print("Logger not initialized")
```

#### Missing Context
```python
# Ensure agents are registered before logging
logger.register_agent(agent_context)
logger.info("This will have agent context", agent_id="my-agent")
```

#### Performance Issues
```python
# Use appropriate log levels in production
config = get_production_config()  # Disables debug logs

# Enable sampling for high-volume scenarios
config.enable_sampling = True
config.sampling_rate = 0.1  # Log 10% of messages
```

### Debug Mode

```python
# Enable debug logging with maximum detail
logger = StructuredLogger(
    log_file="logs/debug.log",
    log_level="DEBUG",
    enable_console=True,
    json_format=True
)
```

## API Reference

### Core Classes

#### `StructuredLogger`
Main logging class with all logging methods.

#### `AgentContext`
Data class representing agent context information.

#### `WorkflowContext`
Data class representing workflow context information.

#### `LogEntry`
Data class representing a structured log entry.

### Key Methods

#### Logging Methods
- `info(message, **kwargs)`: Log info message
- `debug(message, **kwargs)`: Log debug message
- `warning(message, **kwargs)`: Log warning message
- `error(message, error=None, **kwargs)`: Log error with optional exception
- `critical(message, error=None, **kwargs)`: Log critical message

#### Context Management
- `register_agent(agent_context)`: Register agent for context tracking
- `unregister_agent(agent_id)`: Unregister agent
- `start_workflow(workflow_context)`: Start workflow tracking
- `update_workflow_stage(workflow_id, stage)`: Update workflow stage
- `end_workflow(workflow_id, success=True)`: End workflow

#### Performance Monitoring
- `start_timer(timer_name)`: Start performance timer
- `end_timer(timer_name)`: End timer and return duration
- `log_performance_metric(name, value, unit)`: Log performance metric

#### Specialized Logging
- `log_agent_communication(from, to, message, type)`: Log agent communication
- `log_task_assignment(agent, task_id, title)`: Log task assignment
- `log_task_completion(agent, task_id, title, success)`: Log task completion
- `log_system_event(event_type, event_data)`: Log system event

## Contributing

When extending the structured logging system:

1. **Maintain JSON Schema**: Ensure new fields follow the established schema
2. **Performance Testing**: Test with high-volume logging scenarios
3. **Backward Compatibility**: Don't break existing log formats
4. **Documentation**: Update this documentation for new features

## License

This structured logging system is part of the AaroneousAutomationSuite project and follows the same license terms.