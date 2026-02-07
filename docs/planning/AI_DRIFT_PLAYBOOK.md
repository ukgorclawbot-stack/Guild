# Drift Playbook (Draft)

This doc defines drift types and concrete mitigations.

Drift is any unplanned change in behavior, quality, or safety over time.

## Drift types

### 1) Model drift

Definition:
- The underlying model changes (provider update, different checkpoint, new
  system prompt defaults).

Failure modes:
- different tool calling style
- degraded reasoning in edge cases
- new refusals or new unsafe compliance

Mitigations:
- Pin model identity for production paths.
- Maintain a model compatibility matrix.
- Require eval gates before model upgrade.

Checklist:
- Record model id/version in every run (telemetry event).
- Add a "golden" suite of prompts + tool-call traces.
- Compare outputs on upgrade (diff + score).

### 2) Data drift

Definition:
- Inputs change (new user population, new tasks, new environment state).

Failure modes:
- extraction prompts stop matching reality
- memory ingestion stores noise
- retrieval results become less relevant

Mitigations:
- Monitor input distributions.
- Maintain sampling + labeling for key task categories.
- Tune ingestion policies by scope/namespace.

Checklist:
- Log basic input stats (sizes, types, scopes).
- Track "unknown" categories.
- Review top failure clusters monthly.

### 3) Parameter drift

Definition:
- LLM parameters/config drift (temperature, max_tokens, rerank toggles,
  thresholds) changes outputs.

Mitigations:
- Treat LLM config as versioned config payloads.
- Centralize defaults and keep per-call overrides explicit.

Checklist:
- Emit config hashes in telemetry.
- Block ad-hoc parameter changes in production.

### 4) Goal drift

Definition:
- The agent deviates from the intended objective over time or across steps.

Failure modes:
- "wandering" plans
- inconsistent prioritization
- loss of constraints and invariants

Mitigations:
- Make objectives explicit and persisted.
- Use coherence checks between:
  - original objective
  - current plan
  - current actions
- Escalate when coherence drops.

Checklist:
- Persist objectives into memory (task scope).
- Record plan revisions and rationale.
- Implement "constraint regression" tests.

### 5) Configuration drift

Definition:
- Runtime configuration changes across machines/environments.

Failure modes:
- different plugin execution policy
- inconsistent comm validation settings
- missing environment variables

Mitigations:
- Versioned config payloads (and policies) with precedence.
- Baseline config snapshots per environment.

Planned contracts:
- `ConfigSnapshot` (`ops.config.snapshot.v1`)
- `DriftSignal` (`ops.drift.signal.v1`)

Checklist:
- Emit a startup config snapshot event.
- Diff snapshots across nodes.
- Alert on forbidden overrides.

## Monitoring signals (minimal)

Quality:
- success rate by capability
- latency distributions
- retries/replays (outbox)

Safety:
- validation failures (schema)
- policy violations (ingestion/replication)

Stability:
- tool-call error rate
- "empty result" spikes for queries
