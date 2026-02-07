# Memory Write Policy (Draft)

This doc defines *what* should be written to shared memory and *who* writes it.

The goal is to avoid "everything becomes memory" while still capturing useful,
stable facts.

## Principles

- Explicit over implicit: only write when there is a clear retention value.
- Stable keys: prefer deterministic keys over random ids.
- No secrets: never store credentials/tokens.
- Small items: store references to artifacts/logs, not the full payload.

## Recommended namespaces

- `decisions`
  - accepted/proposed architectural decisions
- `capabilities`
  - derived map of capabilityId -> provider(s)
- `observations`
  - short facts learned during a run (TTL)
- `assignments`
  - current swarm assignments (TTL)

## Key conventions

- decisions: `decision/{id}`
- capabilities: `capability/{capabilityId}`
- assignments: `assignment/{capabilityId}`

## Writers

Phase 3.5 MVP:
- hub/core writes Tier 1 hive memory

Later:
- swarm coordinator writes `assignments/*`
- mesh directory writes `capabilities/*` (derived)

## TTL guidance

- `decisions/*`: long TTL or no TTL (durable)
- `observations/*`: short TTL (minutes/hours)
- `assignments/*`: TTL aligned to swarm heartbeat TTL

## Examples

Decision write:
- scope: `task:AAS-123`
- namespace: `decisions`
- key: `decision/M0.1`

Capability cache write (derived):
- scope: `hive:local`
- namespace: `capabilities`
- key: `capability/memory.store@1.0.0`
