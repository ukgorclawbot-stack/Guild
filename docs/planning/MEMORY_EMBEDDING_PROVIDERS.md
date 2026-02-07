# Memory Embedding Providers (Draft)

This doc defines how the semantic memory layer chooses embedding providers.

It is inspired by the common "primary + fallback" pattern used in local AI
stacks (LM Studio, Ollama).

## Principles

- Semantic search is best-effort.
- Embedding provider outages must not break base memory operations.

## Provider selection

MVP:
- Choose a primary provider.
- If unavailable, fall back to secondary.

Provider examples:
- `lm_studio`
- `ollama`
- `openai` (optional; cost-bearing)

## Configuration (Planning)

Recommend a small JSON config file (path TBD) with:
- `primary`: provider + model + base_url
- `fallback`: provider + model + base_url
- `options`: optional additional providers

Contract:
- `MemoryEmbeddingConfig`
  - `$id`: `https://aas.local/contracts/memory-embedding-config/v1`
  - file: `contracts/schema/memory-embedding-config.v1.schema.json`

## Operational notes

- Providers should be health-checked periodically.
- Embedding generation should be timeboxed.
- Cache embeddings per item revision.
