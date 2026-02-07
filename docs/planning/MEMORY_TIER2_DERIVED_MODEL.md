# Tier 2 Memory: Derived Global Read Model (Draft)

This doc defines a best-effort global memory read model (Tier 2) derived from
Tier 1 hive memories.

Tier 2 is optional. Tier 1 remains the durable truth.

## Goals

- Provide a queryable global view for selected namespaces.
- Preserve provenance of the originating hive/provider.
- Keep derivation asynchronous; never block Tier 1 writes.

## Non-goals

- Global write authority.
- Strong consistency.

## Derivation model

Tier 2 is a materialized view.

Inputs:
- `memory.upsert.v1` (MemoryUpsert)
- `memory.delete.v1` (MemoryDelete)

Filtering:
- replicate only allowlisted scopes/namespaces
- do NOT replicate `session:*` scopes by default
- do NOT replicate arbitrary `task:*` scopes by default

Recommended replication defaults:
- scopes:
  - `hive:*` only
- namespaces:
  - `decisions`
  - `capabilities`
  - `assignments`

Policy:
- See: `docs/planning/MEMORY_REPLICATION_POLICY.md`.

## Provenance

To preserve origin when Tier 2 writes derived items, memory items include:
- `origin` (provider identity) and optional `originIssuedUtc` / `originMessageId`

Rule:
- `origin` identifies the original writer (Tier 1 provider).
- `source` identifies the component that wrote the current item to the store
  (Tier 2 replicator).

## Query semantics

Tier 2 uses the same payload contracts:
- `MemoryQuery`
- `MemoryQueryResult`

Scope guidance:
- Tier 2 responds to `scope=global` queries only.
- Tier 1 responds to `scope=hive:*` / `task:*` / `session:*`.

## Conflict resolution (best-effort)

When multiple origins write the same (scope, namespace, key):
- prefer highest `revision` if available
- otherwise prefer newest `originIssuedUtc`
- otherwise last-write-wins by `updatedUtc`

## Discovery and routing

Discovery:
- Tier 2 provider advertises `memory.query@1.0.0` with label `tier=swarm`.

Routing:
- `scope=global` queries prefer the Tier 2 provider.
- all other scopes prefer Tier 1 local provider.

## Acceptance (Planning)

- Tier 2 provider can be absent without breaking local operation.
- Provenance fields are preserved in global query results.
- Replication respects allowlists.
