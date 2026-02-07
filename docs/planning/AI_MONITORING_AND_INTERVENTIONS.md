# Monitoring and Intervention (Draft)

This doc defines monitoring signals, drift detection, and correction protocols.

Design posture:
- Prefer automated detection.
- Prefer safe, reversible interventions.
- Keep human oversight hooks.

## Monitoring and detection framework

### Real-time signals (minimum set)

Execution health:
- tool-call error rates
- capability invocation success/fail
- p50/p95 latency

Inference scheduling health (if using lanes/batching):
- per-lane queue length
- oldest wait time per lane
- micro-batch sizes
- tokens/sec

Resource health:
- cpu percent
- gpu util percent
- memory percent
- disk io saturation

Memory health:
- ingestion op volume
- merge plan distribution (ADD/UPDATE/DELETE/NONE)
- feedback distribution (positive/negative)
- consolidation job outcomes

Comm health:
- schema validation failures
- loop prevention triggers
- outbox replay/backlog length

### Drift detection methods

Model drift:
- compare golden eval outputs for pinned prompts

Config drift:
- compare startup config snapshot hashes

Goal drift:
- coherence score between objective/constraints and current plan

Data drift:
- distribution shifts in scope/namespace/key patterns

## Intervention and correction protocols

### Automated interventions (safe defaults)

1) Switch to conservative mode
- lower temperature
- disable optional features (semantic search, rerank)

4) Shed background load
- pause consolidation jobs
- reduce background lane concurrency
- reduce max input/output token budgets

5) Execute ops interventions
- emit `ops.intervention.v1` with dryRun first
- apply only if policy allows and safety gates pass

2) Tighten ingestion policy
- increase confidence threshold
- disable delete
- restrict namespaces

3) Disable cross-node propagation
- disable Tier 2 replication
- restrict mesh subscriptions

### Human oversight interventions

Escalation triggers:
- repeated schema validation failures
- sudden spike in deletes
- repeated goal drift detections

Human actions:
- approve policy changes
- approve model upgrades
- manual delete of corrupted keys

## Documentation hooks

Every intervention should write:
- a decision entry (`decisions/decision/{id}`)
- a policy update event (if applicable)
- trace/correlation ids linking to the incident

## Acceptance (Planning)

- Drift detection triggers are measurable and alertable.
- Interventions are reversible and leave an audit trail.
- A "safe mode" keeps the system operating with reduced features.
