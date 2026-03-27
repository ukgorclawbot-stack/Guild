# Phase X Long-Term Development Roadmap (2026-2027)

Date: 2026-03-23
Status: Active, living roadmap
Authority order: Omni-map -> Library sync -> lane plans -> runbooks

## 1) Strategic intent

This roadmap operationalizes Phase X as a continuous, governed execution program that converts:

1. Strategy (Omni-map + lane plans)
2. Signals (Guild tasks + research outputs + telemetry)
3. Into deterministic implementation work (offline queue + watchdog + sync-back)

Primary outcomes:

- Sustain constant progress with minimal operator intervention.
- Reduce prompt/token waste through context-pack and delta-first execution.
- Keep Guild as canonical planning authority while enabling offline execution throughput.
- Improve reliability, traceability, and release confidence across AAS lanes A-D.

Execution doctrine:

- No calendar-gated progression.
- No "wait until later" sequencing.
- Promote work strictly by readiness, risk, and dependency state.

## 2) On-demand progression stages (no calendar lock)

Progression is trigger-based, not date-based. Promotion between stages occurs when exit criteria are met.

## Stage 0: Stabilize

Focus:

- queue reliability and anti-starvation
- research-to-queue approvals
- queue-to-Guild feedback sync

Promotion triggers:

- >= 95% watchdog uptime across active sessions
- >= 80% cycles with non-empty pending queue
- <= 1 manual intervention per 500 execution cycles

## Stage 1: Scale

Focus:

- quality gates hardening and auto-remediation
- lane-aware task scoring/routing
- continuous release-aligned batching

Promotion triggers:

- >= 90% first-pass validation rate
- >= 30% reduction in blocked-item dwell time
- >= 40% reduction in repeated context reloads

## Stage 2: Converge

Focus:

- federated policy enforcement
- incident-to-pattern learning loop
- operational intelligence dashboards

Promotion triggers:

- >= 25% reduction in repeated incident classes
- >= 90% lane traceability from intake to completion

## Stage 3: Institutionalize

Focus:

- portfolio optimization and autonomous rebalance suggestions
- standardized release governance and auditability
- cross-repo contract confidence at scale

Steady-state targets:

- >= 98% contract compatibility pass rate
- <= 20 cycle median decision-to-implementation lag on high-priority work

## 3) Multi-phase delivery model

## Phase 1: Pre-Development (Strategic groundwork)

Objectives:

- maintain source-of-truth hierarchy and lane authority
- continuously validate assumptions via research + Guild intake

Work packages:

- maintain Omni backmap alignment (`docs/registry/OMNI_BACKMAP_MANIFEST_2026-03-09.csv`)
- curate approved research feed (`docs/planning/prompting/research/APPROVED_RESEARCH_ITEMS.jsonl`)
- normalize Guild intake sources

Exit criteria:

- documented top initiatives with strategic justification
- scoring rubric applied to new initiatives

## Phase 2: Planning and Definition (Functional roadmap)

Objectives:

- transform initiatives into executable lane-scoped epics/stories
- codify dependencies and fail-closed constraints

Work packages:

- epic decomposition into queue-ready work packets
- dependency mapping across lanes A-D
- contract/spec updates where required

Exit criteria:

- each queued initiative has objective, scope, validation commands, lane, priority
- dependency blockers explicitly encoded

## Phase 3: Execution (Iterative development)

Objectives:

- sustain uninterrupted implementation cycles
- maintain bounded-scope development and deterministic queue progression

Work packages:

- watchdog loop operations
- auto-populate queue from Guild + research + Omni vectors
- run_queue_cycle with per-item validation and state transitions

Exit criteria:

- target pending threshold maintained
- completion cadence stable across all active lanes

## Phase 4: Validation and Quality Assurance

Objectives:

- verify correctness, security, and integration behavior before release

Work packages:

