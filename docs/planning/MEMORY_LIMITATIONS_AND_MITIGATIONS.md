# AI Memory Limitations and Mitigations (Draft)

This doc captures common failure modes of "AI memory" and maps them to concrete
mitigations in the AAS memory layer.

Important distinction:
- LLM "memory" inside weights is not the same as an external memory store.
- AAS solves persistence and selectivity by making memory explicit, scoped, and
  queryable.

## The core problems (why chatbots forget)

1) Limited context window
- Models can only attend to a finite number of tokens per request.
- Long conversations truncate older details.

2) No built-in long-term consolidation
- Models do not reliably decide what is important vs temporary.
- Naive "store everything" creates polluted memory that degrades retrieval.

3) No real-time learning (in the model)
- Most deployments do not update weights from user interactions.

4) Computational cost
- Persisting and searching all conversation history is expensive.

5) Catastrophic forgetting (training / fine-tuning)
- When a model is updated with new data, it can overwrite prior knowledge.

Note:
- Catastrophic forgetting is primarily a model-training phenomenon.
- Our memory layer is *external* and does not require weight updates.

## How AAS mitigates these problems

### Mitigation A: Externalized, scoped memory (durable)

We store memory outside the model using explicit keys:
- `(scope, namespace, key) -> value`

This mitigates:
- limited context window (retrieve only the relevant items)
- no real-time learning (the system can "learn" by writing memory)

See:
- `docs/planning/MEMORY_LAYER.md`

### Mitigation B: Selective ingestion (do not store everything)

We treat ingestion as a pipeline, not a raw append:
- `MemoryIngest` produces explicit ops + optional merge plan.
- `MemoryIngestionPolicy` gates what is persisted.

This mitigates:
- memory pollution
- cost growth

See:
- `contracts/schema/memory-ingest.v1.schema.json`
- `contracts/schema/memory-ingestion-policy.v1.schema.json`

### Mitigation C: Conflict resolution is explicit and auditable

Instead of implicit merges, we emit a decision table:
- `ADD/UPDATE/DELETE/NONE` per key

This mitigates:
- inconsistent updates
- silent drift

See:
- `contracts/schema/memory-merge-plan.v1.schema.json`

### Mitigation D: Lifecycle controls (forgetting that is intentional)

Forgetting should be policy-driven:
- TTL (`ttlSec` / `expiresUtc`) for ephemeral items
- explicit delete for immediate removal (`MemoryDelete`)

This mitigates:
- unbounded growth
- stale/outdated memories

See:
- `contracts/schema/memory-delete.v1.schema.json`
- `docs/planning/MEMORY_DELETE_AND_TTL.md`

### Mitigation E: Feedback loop

We can learn what not to retrieve/store via structured feedback:
- `MemoryFeedback` (positive/negative)

This mitigates:
- low-quality retrieval
- repeated irrelevant recalls

See:
- `contracts/schema/memory-feedback.v1.schema.json`

## What this does NOT solve

- Catastrophic forgetting in model weights.
  - If we fine-tune models in the future, we need separate training strategies.
- Hallucinations.
  - Memory ingestion must be conservative and policy-gated.

## Acceptance (Planning)

- Ingestion policy prevents storing speculative or sensitive content.
- Retrieval uses scopes so memory does not cross-contaminate identities.
- Memory growth is bounded by TTL/retention/compaction.
