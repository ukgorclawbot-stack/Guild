# Aaroneous Automation Suite - Agent Agreement (Repo Root)

This file defines the engineering boundaries and contract rules for the AAS
kernel + plugins + submodules. It complements `docs/AGENTS.md`.

## Module Boundaries
- `core/` is the control plane (kernel). It may depend on contracts, never on plugins.
- `plugins/` are data plane modules. They may depend on `core/` and contracts.
- Plugins must not import other plugins directly. Use contracts and capability calls.
- Submodules (Merlin, MyFortress, Maelstrom, AndroidApp) integrate via versioned APIs
  and translators, not internal imports.

## Contracts & Capabilities
- Every capability has a named interface and a version.
- Every plugin provides a `PluginManifest` with declared capabilities.
- Events and commands must use versioned schemas from `contracts/`.
- Breaking changes require a new schema version.

## Degradation Rules
- No plugin can assume another plugin is installed.
- Orchestrations must check capability availability before calling.
- Missing dependencies must degrade to "skipped" with a clear status.

## Testing Requirements
- Unit tests for new capabilities.
- Contract tests for any capability that emits or consumes schemas.
- Run lint, typecheck, and tests after changes.
  - `python -m black .`
  - `python -m flake8 .`
  - `mypy .`
  - `pytest`
  - `eng/validate-contracts.ps1`

## Notes
- Keep core stable and minimal; prefer new behavior in plugins.
- Avoid cross-module imports; communicate via contracts + event bus.