- schema validation and protocol checks
- integration and regression testing for touched scopes
- fail-closed handling for blocked items + unblocking tasks

Exit criteria:

- quality gate pass rates meet target
- blocked-item root causes tracked and remediated

## Phase 5: Deployment and Release

Objectives:

- package and release validated capability increments safely

Work packages:

- release candidate batching
- staging verification and rollout controls
- release notes and change impact summaries

Exit criteria:

- release gates pass
- rollback triggers and runbooks updated

## Phase 6: Post-Launch Optimization

Objectives:

- close the loop from outcomes back to planning
- systematically reduce toil and recurring incidents

Work packages:

- queue/Guild analytics and trend reporting
- research-guided backlog re-prioritization
- technical debt and maintenance waves

Exit criteria:

- rolling KPI trends improving across recent execution windows
- optimization actions are fed into next planning cycles

## 4) Swimlanes and ownership model

Lane A (Governance + Contracts): policy gates, contract evolution, authority controls.

Lane B (Producer Intelligence): prioritization logic, scoring quality, prompt economics.

Lane C (Runtime + Orchestration): watchdog execution, queue mechanics, automation tooling.

Lane D (Reliability Flywheel): incident learning, rebalance recommendations, durability controls.

Cross-lane support: Guild task governance, research approvals, release management.

## 5) Prioritization and scoring model

Use RICE + risk multiplier for queue admission:

- Reach (1-10)
- Impact (1-10)
- Confidence (0.1-1.0)
- Effort (1-13)
- Risk multiplier (1.0 normal, 0.7 high risk, 1.2 reliability-critical)

Score:

`priority_score = ((Reach * Impact * Confidence) / Effort) * Risk multiplier`

Queue admission rules:

1. score >= threshold for lane
2. clear owner and file scope
3. validation commands present
4. no unresolved hard dependency blockers

## 6) Milestones and checkpoints (event-driven)

M1: stable continuous loop + sync-back reliability.

M2: lane-aware routing and reduced blocked-item dwell.

M3: incident-to-pattern compiler producing measurable reliability gains.

M4: portfolio-level autonomous rebalance recommendations with governance sign-off.

## 7) Metrics and reporting pack

Operational:

- watchdog uptime
- pending queue floor
- cycle throughput per execution window
- blocked-to-done conversion time

Quality:

- first-pass validation rate
- regression escape rate
- contract/schema failure rate

Strategic:

- decision-to-implementation lead time
- lane completion mix vs plan
- value-delivery coverage by initiative theme

## 8) Governance cadence (continuous + event-driven)

Always-on:

- queue health, blocker triage, heartbeat and watchdog checks

On-trigger:

- lane review when blocked-item threshold is exceeded
- backlog rebalance when pending floor is breached
- roadmap adjustment when dependency or authority conflicts appear
- strategic re-score when high-impact intake volume changes materially

Explicit anti-slowdown rule:

- Any item that is ready and unblocked is immediately eligible for execution.
- Time references are telemetry labels only; they are never scheduling gates.

## 9) Risk register (active)

1. Queue churn from duplicate refill patterns.
   - Mitigation: template dedupe + archive-before-refill policy.

2. Drift between Guild canonical state and local execution queue.
   - Mitigation: mandatory sync-back and intake reconciliation.

3. Over-automation of low-value tasks.
   - Mitigation: scoring thresholds + review gates + source weighting.

4. Prompt budget exhaustion from context reload loops.
   - Mitigation: packetized context, continuation deltas, lane-bound scopes.

5. Reliability regression under sustained autonomous operation.
   - Mitigation: fail-closed gates + incident compiler + rollback criteria.

## 10) Living document protocol

This roadmap is updated when one of the following occurs:

1. lane objective changes
2. KPI thresholds move materially
3. dependency chain shifts
4. release policy changes
5. new high-priority initiative enters top quartile score

Every update must include:

- change summary
- rationale
- impacted lanes
- updated milestones/KPIs
