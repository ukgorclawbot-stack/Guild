# Adapter Extensibility Guide

## Purpose
Document the process for adding new adapters or agents to AAS.

## Steps to Add an Adapter
1. Implement adapter logic in `tools/<adapter_name>/`.
2. Register the adapter in `tools/master_adapter/adapter_registry.json` with:
   - `name`, `version`, `path`, `capabilities`, `priority`
3. (Optional) Add agent priority in `tools/opencode_adapter/adapter_config.json`.
4. Provide a sample contract/example for the adapter in `contracts/examples/`.
5. Validate adapter integration by running orchestration and contract validation scripts.

## Acceptance Criteria
- Adapter is discoverable and registered.
- Adapter processes contracts as expected.
- Documentation is updated with usage and configuration details.

---
Extend this guide for advanced agent registration and plugin discovery mechanisms.
