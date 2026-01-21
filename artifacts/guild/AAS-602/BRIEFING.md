# Quest Briefing: AAS-602

## Qdrant Vector Memory Integration

**Assignee**: Unassigned
**Status**: Prepared
**Timestamp**: 2026-01-18 02:15 UTC

## Objective
Provide vector memory storage and retrieval for Merlin and assistant workflows with typed contracts.

## Scope
- Capabilities: memory.vector.index.v1, memory.vector.search.v1
- Contracts: vector-upsert.v1, vector-search.v1
- Plugin: `plugins/vector_memory`

## MVP Slice
Index Merlin summaries and tasks, then expose search for recall in assistant prompts.

## Milestones
- M1: Vector contracts and embedding wrapper.
- M2: Merlin retrieval integration.
- M3: Multi-source memory (tasks, docs, logs).

## Risks / Dependencies
- PII retention and data governance.
- Embedding model drift.

## Notes
- Ensure new contracts are versioned and registered in `contracts/contracts.json`.
