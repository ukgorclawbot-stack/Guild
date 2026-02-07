# External Reference: mem0.ai (Methodology Notes)

This note summarizes Mem0's memory methodology and highlights ideas we can adapt
into AAS while preserving our contract-first + hive/swarm/mesh architecture.

Sources:
- https://mem0.ai/
- https://docs.mem0.ai/core-concepts/memory-types
- https://docs.mem0.ai/core-concepts/memory-operations/add
- https://docs.mem0.ai/core-concepts/memory-operations/search
- https://docs.mem0.ai/open-source/features/custom-fact-extraction-prompt
- https://docs.mem0.ai/open-source/features/custom-update-memory-prompt
- https://docs.mem0.ai/platform/features/feedback-mechanism

## Mem0 methodology (high signal)

1) Layered memory
- Conversation (turn-local)
- Session (short-lived task context)
- User (long-lived personalization)
- Org (shared/team knowledge)

2) Add pipeline ("ingest")
- input: messages + identifiers (user_id/session_id/run_id) + metadata
- LLM-driven fact extraction (optional)
- conflict resolution against existing memories
- storage into vector index + optional graph

Notable toggles:
- `infer=True` runs extraction + conflict resolution.
- `infer=False` stores raw payload without dedupe/merge.

3) Update pipeline as an explicit decision table
- model decides per item: ADD / UPDATE / DELETE / NONE
- updates retain the original id and include old_memory (auditability)

4) Retrieval pipeline
- query processing
- vector search (top_k/threshold)
- optional filtering + reranking
- optional graph relations augment results (do not reorder the vector hits)

5) Quality controls
- "custom instructions" / custom prompts for extraction and update
- confidence gating (only persist high-confidence facts)
- feedback mechanism (POSITIVE/NEGATIVE/VERY_NEGATIVE + reason)
- expiration date + explicit timestamps

## Mapping to AAS (how we adapt)

We already have the base substrate:
- scope/namespace/key model (Tier 0/1/2)
- durable Tier 1 via outbox
- optional semantic search contracts

Mem0 ideas we should adopt (in AAS terms):

1) Ingestion as a first-class operation
- Add a memory "ingest" operation that accepts messages and returns a list of
  concrete memory ops (upsert/delete) with provenance.
- Equivalent of Mem0's `add(..., infer=...)`.

2) Merge decisions as explicit, auditable outputs
- Represent the merge as an explicit plan:
  - per key: ADD/UPDATE/DELETE/NONE
  - include old vs new value summary
- Keep this separate from "storage" so it can be unit-tested.

3) Consistent toggles and safety knobs
- Support an explicit mode:
  - `infer` vs `raw`
- Support policy/config objects:
  - extraction instructions
  - merge instructions
  - confidence thresholds

4) Feedback as a contract
- Add a `MemoryFeedback` payload so agents/tools can mark memory quality.

5) Graph as an augmentation layer (optional)
- If we add graph memory, treat it as a separate derived index that augments
  results, not reorders them.

## What we should not copy

- Do not make semantic/vector infrastructure a correctness dependency.
- Do not conflate multiple concerns into one monolith; keep provider interfaces
  capability-routed and contract-first.
