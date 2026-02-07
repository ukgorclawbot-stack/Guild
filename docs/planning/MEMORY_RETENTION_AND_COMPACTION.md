# Memory Retention and Compaction (Draft)

This doc defines how the memory store manages growth.

## Retention

Retention is namespace-driven:
- `decisions`: long retention
- `observations`: short TTL
- `assignments`: TTL aligned with swarm membership

## Compaction

If the memory store is event-sourced:
- periodically materialize snapshots
- prune old log segments when safe

Rule:
- never prune in a way that breaks replay idempotency.

## Acceptance (Planning)

- A compaction run does not change query results.
- Restart + replay still yields the same state.
