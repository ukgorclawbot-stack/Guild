# OpenCode Adapter for AaroneousAutomationSuite

This adapter integrates the OpenCode agent as a background tool in AAS, with contract validation and agent selection.


## Usage

1. Place a contract JSON file in the workspace.
2. Run the adapter:
   ```sh
   python tools/opencode_adapter/opencode_adapter.py <contract_json_path> [--dry-run] [--log <logfile>] [--notify <method>] [--chain <agent1> <agent2> ...] [--generate-template <schema_name> <output_path>] [--status <port>]
   ```
   - `--dry-run` validates the contract only, does not invoke any agent.
   - `--log <logfile>` logs agent results and errors to the specified file.
   - `--notify <method>` sends notifications for run results (console, email, discord, slack).
   - `--chain <agent1> <agent2> ...` chains agents sequentially (output of one feeds into the next).
   - `--generate-template <schema_name> <output_path>` generates a contract template from the schema.
   - `--status <port>` starts HTTP status endpoint for health checks and monitoring.
3. The adapter validates the contract against its schema and tries agents/models in priority order:
   - Local agents (Aider, Ollama, etc.)
   - GitHub Copilot
   - OpenAI (GPT-3/4)
   - Gemini
   - OpenCode agent (fallback)
   - ...
   - Automatically moves to the most stable available agent/model.
   - Outputs metrics summary at the end (total runs, success/failure rates, agent usage, run time).
   - Sends notifications for run results (console, email, discord, slack).
   - Supports agent chaining for sequential execution.
   - Rolls back contract state on failed runs.
   - Generates contract templates from schemas.
   - Integrates with CI/CD for automated validation and testing.
   - Supports plugin system for custom agents/tools.
   - Provides HTTP status endpoint for health checks and monitoring.
4. Access the status endpoint:
   - Open a browser or API client.
   - Navigate to `http://localhost:<port>/status`.
   - View the adapter status, including uptime and last run results.

## Features
- Validates contracts against schemas before invocation.
- Prioritized agent/model selection and automatic fallback.
- Improved error handling and logging.
- Extensible for future agent/tool integrations.
- Metrics collection: run time, success/failure rates, agent usage.
- Notification hooks: email, Discord, Slack for agent run results.
- Agent chaining: output of one agent feeds into another.
- Rollback mechanism: restores contract state on failed runs.
- Contract templates: quick generation from schemas.
- CI/CD integration: automated contract validation and agent testing.
- Plugin system: easily add new agents/tools.
- Status endpoint: HTTP health checks and monitoring.
- Agent benchmarking: selects fastest/stablest agent.
- Contract response mapping: agent output to AAS contracts.
- Multi-version schema validation.
- Contract transformation hooks: pre/post-processing.
- Contract signing and verification for security.
- Test suite: covers edge cases and error paths.

## Customization
- Edit `opencode_adapter.py` to map your contract schema to agent/model commands.
- Ensure required CLIs are installed and available in your PATH.
- Install `jsonschema` for contract validation:
  ```sh
  pip install jsonschema
  ```

## Plugin Development
To add a new agent/tool, create a Python file in `tools/opencode_adapter/plugins/` with a `register_agent()` function:

```python
def my_agent(contract, log_file=None):
    # Implement agent logic
    return True  # Success

def register_agent():
    return "my_agent", my_agent
```

The plugin will be automatically loaded and available in the agent priority list.

## Compliance
- Follows `.github/copilot-instructions.md` for schema-based contracts and centralized entry points.
