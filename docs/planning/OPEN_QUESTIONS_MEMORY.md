# Open Questions: Memory Layer

This list captures open questions for the contextual/shared memory layer.

## Scope + Ownership

1) Who is the first provider?
- hub (core) service?
- a plugin that implements `memory.store@1.0.0`?
- hive runtime module?

2) What scopes are enabled by default?
- session and task only?
- hive shared memory?
- global shared memory?

## Consistency + Conflicts

1) Conflict resolution
- last-write-wins by `updatedUtc`?
- per-field merge?
- CRDT (later)?

2) Idempotency strategy
- dedupe by message_id only?
- dedupe by (scope, namespace, key, op, version)?

## Storage

1) Durable store
- sqlite/db for Tier 1?
- file-based log + compacted state?
- reuse existing database layer?

2) Size constraints
- max item size
- max namespace size

## Query Semantics

1) Query capabilities (MVP)
- exact key lookup only?
- prefix lookup?
- tag filtering?

2) Response channel
- For async transports, do we always emit `memory.query.result.v1`?
- Or do we allow direct return when invoked via capability router?

2) Ranking
- should query results be ranked (recency, relevance)?

## Privacy / Safety

1) Sensitive data policy
- redaction
- allowlist namespaces
- denylist keys

2) Audit
- should memory writes be auditable (append-only log) by default?

## Discovery

1) Advertisement
- Does the memory provider advertise `memory.store@1.0.0` and `memory.query@1.0.0` separately?
- Or treat them as one `memory@1.0.0` capability?

2) Topology
- Is there exactly one memory provider per hive (MVP), or multiple?

## Tier 2 (Global)

1) Namespace allowlist
- Which namespaces are safe/valuable to replicate to `scope=global`?

2) Conflict resolution
- If two hives publish the same (namespace, key), which wins?

3) Query routing
- If Tier 2 provider is absent, do we fail `scope=global` queries or fall back
  to a fanout query across hives?

## Consolidation and "Forgetting"

1) Consolidation jobs
- Do we introduce an explicit `memory.consolidate.v1` operation to summarize
  multiple items into fewer stable keys?

2) Safety
- What is the policy for consolidating potentially incorrect items?
- Do we require confidence/feedback thresholds before consolidation?
