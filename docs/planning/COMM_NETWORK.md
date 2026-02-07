# Universal Comm Network (Draft)

This document describes the universalized communication network for AAS.

It is a draft spec intended to guide implementation and prevent divergence.
It complements:
- `docs/ARCHITECTURE_CHARTER.md`
- `docs/CONTRACT_TOOLING.md`

## Goals

- Preserve identity across hops: `kind`, `topic`, `message_id`, `trace_id`, `emitted_utc`.
- Make transports interchangeable:
  - in-proc event bus
  - NATS subjects (fast path)
  - outbox (durable truth)
  - agent gateway (multi-transport)
  - plugin runtime (JSON-RPC)
- Enable strict contract validation (opt-in) at boundaries.

Reference:
- `docs/planning/CONTROL_PLANE_TOPIC_REGISTRY.md`

Non-goals:
- Forcing every internal object to be "the envelope". The envelope is a boundary
  contract; internal call graphs can use native types.

## Envelope Types

Canonical schemas (Draft7 JSON schema) live in `contracts/schema/`:

- Base: `contracts/schema/aas-comm-envelope.v1.schema.json`
- Event bus: `contracts/schema/event-envelope.v1.schema.json`
- Agent gateway: `contracts/schema/agent-envelope.v1.schema.json`
- Hive reliability: `contracts/schema/hive-comm-envelope.v1.schema.json`

Normalization helper:
- `core/comm/normalize.py` (`normalize_comm_envelope`)

Validation helper:
- `core/comm/validate.py`
  - `AAS_COMM_VALIDATE_INBOUND`
  - `AAS_COMM_VALIDATE_OUTBOUND`

## NATS Subjects

Two logical channels:

1) General events
- Subject: `aas.events` (configurable via `AAS_NATS_SUBJECT`)
- Bridge: `core/comm/nats_event_bridge.py` (optional)
- Sink: `core/event_sinks/nats_sink.py`

Proposed control-plane subjects (Phase 4/5):

Option A (Recommended default): reuse `aas.events`
- Keep mesh/swarm messages on the same subject as general events.
- Differentiation happens via envelope `kind` and `topic`.
- Pros: no new wiring; compatible with existing sink/bridge patterns.
- Cons: control-plane traffic shares the same channel.

Option B (Future optimization): dedicated subjects
- `aas.mesh` for mesh advertisements
- `aas.swarm` for swarm heartbeats/assignments
- Pros: simpler subscriptions and observability.
- Cons: requires implementing additional sinks/bridges or widening subject
  subscriptions.

2) Hive reliability messages
- Subject prefix: `aas.hive` (configurable via `AAS_HIVE_NATS_SUBJECT`)
- Publisher: `core/comm/nats_publisher.py`
- Bridge: `core/comm/nats_hive_bridge.py`

Expected sub-subjects (convention, not a hard requirement):
- `aas.hive.msg`
- `aas.hive.ack`

## Phase 4/5 Message Conventions (Proposed)

These are conventions for the universal envelope fields.

Kinds:
- `mesh`
- `swarm`

Topics:
- Mesh capability advertisement:
  - `mesh.capability.advertise.v1`
- Swarm membership heartbeat:
  - `swarm.membership.heartbeat.v1`
- Swarm provider assignment:
  - `swarm.provider.assignment.v1`

Payload schemas:
- `https://aas.local/contracts/mesh-capability-advertisement/v1`
- `https://aas.local/contracts/swarm-membership-heartbeat/v1`
- `https://aas.local/contracts/swarm-provider-assignment/v1`

## Research Message Conventions (Proposed)

Kind:
- `research`

Topics:
- `research.discovery.v1`
- `research.discovery.result.v1`
- `research.analyze.result.v1`
- `research.integrate.result.v1`
- `research.scaffold.v1`
- `research.scaffold.result.v1`

Payload schemas:
- `https://aas.local/contracts/research-discovery-request/v1`
- `https://aas.local/contracts/research-discovery-result/v1`
- `https://aas.local/contracts/research-analysis-result/v1`
- `https://aas.local/contracts/integration-plan/v1`
- `https://aas.local/contracts/scaffold-request/v1`
- `https://aas.local/contracts/scaffold-result/v1`

## Ops Message Conventions (Proposed)

Kind:
- `ops`

Topics:
- `ops.resource.snapshot.v1`
- `ops.resource.route.v1`
- `ops.resource.policy.v1`
- `ops.config.snapshot.v1`
- `ops.drift.signal.v1`
- `ops.intervention.v1`
- `ops.intervention.result.v1`
- `ops.weekly.digest.v1`

Payload schemas:
- `https://aas.local/contracts/resource-snapshot/v1`
- `https://aas.local/contracts/resource-routing-decision/v1`
- `https://aas.local/contracts/resource-routing-policy/v1`
- `https://aas.local/contracts/config-snapshot/v1`
- `https://aas.local/contracts/drift-signal/v1`
- `https://aas.local/contracts/ops-intervention/v1`
- `https://aas.local/contracts/ops-intervention-result/v1`
- `https://aas.local/contracts/weekly-digest/v1`

