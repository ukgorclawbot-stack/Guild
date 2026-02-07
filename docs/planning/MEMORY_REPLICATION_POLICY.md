# Memory Replication Policy (Draft)

This doc defines how Tier 2 replication is governed.

Replication is allowlist-driven and can be changed without changing code.

## Contract

Payload schema:
- `MemoryReplicationPolicy`
  - `$id`: `https://aas.local/contracts/memory-replication-policy/v1`
  - file: `contracts/schema/memory-replication-policy.v1.schema.json`

Example:
- `contracts/examples/memory-replication-policy.v1.example.json`

Envelope wrapper:
- `contracts/examples/control-plane/memory.replication.policy.event-envelope.v1.sample.json`

## Semantics

Sources:
- A list of rules describing which (scope, namespace, keyPrefix) inputs are
  eligible for replication.

Destinations:
- A list of derived scopes (typically just `global`).

Notes:
- This policy governs replication eligibility, not local Tier 1 storage.

## Distribution

MVP distribution patterns:
- local configuration file consumed by the Tier 2 replicator
- optional: publish the policy as `kind=memory`, `topic=memory.replication.policy.v1` on `aas.events`

If distributed:
- treat policy messages as control-plane
- apply self-ignore rules by `source.instanceId`

## Safety

- Default deny for `session:*` replication.
- Default deny for secrets namespaces/key prefixes.
