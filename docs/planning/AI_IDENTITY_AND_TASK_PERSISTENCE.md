# Identity and Task Persistence (Draft)

This doc defines how we preserve continuity in long-running work:
- narrative continuity (what story the system tells itself)
- task persistence (what the system is doing and why)

Goal:
- prevent goal drift and "reset" behavior across steps, restarts, or nodes.

## Identity surfaces

System identity layers:
- instance identity: `AAS_INSTANCE_ID`
- component identity: `source.component` in envelopes
- provider identity: `hiveId/instanceId/componentId`

Consistency rule:
- Every emitted envelope should carry:
  - `message_id`
  - `trace_id`
  - `kind/topic`

## Task persistence primitives

We persist:
- objective
- constraints
- current plan
- plan revision history
- key decisions

Recommended storage:
- Tier 1 (hive durable) memory for task-level truth.
- Optional Tier 2 derived memory for cross-hive visibility.

Keys (recommended):
- `decisions/decision/{id}`
- `plans/plan/{task_id}`
- `objectives/objective/{task_id}`
- `constraints/constraints/{task_id}`

## Narrative continuity

Narrative continuity means:
- the agent can answer "what are we doing?" consistently
- the agent does not re-litigate settled decisions
- the agent can justify why a choice was made

Mechanisms:
- explicit merge plans (ADD/UPDATE/DELETE/NONE) for memory changes
- feedback on irrelevant memories
- consolidation jobs that reduce bloat into stable summaries

Identity interface:
- maintain a stable fascia (persona interface) during a task
- allow role blending beneath the fascia without breaking continuity

See:
- `docs/planning/ROLE_MODES_AND_FASCIA.md`

## Coherence checks (goal drift prevention)

Planned coherence checks:
- Compare current plan to stored objective/constraints.
- Detect when constraints disappear from plans.
- Flag when the agent changes scope without a decision.

Signals:
- missing constraint keywords
- sudden plan resets
- repeated rework loops

## Restart and handoff

On restart, minimum state to reload:
- objective + constraints
- last plan
- last known "done" markers

On handoff (agent or human):
- emit a compact summary into:
  - `summaries/summary/{task_id}`
- preserve trace_id and correlation_id chains.

## Acceptance (Planning)

- A running task can survive restart without losing its objective.
- A task can be resumed on another node with consistent plan/constraints.
- Drift detection can identify plan/constraint divergence.
