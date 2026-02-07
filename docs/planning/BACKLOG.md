# Backlog (Macro)

This backlog is intentionally macro-level. Items are written as epics with
acceptance criteria and the main contracts/tools they touch.

## Epic A: Phase 0 Hygiene

Acceptance:
- `git status` manageable.
- `.vscode/**` ignored.
- `artifacts/**` ignored except allowlist (P0.1).

Notes:
- Prefer two commits: one for `.gitignore` + untracking, one for new planning docs.

## Epic B: Make Boundary Firewall Hard

Acceptance:
- Architecture checks fail on any boundary violation (not only new).

Deliverables:
- CI runs `scripts/check_architecture_boundaries.py --fail-on-any`.
- Baseline file removed or treated as "informational only".

## Epic C: Mesh Capability Advertisements

Acceptance:
- Contract exists and is validated.
- A mesh directory can answer provider queries.

Deliverables:
- `contracts/schema/mesh-capability-advertisement.v1.schema.json`
- Directory implementation + TTL expiry.

Scaffolding:
- Add `contracts/examples/mesh-capability-advertisement.v1.example.json`.
- Update contracts validation tooling (Workbench submodule) to recognize the new schemaName.

## Epic D: Swarm Membership + Failover

Acceptance:
- Deterministic provider selection with failover.

Deliverables:
- `contracts/schema/swarm-membership-heartbeat.v1.schema.json`
- `contracts/schema/swarm-provider-assignment.v1.schema.json`
- Router selection uses swarm assignment when available.

Scaffolding:
- Add `contracts/examples/swarm-membership-heartbeat.v1.example.json`.
- Add `contracts/examples/swarm-provider-assignment.v1.example.json`.
- Update contracts validation tooling (Workbench submodule) to recognize the new schemaName.

## Epic F: Contracts Tooling Sustainability

Acceptance:
- Adding a new schema requires minimal code changes.

Deliverables:
- Reduce hardcoded schemaName -> filename mapping in Workbench tooling.
- Ensure envelope and payload schemas can be validated deterministically.

## Epic E: Submodules as Hives

Acceptance:
- Integrations via comm/contract only.

Deliverables:
- Per-submodule connector that speaks the universal envelope over supported
  transports (at minimum: file/outbox + NATS where available).

## Epic G: Contextual + Shared Memory Layer

Acceptance:
- Agents and orchestrations have a stable interface for memory upsert/query.
- Hive memory is durable and replayable.

Deliverables:
- Planning: `docs/planning/MEMORY_LAYER.md`
- Contracts:
  - `contracts/schema/memory-item.v1.schema.json`
  - `contracts/schema/memory-upsert.v1.schema.json`
  - `contracts/schema/memory-query.v1.schema.json`
  - `contracts/schema/memory-query-result.v1.schema.json`
- Router conventions for `kind=memory` topics.

Acceptance tests:
- `docs/planning/PHASE_3_5_MEMORY_ACCEPTANCE_TESTS.md`
