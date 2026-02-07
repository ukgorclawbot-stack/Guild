# Memory Delete and TTL (Draft)

This doc defines how memory is removed.

The goal is to support cleanup without breaking durability and replay.

## Preferred mechanism: TTL

For most ephemeral memory:
- Write with `ttlSec`.
- The provider may compute `expiresUtc`.
- Queries default to excluding expired items.

Use cases:
- observations
- short-lived caches
- swarm assignment snapshots

## Explicit delete

For immediate removal:
- emit `memory.delete.v1` with `MemoryDelete` payload.

Contract:
- `$id`: `https://aas.local/contracts/memory-delete/v1`
- file: `contracts/schema/memory-delete.v1.schema.json`

Provider behavior:
- remove the key from the read model
- (if event-sourced) retain the delete event in the log

## Guidance

- Do not delete durable decisions by default.
- Prefer TTL for derived/replicated state.
- If delete is enabled, require idempotency (`idempotencyKey` or message_id dedupe).
