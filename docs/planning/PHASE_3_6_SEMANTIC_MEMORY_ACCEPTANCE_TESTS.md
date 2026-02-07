# Phase 3.6 Acceptance Tests: Semantic Memory (Planning)

This doc defines the minimum acceptance tests for semantic memory.

## Contract + Example Validation

Acceptance:
- Schemas exist under `contracts/schema/`:
  - `memory-search.v1.schema.json`
  - `memory-search-result.v1.schema.json`
  - `memory-embedding-config.v1.schema.json`
  - `memory-health.v1.schema.json`

- Examples exist under `contracts/examples/`:
  - `memory-search.v1.example.json`
  - `memory-search-result.v1.example.json`
  - `memory-embedding-config.v1.example.json`
  - `memory-health.v1.example.json`

- Optional envelope wrappers:
  - `contracts/examples/control-plane/memory.search*.sample.json`
  - `contracts/examples/control-plane/memory.embedding.config.event-envelope.v1.sample.json`
  - `contracts/examples/control-plane/memory.health.event-envelope.v1.sample.json`

## Provider behavior

- When embeddings are enabled and provider is healthy, semantic search returns scored items.
- When embeddings are disabled/unavailable, provider returns empty results or a `not_supported` error.

## Degradation

- Upsert/query/delete still function with embeddings fully offline.
