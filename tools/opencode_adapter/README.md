# OpenCode Adapter for AaroneousAutomationSuite

This adapter integrates the OpenCode agent as a background tool in AAS, with contract validation, agent selection, **multi-window orchestration**, and **labor retry mechanisms**.


## Quick Start

### Basic Usage

```sh
python tools/opencode_adapter/opencode_adapter.py <contract_json_path> [options]
```

### Multi-Window Mode with Retry

```sh
python tools/opencode_adapter/opencode_adapter.py multi_window_contract.json --retry --max-retries 5 --log task.log
```

### Task Recovery

```sh
python tools/opencode_adapter/opencode_adapter.py --recover task-id-123 --log recovery.log
```

## Usage

1. Place a contract JSON file in the workspace.
2. Run the adapter:
   ```sh
   python tools/opencode_adapter/opencode_adapter.py <contract_json_path> [options]
   ```

### Command-Line Options

**Basic Options:**
- `--dry-run` - Validate contract only, does not invoke any agent
- `--log <logfile>` - Log agent results and errors to file
- `--notify <method>` - Send notifications (console, email, discord, slack)
- `--chain <agent1> <agent2> ...` - Chain agents sequentially
- `--generate-template <schema> <output>` - Generate contract template
- `--status <port>` - Start HTTP status endpoint

**Retry Options (NEW):**
- `--retry` - Enable retry mechanism for failed tasks
- `--max-retries <N>` - Maximum retry attempts (default: 3)
- `--retry-delay <seconds>` - Initial retry delay (default: 1.0)
- `--retry-backoff <multiplier>` - Exponential backoff (default: 2.0)
- `--recover <task_id>` - Recover a failed task from saved state

## Features

### Core Features
- Validates contracts against schemas before invocation
- Prioritized agent/model selection and automatic fallback
- Improved error handling and logging
- Extensible for future agent/tool integrations
- Metrics collection: run time, success/failure rates, agent usage
- Notification hooks: email, Discord, Slack for agent run results
- Agent chaining: output of one agent feeds into another
- Rollback mechanism: restores contract state on failed runs
- Contract templates: quick generation from schemas
- CI/CD integration: automated contract validation and agent testing
- Plugin system: easily add new agents/tools
- Status endpoint: HTTP health checks and monitoring
- Agent benchmarking: selects fastest/stablest agent
- Contract response mapping: agent output to AAS contracts
- Multi-version schema validation
- Contract transformation hooks: pre/post-processing
- Contract signing and verification for security

### NEW: Multi-Window Orchestration

Spawn multiple editor windows for parallel task execution:

- **Parallel Execution**: Run tasks across multiple editor instances simultaneously
- **Window Management**: Position and size windows programmatically
- **Session Persistence**: Save and restore multi-window sessions
- **Inter-Window Coordination**: Share state between windows via contracts
- **Platform Support**: Windows (full), Linux/Mac (basic)

**Example Contract:**

```json
{
  "schemaName": "MultiWindowOrchestration",
  "schemaVersion": "1.0.0",
  "session_id": "refactor-session",
  "windows": [
    {
      "window_id": "window-1",
      "editor_path": "code",
      "workspace_path": "./workspace1",
      "position": [0, 0],
      "size": [960, 1080],
      "extensions": ["github.copilot"]
    },
    {
      "window_id": "window-2",
      "editor_path": "code",
      "workspace_path": "./workspace2",
      "position": [960, 0],
      "size": [960, 1080],
      "extensions": ["github.copilot"]
    }
  ],
  "mode": "parallel",
  "retry_policy": {
    "max_retries": 3,
    "backoff_multiplier": 2.0
  }
}
```

**Execution Modes:**
- `parallel` - All windows spawn at once (default)
- `sequential` - Windows spawn one after another
- `race` - First window to complete wins

### NEW: Labor Retry Mechanism

Automatic retry with exponential backoff for failed tasks:

- **Exponential Backoff**: Configurable delay multiplier (default: 2.0x)
- **Jitter**: Random variance to prevent thundering herd
- **State Persistence**: Tasks can be recovered after crashes
- **Max Delay Cap**: Prevents runaway backoff (default: 60s)
- **Metrics Tracking**: Retry success/failure statistics

**Retry Policy Example:**

```python
from opencode_adapter import with_retry

@with_retry(max_retries=5, initial_delay=2.0, backoff_multiplier=2.5)
def my_labor_task(contract, log_file=None):
    # Your task implementation
    return True  # or False on failure
```

**Recovery Flow:**

1. Task fails after several retries
2. State saved to `artifacts/retry_states/<task_id>.json`
3. System crashes or stops
4. Resume with: `python opencode_adapter.py --recover <task_id>`

## Examples

See `tools/opencode_adapter/examples/multi_window_retry_examples.py` for:

1. **Dual Window Refactor** - Side-by-side before/after comparison
2. **Multi-Repo Sync** - Apply changes across multiple repositories
3. **Task Recovery** - Resume failed tasks from saved state
4. **Programmatic Usage** - Use WindowManager and RetryManager in Python
5. **Sequential Pipeline** - Multi-stage workflows with retry per stage

Run examples:
```sh
python tools/opencode_adapter/examples/multi_window_retry_examples.py
```

## Requirements

```sh
pip install jsonschema loguru

# Optional (for Windows multi-window support):
pip install pywin32
```

## Customization
- Edit `opencode_adapter.py` to map your contract schema to agent/model commands
- Ensure required CLIs are installed and available in your PATH
- Install `jsonschema` for contract validation

## Plugin Development

### Basic Plugin

To add a new agent/tool, create a Python file in `tools/opencode_adapter/plugins/` with a `register_agent()` function:

```python
def my_agent(contract, log_file=None):
    # Implement agent logic
    return True  # Success

def register_agent():
    return "my_agent", my_agent
```

### Plugin with Retry

```python
from opencode_adapter.opencode_adapter import with_retry

@with_retry(max_retries=3)
def my_resilient_agent(contract, log_file=None):
    # Agent logic with automatic retry
    return perform_work(contract)

def register_agent():
    return "my_resilient_agent", my_resilient_agent
```

The plugin will be automatically loaded and available in the agent priority list.

## Architecture

```
tools/opencode_adapter/
├── opencode_adapter.py          # Main adapter with retry logic
├── plugins/
│   ├── multi_window.py          # Multi-window orchestration
│   └── <your_plugin>.py         # Custom plugins
├── examples/
│   └── multi_window_retry_examples.py
└── README.md

contracts/schema/
└── multi-window-orchestration.v1.schema.json

artifacts/
├── opencode_sessions/           # Window session states
└── retry_states/                # Task retry states
```

## Compliance
- Follows `.github/copilot-instructions.md` for schema-based contracts and centralized entry points

## Troubleshooting

**Multi-window not working on Linux/Mac:**
- Install pywin32 alternative for your platform
- Or use sequential mode instead of parallel

**Retry state not persisting:**
- Check `artifacts/retry_states/` directory permissions
- Ensure disk space available

**Windows not positioned correctly:**
- On Windows, ensure pywin32 is installed
- On Linux/Mac, window positioning is best-effort

## Further Reading

- [Multi-Window Orchestration Schema](../../contracts/schema/multi-window-orchestration.v1.schema.json)
- [AAS Copilot Instructions](../../.github/copilot-instructions.md)
- [Task Manager Integration](../../core/task_manager.py)
