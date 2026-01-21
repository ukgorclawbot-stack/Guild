# Rollout Plan - Capability Contracts & Kernel Upgrades

## Goals
- Introduce capability-aware plugins and event envelopes safely.
- Avoid breaking existing workflows and dashboards.
- Make compatibility failures visible before enforcing hard gates.

## Phases

### Phase 1: Observability (Complete)
- Add trace IDs to WebSocket events.
- Surface trace IDs in dashboard event views.

### Phase 2: Compatibility Harness (In Progress)
- Run `scripts/compatibility_harness.py` in CI.
- Collect reports in `artifacts/handoff/reports/compatibility_report.*`.
- Warn-only for missing manifests or entry paths.

### Phase 3: Contract Enforcement (Planned)
- Require `schemaName`/`schemaVersion` in all plugin manifests.
- Validate manifests against `PluginManifest` and `Capability` schemas.
- Block merges on harness failures.

### Phase 4: Submodule Conformance (Planned)
- Align Merlin/MyFortress/Maelstrom/AndroidApp to capability contracts.
- Add translators where external APIs diverge from canonical models.

### Phase 5: Deprecation Cleanup (Planned)
- Remove legacy manifest fields once all plugins migrate to `extensions`.
- Delete direct cross-plugin imports where discovered.

## Gates
- Phase 2 → 3: 100% manifests valid + entry paths exist.
- Phase 3 → 4: Compatibility harness is green for three consecutive runs.
- Phase 4 → 5: Translators in place + adapters documented.

## Rollback Plan
- Disable harness enforcement in `ci.yml`.
- Revert to WebSocket-only events (keep event bus optional).
- Keep legacy manifest fields until all plugins updated.

## Ownership
- Kernel + contracts: AAS core team.
- Submodules: module owners (Merlin/MyFortress/Maelstrom/AndroidApp).
