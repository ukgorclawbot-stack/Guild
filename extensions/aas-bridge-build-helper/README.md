# AAS Bridge Build Helper (VS Code)

Small VS Code extension that exercises the AAS Bridge API end-to-end and runs build checks through the local agent host.

## Commands
- `AAS Bridge Build Helper: API Sanity` — calls `api.tool("dir", { timeoutSec: 30 })` to confirm the bridge is alive.
- `AAS Bridge Build Helper: Run` — executes the configured build commands via `api.tool(...)` and writes a report.

## Config
Default config path: `config/aas_build_helper.json` (workspace root).
If missing or invalid, defaults are used.

Example:
```json
{
  "stopOnFailure": true,
  "timeoutSec": 120,
  "commands": [
    { "name": "format (black)", "command": "python3 -m black ." },
    { "name": "lint (flake8)", "command": "python3 -m flake8 ." },
    { "name": "typecheck (mypy)", "command": "python3 -m mypy ." },
    { "name": "tests (pytest)", "command": "python3 -m pytest" }
  ]
}
```

## Output
Reports are written to `artifacts/aas_build_helper/last_run.json`.

## Running in Extension Dev Host
From the repo root, launch:
```
code --extensionDevelopmentPath "extensions/aas-bridge-build-helper" "AaroneousAutomationSuite.code-workspace"
```
Then run the commands from the Command Palette.

Notes:
- Requires the AAS Bridge extension (`local.aas-bridge`) to be installed and enabled.
- Commands run inside the AAS local agent host environment, so make sure the host is running.
