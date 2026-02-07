# Memory Semantic Index (Draft)

This doc defines how semantic search indexes are built and maintained.

Semantic search is optional.

## Indexing triggers

- On upsert:
  - if semantic indexing is enabled, enqueue an embedding job
- On delete:
  - remove from index

## Index keys

Index identity should be stable across replays:
- `(scope, namespace, key, revision)`

## Storage

Options:
- store embeddings in a side-car table/store keyed by item identity
- store embeddings in an external vector store (future)

## Degradation

If embeddings provider is offline:
- skip embedding generation
- keep base memory operations working

## Acceptance (Planning)

- Index rebuild is deterministic given the event log.
- Semantic search results are stable for the same inputs.
