# Quest Briefing: AAS-605

## Home Assistant Adapter Integration

**Assignee**: Unassigned
**Status**: Prepared
**Timestamp**: 2026-01-18 02:15 UTC

## Objective
Bridge Home Assistant entity states and commands into MyFortress home capabilities.

## Scope
- Capabilities: home.snapshot.v1, home.command.v1
- Contracts: home-entity-map.v1
- Plugin: `plugins/home_assistant_adapter`

## MVP Slice
Read entity states and toggle a light/scene via the adapter.

## Milestones
- M1: Entity mapping contract + HA client.
- M2: Command execution adapter.
- M3: Event stream support for state changes.

## Risks / Dependencies
- Auth/permissions handling.
- HA version drift.

## Notes
- Ensure new contracts are versioned and registered in `contracts/contracts.json`.
