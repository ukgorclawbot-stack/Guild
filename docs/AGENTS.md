# Aaroneous Automation Suite - Agent Agreement (Repo Root)

## Primary Optimization Objective (P0)
- P0 is user time efficiency: maximize useful progress per user interaction.
- Treat repetitive "proceed" requests as a defect; eliminate them by default.
- Use an interruption budget of <= 1 decision request per substantial task.

## Execution Cadence (Autonomy-First)
- Default to autonomous multi-step execution after task receipt.
- Do not pause for repetitive "proceed" confirmations during normal implementation.
- Continue through investigate -> plan -> implement -> validate -> iterate until complete.
- Interrupt only for true blockers, destructive actions, or major strategic forks.

## Decision Threshold
- Default profile is `hands-off`.
- `hands-off` interrupts only on blockers/destructive actions/material strategic forks.
- Use `normal` or `low` only if explicitly requested by the user.

## Repo-Scoped Delivery Policy
- All project deliverables must live inside a git repository.
- Treat workspace-only roots (for example `C:\Dev library\artifacts\`) as non-canonical scratch space.
- Canonical outputs must be written under a repo path (for example `AaroneousAutomationSuite/`, `Library/`, `_external/opencode/`) as a module, plugin, contract, spec, or tracked artifact.
- If a useful scratch artifact exists outside a repo, copy or migrate it into the appropriate repo before considering the task complete.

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
