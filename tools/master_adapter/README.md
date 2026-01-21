# Master Adapter for AaroneousAutomationSuite

This master adapter consolidates all tool integrations (OpenCode, Plane, etc.) into a unified, extensible plugin system.

## Features
- Plugin registry for multiple tools.
- Local conversion of external tools.
- Multi-plugin execution.
- Schema-based contract validation.

## Usage
```sh
python tools/master_adapter/master_adapter.py <contract_json_path> [--plugins <plugin1> <plugin2>] [--log <logfile>]
```

## Plugin Development
Add to `adapter_registry.json` and create a converted plugin in `plugins/`.

## Compliance
Follows `.github/copilot-instructions.md` for contracts, hygiene, and centralization.
