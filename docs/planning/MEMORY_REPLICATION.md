# Memory Replication (Draft)

This doc defines how Tier 1 (hive durable memory) can be replicated into derived
read models (Tier 2 swarm shared memory).

## Principles

- Tier 1 is the durable truth for a hive.
- Tier 2 is derived and best-effort.
- Replication must not block Tier 1 writes.

## Events

Memory operations are represented as events on the universal comm network.

Topics:
- `memory.upsert.v1` (payload: `MemoryUpsert`)
- `memory.delete.v1` (payload: `MemoryDelete`)

Policy:
- Replication eligibility is governed by a `MemoryReplicationPolicy`.
- See: `docs/planning/MEMORY_REPLICATION_POLICY.md`.

Transport:
- publish on `aas.events` (initially) and filter by `kind=memory`.

## Replication pipeline (conceptual)

1) Tier 1 provider applies operation locally (write/read model).
2) Provider emits an EventEnvelope for audit/replication.
3) Replicator(s) subscribe and update derived read models.

## Dedupe and ordering

Minimum dedupe:
- dedupe by envelope `message_id`.

Optional stronger guarantees:
- per-key ordering if operations carry a monotonic revision.

## Conflict resolution

Tier 2 is derived; conflicts are resolved by:
- preferring the latest `issuedUtc` for the same key
- or preferring higher `revision` if present (future)

## Safety

- Do not replicate restricted namespaces to global scope.
- Enforce size and namespace policies at the provider boundary.
