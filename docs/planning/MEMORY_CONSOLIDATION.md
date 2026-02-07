# Memory Consolidation (Draft)

This doc defines "consolidation" jobs that reduce memory bloat by converting
many ephemeral items into fewer stable keys.

Motivation:
- mitigate context-window limits by retrieving fewer, higher-signal items
- prevent uncontrolled growth of observation-style memory

Consolidation is policy-driven and best-effort.

## Inputs

Typical consolidation inputs:
- `observations/*` items (short TTL)
- repeated/duplicative notes

## Outputs

Typical consolidation outputs:
- `summaries/summary/*` items with longer TTL
- stable decision keys (when confirmed)

## Safety rules

- Never consolidate secrets.
- Prefer conservative summaries.
- Do not delete originals by default.

## Policy contract

Payload schema:
- `MemoryConsolidationPolicy`
  - `$id`: `https://aas.local/contracts/memory-consolidation-policy/v1`
  - file: `contracts/schema/memory-consolidation-policy.v1.schema.json`

Example:
- `contracts/examples/memory-consolidation-policy.v1.example.json`

Wrapper:
- `contracts/examples/control-plane/memory.consolidation.policy.event-envelope.v1.sample.json`
