# Memory Capabilities (Draft)

This doc defines the capability-level API for the memory layer.

The goal is to make memory usable via the existing capability router:
- local provider
- plugin provider
- remote provider discovered via mesh/swarm

## Capability IDs

Recommended capability IDs:
- `memory.store@1.0.0`
- `memory.query@1.0.0`

Optional:
- `memory.delete@1.0.0`
- `memory.ingest@1.0.0`

These are capability IDs (not envelope topics).

## Contracts

Payload schemas:
- `MemoryUpsert`:
  - `$id`: `https://aas.local/contracts/memory-upsert/v1`
  - file: `contracts/schema/memory-upsert.v1.schema.json`
- `MemoryQuery`:
  - `$id`: `https://aas.local/contracts/memory-query/v1`
  - file: `contracts/schema/memory-query.v1.schema.json`
- `MemoryQueryResult`:
  - `$id`: `https://aas.local/contracts/memory-query-result/v1`
  - file: `contracts/schema/memory-query-result.v1.schema.json`

Error schema:
- `MemoryError`:
  - `$id`: `https://aas.local/contracts/memory-error/v1`
  - file: `contracts/schema/memory-error.v1.schema.json`

Delete schema:
- `MemoryDelete`:
  - `$id`: `https://aas.local/contracts/memory-delete/v1`
  - file: `contracts/schema/memory-delete.v1.schema.json`

Ingest schemas:
- `MemoryIngest`:
  - `$id`: `https://aas.local/contracts/memory-ingest/v1`
  - file: `contracts/schema/memory-ingest.v1.schema.json`
- `MemoryIngestResult`:
  - `$id`: `https://aas.local/contracts/memory-ingest-result/v1`
  - file: `contracts/schema/memory-ingest-result.v1.schema.json`

Entity schema:
- `MemoryItem`:
  - `$id`: `https://aas.local/contracts/memory-item/v1`
  - file: `contracts/schema/memory-item.v1.schema.json`

## Semantics

### Store (Upsert)

Input:
- `MemoryUpsert`

Behavior:
- write/update a single key identified by (scope, namespace, key)
- revision increments on each successful upsert

Recommended support levels:
- MVP: upsert with last-write-wins
- optional: compare-and-set via `expectedRevision`

### Query

Input:
- `MemoryQuery`

Output:
- `MemoryQueryResult`

MVP query set:
- exact key lookup
- keyPrefix lookup

## Error Handling (Planning)

MVP behavior:
- query errors should be returned as a `MemoryQueryResult` with empty `items` and
  an `error` object.

Optional:
- also emit `memory.error.v1` with a `MemoryError` payload as a side-channel.
