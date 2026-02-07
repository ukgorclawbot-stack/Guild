# Phase 3.6: Semantic Memory (Planning)

This phase adds *semantic search* as an optional extension to the memory layer.

It is intentionally not part of the Phase 3.5 MVP (key/value + prefix lookups).

## Goals

- Allow agents to retrieve relevant memory items using natural-language queries.
- Keep semantic search optional and degradable:
  - if embeddings are unavailable, fall back to deterministic exact/prefix lookup.
- Support multiple embedding providers with fallback.

## Non-goals

- Building a full RAG system.
- Making semantic search a correctness dependency.

## Contracts (Proposed)

Payload schemas:
- `MemorySearch`:
  - `$id`: `https://aas.local/contracts/memory-search/v1`
  - file: `contracts/schema/memory-search.v1.schema.json`
- `MemorySearchResult`:
  - `$id`: `https://aas.local/contracts/memory-search-result/v1`
  - file: `contracts/schema/memory-search-result.v1.schema.json`

Configuration schema:
- `MemoryEmbeddingConfig`:
  - `$id`: `https://aas.local/contracts/memory-embedding-config/v1`
  - file: `contracts/schema/memory-embedding-config.v1.schema.json`

Health schema:
- `MemoryHealth`:
  - `$id`: `https://aas.local/contracts/memory-health/v1`
  - file: `contracts/schema/memory-health.v1.schema.json`

Envelope conventions:
- `kind: memory`
- `topic: memory.search.v1`
- `topic: memory.search.result.v1`

## Provider behavior (MVP)

- A provider MAY implement semantic search.
- If semantic search is not implemented, providers return:
  - empty result set
  - optionally a `MemoryError` with `code=not_supported`

## Embeddings

Recommendation:
- Use a primary/fallback embedding provider config.

Example provider set:
- LM Studio as primary (quality)
- Ollama as fallback (availability)

## Acceptance (Planning)

- Semantic query contract exists and validates.
- At least one provider can compute embeddings for memory items.
- Search returns stable ordering and includes scores.
- If embedding provider is offline, system degrades to exact/prefix queries.
