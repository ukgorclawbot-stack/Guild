# Memory Ingestion Policy (Draft)

This doc defines how memory ingestion is governed.

Mem0-style ingestion controls we adopt:
- custom instructions / prompts
- confidence gating
- mode selection (infer vs raw)

We express these as a versioned policy contract so behavior is testable.

## Contract

Payload schema:
- `MemoryIngestionPolicy`
  - `$id`: `https://aas.local/contracts/memory-ingestion-policy/v1`
  - file: `contracts/schema/memory-ingestion-policy.v1.schema.json`

Example:
- `contracts/examples/memory-ingestion-policy.v1.example.json`

Envelope wrapper:
- `contracts/examples/control-plane/memory.ingestion.policy.event-envelope.v1.sample.json`

## Application

Providers may apply a policy by:
- loading it from local config
- optionally accepting policy distribution events (control-plane)

Callers may reference a policy in `MemoryIngest` via `policyId`.

## Safety defaults

- Start strict: high confidence threshold, delete disabled.
- Allow overrides per namespace (e.g., `observations`).