## UX Message Conventions (Proposed)

Kind:
- `ux`

Topics:
- `ux.persona.directive.v1`

Payload schemas:
- `https://aas.local/contracts/persona-directive/v1`

## Builder Message Conventions (Proposed)

Kind:
- `builder`

Topics:
- `builder.app.generate.v1`
- `builder.app.generate.result.v1`

Payload schemas:
- `https://aas.local/contracts/app-generate/v1`
- `https://aas.local/contracts/app-generate-result/v1`

Note:
- `AppSpec` is a payload contract used inside requests and does not require a
  dedicated topic in the MVP.

## QA Message Conventions (Proposed)

Kind:
- `qa`

Topics:
- `qa.testworker.task.v1`
- `qa.testworker.report.v1`

Payload schemas:
- `https://aas.local/contracts/test-worker-task/v1`
- `https://aas.local/contracts/test-worker-report/v1`

NATS subjects:
- See: `docs/planning/NATS_SUBJECTS.md`.

## Memory Layer Message Conventions (Proposed)

Kind:
- `memory`

Topics:
- `memory.upsert.v1`
- `memory.query.v1`
- `memory.query.result.v1`
- `memory.error.v1`
- `memory.delete.v1`
- `memory.replication.policy.v1`
- `memory.search.v1`
- `memory.search.result.v1`
- `memory.embedding.config.v1`
- `memory.health.v1`
- `memory.ingest.v1`
- `memory.ingest.result.v1`
- `memory.merge.plan.v1`
- `memory.feedback.v1`
- `memory.ingestion.policy.v1`
- `memory.consolidation.policy.v1`
- `memory.consolidate.v1`
- `memory.consolidate.result.v1`

Payload schemas (to be drafted):
- `https://aas.local/contracts/memory-item/v1`
- `https://aas.local/contracts/memory-upsert/v1`
- `https://aas.local/contracts/memory-query/v1`
- `https://aas.local/contracts/memory-query-result/v1`
- `https://aas.local/contracts/memory-error/v1`
- `https://aas.local/contracts/memory-delete/v1`
- `https://aas.local/contracts/memory-replication-policy/v1`
- `https://aas.local/contracts/memory-search/v1`
- `https://aas.local/contracts/memory-search-result/v1`
- `https://aas.local/contracts/memory-embedding-config/v1`
- `https://aas.local/contracts/memory-health/v1`
- `https://aas.local/contracts/memory-ingest/v1`
- `https://aas.local/contracts/memory-ingest-result/v1`
- `https://aas.local/contracts/memory-merge-plan/v1`
- `https://aas.local/contracts/memory-feedback/v1`
- `https://aas.local/contracts/memory-ingestion-policy/v1`
- `https://aas.local/contracts/memory-consolidation-policy/v1`
- `https://aas.local/contracts/memory-consolidate/v1`
- `https://aas.local/contracts/memory-consolidate-result/v1`

## Routing Notes

Control-plane vs data-plane:
- Mesh/Swarm messages are control-plane.
- Hive messages are reliability control-plane for data-plane operations.
- Actual task/event payloads remain data-plane.

Canonical capability addressing:
- Use `capabilityId = "{name}@{version}"`.
- See: `docs/planning/CAPABILITY_ID_AND_ROUTING.md`.

## Bridges and Loop Prevention

Bridges ingest NATS payloads and re-emit them into the in-process EventBus.

Loop/dup prevention:
- Ignore self-published messages by comparing `source.instanceId` to `AAS_INSTANCE_ID`.
- For `aas.events`, `NatsEventSink` skips publishing when source component is
  `nats-events-bridge`.

## Reliability Model

Durable truth is the outbox.
NATS is a fast path.

Rule of thumb:
- If you need "eventual delivery", it must be represented in the outbox.
- If you need "fanout" and can tolerate loss, NATS is sufficient.

For hive messaging:
- Sender:
  - writes outbox entry
  - publishes to NATS
  - retries
- Receiver:
  - dedupes message IDs and/or sequences
  - emits `hive.ack`
- Sender:
  - receives ack
  - advances ack cursor
  - prunes acked outbox entries

## Operational Knobs (partial list)

- `AAS_INSTANCE_ID`
- `AAS_NATS_URL`
- `AAS_NATS_SUBJECT` (default `aas.events`)
- `AAS_HIVE_NATS_SUBJECT` (default `aas.hive`)
- `AAS_EVENTS_NATS_BRIDGE` (default false)
- `AAS_HIVE_NATS_BRIDGE` (default true)
- `AAS_COMM_VALIDATE_INBOUND` / `AAS_COMM_VALIDATE_OUTBOUND`
