# Lane C: Orchestration and Runtime Convergence Plan

**Date**: March 7, 2026  
**Status**: Planning only (no implementation started)  
**Lane Owner**: AAS (runtime), AndroidApp (offline client), Library (contract authority)  
**Targets**: #5 Work Packet Reliability Kernel, #9 Offline-First Mission Queue

---

## Objective

Unify runtime job semantics and harden operations across online/offline execution paths while preserving compatibility with existing packet/event surfaces.

---

## Build-Outs in Scope

## C1) Work Packet Reliability Kernel (#5)

### Purpose
Define canonical state/event model for work packet progression with replayability and compatibility adapters.

### Proposed Contracts

1. `work.packet.event.v2`
2. `work.packet.projection.v1`
3. `work.packet.replay.request.v1`

### Contract Stub Designs

#### `work.packet.event.v2`
- **Producer**: AAS orchestrator + local agent host
- **Consumer**: Projections, dashboards, replay processor
- **Core fields**:
  - `event_id`, `packet_id`, `event_type`, `state_before`, `state_after`
  - `attempt_number`, `idempotency_key`, `causation_id`, `correlation_id`
  - `error_class` (optional), `diagnostic_ref` (optional), `emitted_at_utc`

#### `work.packet.projection.v1`
- **Producer**: Projection service
- **Consumer**: `/jobs/*` API, dashboards
- **Core fields**:
  - `projection_id`, `packet_id`, `current_state`, `last_event_id`
  - `queued_at_utc`, `started_at_utc`, `completed_at_utc`, `failed_at_utc`
  - `retry_count`, `terminal_status`, `latency_ms`

#### `work.packet.replay.request.v1`
- **Producer**: Operator tools, automated recovery
- **Consumer**: Replay service
- **Core fields**:
  - `replay_request_id`, `packet_id`, `from_event_id`, `reason`
  - `dry_run` (bool), `requested_by`, `requested_at_utc`

### Governance Gate
- **Owner**: Runtime Platform Owner
- **Fail-Closed Default**: replay in dry-run only until approved for live mutate
- **Escalation**: replay attempts on safety-critical packets require incident lead approval

---

## C2) Offline-First Mission Queue (#9)

### Purpose
Provide durable mobile/offline command continuity with deterministic ordering and idempotent synchronization.

### Proposed Contracts

1. `mission.queue.command.v1`
2. `mission.queue.sync.result.v1`

### Contract Stub Designs

#### `mission.queue.command.v1`
- **Producer**: AndroidApp outbox worker
- **Consumer**: AAS queue sync endpoint
- **Core fields**:
  - `command_id`, `mission_id`, `device_id`, `sequence_number`
  - `command_type`, `payload_ref`, `issued_at_utc`
  - `idempotency_key`, `offline_created` (bool)

#### `mission.queue.sync.result.v1`
- **Producer**: AAS sync processor
- **Consumer**: AndroidApp sync status UI
- **Core fields**:
  - `sync_result_id`, `device_id`, `batch_id`
  - `accepted_commands[]`, `rejected_commands[]`, `conflict_commands[]`
  - `server_cursor`, `sync_latency_ms`, `processed_at_utc`

### Governance Gate
- **Owner**: Mobile Platform Owner
- **Fail-Closed Default**: reject ambiguous commands with explicit conflict reason
- **Escalation**: repeated sequence conflicts trigger queue quarantine for device

---

## Compatibility Bridge Design

### Legacy-to-New API Bridge

- Keep existing packet endpoints operational with compatibility adapters.
- Introduce canonical `/jobs/*` surface backed by `work.packet.projection.v1`.
- Support dual-write period:
  - emit legacy event format
  - emit `work.packet.event.v2`
- Exit dual-write only after parity validation across production sample window.

### Idempotency and Ordering Rules

1. Command uniqueness: `idempotency_key` scoped by `device_id`
2. Ordering: strict increasing `sequence_number` per `device_id`
3. Conflict resolution: deterministic server rules, no silent merges
4. Retry behavior: exponential backoff + bounded retries
5. Replay safety: replay cannot bypass policy/approval gates

---

## Cross-Repo Dependency Matrix (Lane C)

| Contract | Producer | Consumer | Authority | Depends On |
|---|---|---|---|---|
| `work.packet.event.v2` | AAS, local host | Projection + replay | Library | Lane A approval events |
| `work.packet.projection.v1` | AAS projection | `/jobs/*`, dashboards | Library | `work.packet.event.v2` |
| `work.packet.replay.request.v1` | Ops tools | Replay processor | Library | `work.packet.event.v2` |
| `mission.queue.command.v1` | AndroidApp | AAS sync | Library | AAS auth/policy gates |
| `mission.queue.sync.result.v1` | AAS | AndroidApp | Library | `mission.queue.command.v1` |

---

## Acceptance Rubric (Lane C)

### Contract Readiness
- Canonical state transitions are explicit and finite
- Event envelope links causation/correlation
- Replay and sync contracts include audit fields

### Governance Readiness
- Replay authorization policy documented
- Queue conflict policy documented
- Safety-critical command classes require explicit approvals

### Operational Readiness
- Dual-write parity monitor defined
- Offline sync load/perf tests specified
- Retry/backoff profile documented

### Evidence Readiness
- Replay determinism score measured
- Sync success rate and conflict rate tracked
- End-to-end latency SLO defined per packet class

### Compatibility Readiness
- Legacy endpoint compatibility adapters scoped
- No hard cutover until parity threshold achieved
- Rollback plan for `/jobs/*` convergence documented

---

## 30-Day Planning Deliverables (Lane C)

1. Contract stubs + examples for 5 Lane C contracts
2. Runtime state machine specification (canonical transitions)
3. Legacy compatibility and dual-write plan
4. Offline sync conflict policy and deterministic resolver rules
5. Replay authorization and safety runbook

---

## Implementation Order (When Approved to Start)

1. `work.packet.event.v2` + finite state model
2. `work.packet.projection.v1` + `/jobs/*` read surface
3. `work.packet.replay.request.v1` + dry-run replay
4. `mission.queue.command.v1` (Android outbox)
5. `mission.queue.sync.result.v1` + conflict tooling
6. Dual-write validation then controlled cutover

---

## Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Split-brain job semantics | Incorrect orchestration state | Canonical state machine + projection authority |
| Replay side effects | Data corruption | Default dry-run + approval gate for live replay |
| Offline conflict storms | User-visible failures | Deterministic resolver + device quarantine rules |
| Cutover regressions | Runtime instability | Dual-write parity window + staged rollout |

---

## Exit Criteria (Planning Complete)

- Contract stubs defined with idempotency and ordering semantics
- Compatibility bridge and cutover policy documented
- Replay governance and safety controls specified
- Offline conflict and sync SLA framework approved

