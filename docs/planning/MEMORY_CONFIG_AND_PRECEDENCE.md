# Memory Configuration and Precedence (Draft)

This doc defines how memory configuration is loaded and how conflicts are
resolved.

## Configuration sources

1) Code defaults
2) Local configuration file(s)
3) Environment overrides
4) Control-plane policy messages on the comm bus (optional)

## Precedence rule (MVP)

For safety and determinism:
- local file + env overrides take precedence over bus-published policies

Rationale:
- prevents an unexpected remote policy from changing behavior silently.

## Embedding configuration

Semantic memory provider uses a config payload:
- `MemoryEmbeddingConfig`
  - `$id`: `https://aas.local/contracts/memory-embedding-config/v1`

Distribution:
- local config file is the default
- optional: publish `memory.embedding.config.v1` as control-plane message

## Replication policy configuration

Tier 2 replicators use:
- `MemoryReplicationPolicy`

Distribution:
- local config file default
- optional: publish `memory.replication.policy.v1`

## Acceptance (Planning)

- Changing local config changes provider behavior deterministically.
- Bus-published policies are ignored unless explicitly enabled.
