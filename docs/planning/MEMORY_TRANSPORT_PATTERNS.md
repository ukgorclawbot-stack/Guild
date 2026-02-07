# Memory Transport Patterns (Draft)

This doc defines how memory operations flow across transports while keeping the
same semantic API.

The memory layer should be callable:
- in-process (fast path)
- across the universal comm network (EventBus/NATS/outbox)
- via plugin RPC when the provider is out-of-process

## Operations

Write:
- `memory.upsert.v1` (payload: `MemoryUpsert`)

Delete:
- `memory.delete.v1` (payload: `MemoryDelete`)

Read:
- `memory.query.v1` (payload: `MemoryQuery`)
- `memory.query.result.v1` (payload: `MemoryQueryResult`)

Errors:
- `memory.error.v1` (payload: `MemoryError`) (optional side-channel)

## Request/Response Correlation

For request/response style reads, use:
- envelope `message_id` on the request
- envelope `correlation_id = request.message_id` on the response

Rule:
- A provider should preserve `trace_id` across the request/response pair.

Error signaling (recommended):
- Provider emits a `memory.query.result.v1` with empty `items` and `payload.error` set.
- Optionally emit `memory.error.v1` as a side-channel for observability.

## In-process pattern (MVP)

When the provider is local to the hub:
- `memory.upsert` is a function call that persists (Tier 1) and optionally emits an event.
- `memory.query` is a function call that reads the current state.

Even for in-process calls, we still recommend emitting an EventEnvelope for:
- audit
- replication
- observability

## EventBus pattern (local async)

When using the EventBus:
- caller emits `kind=memory`, `topic=memory.query.v1`
- provider handles it and emits `kind=memory`, `topic=memory.query.result.v1`

Response fields:
- `correlation_id` ties the result to the request
- `payload.scope` and `payload.namespace` echo the request for sanity

## NATS pattern (cross-node)

Default (Phase 3.5 MVP):
- publish to `aas.events`
- filter by `kind=memory` and `topic`

Future optimization:
- dedicate subject(s): `aas.memory`

## Outbox pattern (durable writes)

Tier 1 durable writes:
- write an outbox entry for `memory.upsert.v1`
- provider applies the upsert to local storage
- optional: publish to NATS as a fast path

Replay semantics:
- replaying an upsert must be idempotent
- recommended: use `idempotencyKey` or message_id-based dedupe

## Plugin RPC pattern (out-of-process provider)

When the memory provider is a plugin:
- callers use the capability router to invoke `memory.store@1.0.0` and `memory.query@1.0.0`
- the plugin may still emit EventEnvelopes for audit/replication
