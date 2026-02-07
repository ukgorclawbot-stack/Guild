# Control-Plane Topic Registry (Draft)

This registry is a quick lookup for control-plane message conventions.

It maps:
- `kind/topic` -> payload `$id` -> schema file -> example files

Notes:
- This is a planning artifact (kept in sync manually).
- Payload examples are `*.example.json`.
- Envelope wrappers are `contracts/examples/control-plane/*.sample.json`.

## Mesh

| Kind | Topic | Payload $id | Schema | Payload Example | Envelope Example |
|---|---|---|---|---|---|
| `mesh` | `mesh.capability.advertise.v1` | `https://aas.local/contracts/mesh-capability-advertisement/v1` | `contracts/schema/mesh-capability-advertisement.v1.schema.json` | `contracts/examples/mesh-capability-advertisement.v1.example.json` | `contracts/examples/control-plane/mesh.capability.advertise.event-envelope.v1.sample.json` |

## Swarm

| Kind | Topic | Payload $id | Schema | Payload Example | Envelope Example |
|---|---|---|---|---|---|
| `swarm` | `swarm.membership.heartbeat.v1` | `https://aas.local/contracts/swarm-membership-heartbeat/v1` | `contracts/schema/swarm-membership-heartbeat.v1.schema.json` | `contracts/examples/swarm-membership-heartbeat.v1.example.json` | `contracts/examples/control-plane/swarm.membership.heartbeat.event-envelope.v1.sample.json` |
| `swarm` | `swarm.provider.assignment.v1` | `https://aas.local/contracts/swarm-provider-assignment/v1` | `contracts/schema/swarm-provider-assignment.v1.schema.json` | `contracts/examples/swarm-provider-assignment.v1.example.json` | `contracts/examples/control-plane/swarm.provider.assignment.event-envelope.v1.sample.json` |

## Memory

| Kind | Topic | Payload $id | Schema | Payload Example | Envelope Example |
|---|---|---|---|---|---|
| `memory` | `memory.upsert.v1` | `https://aas.local/contracts/memory-upsert/v1` | `contracts/schema/memory-upsert.v1.schema.json` | `contracts/examples/memory-upsert.v1.example.json` | `contracts/examples/control-plane/memory.upsert.event-envelope.v1.sample.json` |
| `memory` | `memory.query.v1` | `https://aas.local/contracts/memory-query/v1` | `contracts/schema/memory-query.v1.schema.json` | `contracts/examples/memory-query.v1.example.json` | `contracts/examples/control-plane/memory.query.event-envelope.v1.sample.json` |
| `memory` | `memory.query.result.v1` | `https://aas.local/contracts/memory-query-result/v1` | `contracts/schema/memory-query-result.v1.schema.json` | `contracts/examples/memory-query-result.v1.example.json` | `contracts/examples/control-plane/memory.query.result.event-envelope.v1.sample.json` |
| `memory` | `memory.error.v1` | `https://aas.local/contracts/memory-error/v1` | `contracts/schema/memory-error.v1.schema.json` | `contracts/examples/memory-error.v1.example.json` | `contracts/examples/control-plane/memory.error.event-envelope.v1.sample.json` |
| `memory` | `memory.delete.v1` | `https://aas.local/contracts/memory-delete/v1` | `contracts/schema/memory-delete.v1.schema.json` | `contracts/examples/memory-delete.v1.example.json` | `contracts/examples/control-plane/memory.delete.event-envelope.v1.sample.json` |
| `memory` | `memory.ingest.v1` | `https://aas.local/contracts/memory-ingest/v1` | `contracts/schema/memory-ingest.v1.schema.json` | `contracts/examples/memory-ingest.v1.example.json` | `contracts/examples/control-plane/memory.ingest.event-envelope.v1.sample.json` |
| `memory` | `memory.ingest.result.v1` | `https://aas.local/contracts/memory-ingest-result/v1` | `contracts/schema/memory-ingest-result.v1.schema.json` | `contracts/examples/memory-ingest-result.v1.example.json` | `contracts/examples/control-plane/memory.ingest.result.event-envelope.v1.sample.json` |
| `memory` | `memory.merge.plan.v1` | `https://aas.local/contracts/memory-merge-plan/v1` | `contracts/schema/memory-merge-plan.v1.schema.json` | `contracts/examples/memory-merge-plan.v1.example.json` | `contracts/examples/control-plane/memory.merge.plan.event-envelope.v1.sample.json` |
| `memory` | `memory.feedback.v1` | `https://aas.local/contracts/memory-feedback/v1` | `contracts/schema/memory-feedback.v1.schema.json` | `contracts/examples/memory-feedback.v1.example.json` | `contracts/examples/control-plane/memory.feedback.event-envelope.v1.sample.json` |
| `memory` | `memory.ingestion.policy.v1` | `https://aas.local/contracts/memory-ingestion-policy/v1` | `contracts/schema/memory-ingestion-policy.v1.schema.json` | `contracts/examples/memory-ingestion-policy.v1.example.json` | `contracts/examples/control-plane/memory.ingestion.policy.event-envelope.v1.sample.json` |
| `memory` | `memory.replication.policy.v1` | `https://aas.local/contracts/memory-replication-policy/v1` | `contracts/schema/memory-replication-policy.v1.schema.json` | `contracts/examples/memory-replication-policy.v1.example.json` | `contracts/examples/control-plane/memory.replication.policy.event-envelope.v1.sample.json` |
| `memory` | `memory.consolidation.policy.v1` | `https://aas.local/contracts/memory-consolidation-policy/v1` | `contracts/schema/memory-consolidation-policy.v1.schema.json` | `contracts/examples/memory-consolidation-policy.v1.example.json` | `contracts/examples/control-plane/memory.consolidation.policy.event-envelope.v1.sample.json` |
| `memory` | `memory.consolidate.v1` | `https://aas.local/contracts/memory-consolidate/v1` | `contracts/schema/memory-consolidate.v1.schema.json` | `contracts/examples/memory-consolidate.v1.example.json` | `contracts/examples/control-plane/memory.consolidate.event-envelope.v1.sample.json` |
| `memory` | `memory.consolidate.result.v1` | `https://aas.local/contracts/memory-consolidate-result/v1` | `contracts/schema/memory-consolidate-result.v1.schema.json` | `contracts/examples/memory-consolidate-result.v1.example.json` | `contracts/examples/control-plane/memory.consolidate.result.event-envelope.v1.sample.json` |
| `memory` | `memory.search.v1` | `https://aas.local/contracts/memory-search/v1` | `contracts/schema/memory-search.v1.schema.json` | `contracts/examples/memory-search.v1.example.json` | `contracts/examples/control-plane/memory.search.event-envelope.v1.sample.json` |
| `memory` | `memory.search.result.v1` | `https://aas.local/contracts/memory-search-result/v1` | `contracts/schema/memory-search-result.v1.schema.json` | `contracts/examples/memory-search-result.v1.example.json` | `contracts/examples/control-plane/memory.search.result.event-envelope.v1.sample.json` |
| `memory` | `memory.embedding.config.v1` | `https://aas.local/contracts/memory-embedding-config/v1` | `contracts/schema/memory-embedding-config.v1.schema.json` | `contracts/examples/memory-embedding-config.v1.example.json` | `contracts/examples/control-plane/memory.embedding.config.event-envelope.v1.sample.json` |
| `memory` | `memory.health.v1` | `https://aas.local/contracts/memory-health/v1` | `contracts/schema/memory-health.v1.schema.json` | `contracts/examples/memory-health.v1.example.json` | `contracts/examples/control-plane/memory.health.event-envelope.v1.sample.json` |

## Ops

| Kind | Topic | Payload $id | Schema | Payload Example | Envelope Example |
|---|---|---|---|---|---|
| `ops` | `ops.resource.snapshot.v1` | `https://aas.local/contracts/resource-snapshot/v1` | `contracts/schema/resource-snapshot.v1.schema.json` | `contracts/examples/resource-snapshot.v1.example.json` | `contracts/examples/control-plane/ops.resource.snapshot.event-envelope.v1.sample.json` |
| `ops` | `ops.resource.route.v1` | `https://aas.local/contracts/resource-routing-decision/v1` | `contracts/schema/resource-routing-decision.v1.schema.json` | `contracts/examples/resource-routing-decision.v1.example.json` | `contracts/examples/control-plane/ops.resource.route.event-envelope.v1.sample.json` |
| `ops` | `ops.resource.policy.v1` | `https://aas.local/contracts/resource-routing-policy/v1` | `contracts/schema/resource-routing-policy.v1.schema.json` | `contracts/examples/resource-routing-policy.v1.example.json` | `contracts/examples/control-plane/ops.resource.policy.event-envelope.v1.sample.json` |
| `ops` | `ops.config.snapshot.v1` | `https://aas.local/contracts/config-snapshot/v1` | `contracts/schema/config-snapshot.v1.schema.json` | `contracts/examples/config-snapshot.v1.example.json` | `contracts/examples/control-plane/ops.config.snapshot.event-envelope.v1.sample.json` |
| `ops` | `ops.drift.signal.v1` | `https://aas.local/contracts/drift-signal/v1` | `contracts/schema/drift-signal.v1.schema.json` | `contracts/examples/drift-signal.v1.example.json` | `contracts/examples/control-plane/ops.drift.signal.event-envelope.v1.sample.json` |
| `ops` | `ops.intervention.v1` | `https://aas.local/contracts/ops-intervention/v1` | `contracts/schema/ops-intervention.v1.schema.json` | `contracts/examples/ops-intervention.v1.example.json` | `contracts/examples/control-plane/ops.intervention.event-envelope.v1.sample.json` |
| `ops` | `ops.intervention.result.v1` | `https://aas.local/contracts/ops-intervention-result/v1` | `contracts/schema/ops-intervention-result.v1.schema.json` | `contracts/examples/ops-intervention-result.v1.example.json` | `contracts/examples/control-plane/ops.intervention.result.event-envelope.v1.sample.json` |
| `ops` | `ops.weekly.digest.v1` | `https://aas.local/contracts/weekly-digest/v1` | `contracts/schema/weekly-digest.v1.schema.json` | `contracts/examples/weekly-digest.v1.example.json` | `contracts/examples/control-plane/ops.weekly.digest.event-envelope.v1.sample.json` |

## Research

| Kind | Topic | Payload $id | Schema | Payload Example | Envelope Example |
|---|---|---|---|---|---|
| `research` | `research.discovery.v1` | `https://aas.local/contracts/research-discovery-request/v1` | `contracts/schema/research-discovery-request.v1.schema.json` | `contracts/examples/research-discovery-request.v1.example.json` | `contracts/examples/control-plane/research.discovery.event-envelope.v1.sample.json` |
| `research` | `research.discovery.result.v1` | `https://aas.local/contracts/research-discovery-result/v1` | `contracts/schema/research-discovery-result.v1.schema.json` | `contracts/examples/research-discovery-result.v1.example.json` | `contracts/examples/control-plane/research.discovery.result.event-envelope.v1.sample.json` |
| `research` | `research.analyze.result.v1` | `https://aas.local/contracts/research-analysis-result/v1` | `contracts/schema/research-analysis-result.v1.schema.json` | `contracts/examples/research-analysis-result.v1.example.json` | `contracts/examples/control-plane/research.analyze.result.event-envelope.v1.sample.json` |
| `research` | `research.integrate.result.v1` | `https://aas.local/contracts/integration-plan/v1` | `contracts/schema/integration-plan.v1.schema.json` | `contracts/examples/integration-plan.v1.example.json` | `contracts/examples/control-plane/research.integrate.result.event-envelope.v1.sample.json` |
| `research` | `research.scaffold.v1` | `https://aas.local/contracts/scaffold-request/v1` | `contracts/schema/scaffold-request.v1.schema.json` | `contracts/examples/scaffold-request.v1.example.json` | `contracts/examples/control-plane/research.scaffold.event-envelope.v1.sample.json` |
| `research` | `research.scaffold.result.v1` | `https://aas.local/contracts/scaffold-result/v1` | `contracts/schema/scaffold-result.v1.schema.json` | `contracts/examples/scaffold-result.v1.example.json` | `contracts/examples/control-plane/research.scaffold.result.event-envelope.v1.sample.json` |

## UX

| Kind | Topic | Payload $id | Schema | Payload Example | Envelope Example |
|---|---|---|---|---|---|
| `ux` | `ux.persona.directive.v1` | `https://aas.local/contracts/persona-directive/v1` | `contracts/schema/persona-directive.v1.schema.json` | `contracts/examples/persona-directive.v1.example.json` | `contracts/examples/control-plane/ux.persona.directive.event-envelope.v1.sample.json` |

## Builder

| Kind | Topic | Payload $id | Schema | Payload Example | Envelope Example |
|---|---|---|---|---|---|
| `builder` | `builder.app.generate.v1` | `https://aas.local/contracts/app-generate/v1` | `contracts/schema/app-generate.v1.schema.json` | `contracts/examples/app-generate.v1.example.json` | `contracts/examples/control-plane/builder.app.generate.event-envelope.v1.sample.json` |
| `builder` | `builder.app.generate.result.v1` | `https://aas.local/contracts/app-generate-result/v1` | `contracts/schema/app-generate-result.v1.schema.json` | `contracts/examples/app-generate-result.v1.example.json` | `contracts/examples/control-plane/builder.app.generate.result.event-envelope.v1.sample.json` |

## QA

| Kind | Topic | Payload $id | Schema | Payload Example | Envelope Example |
|---|---|---|---|---|---|
| `qa` | `qa.testworker.task.v1` | `https://aas.local/contracts/test-worker-task/v1` | `contracts/schema/test-worker-task.v1.schema.json` | `contracts/examples/test-worker-task.v1.example.json` | `contracts/examples/control-plane/qa.testworker.task.event-envelope.v1.sample.json` |
| `qa` | `qa.testworker.report.v1` | `https://aas.local/contracts/test-worker-report/v1` | `contracts/schema/test-worker-report.v1.schema.json` | `contracts/examples/test-worker-report.v1.example.json` | `contracts/examples/control-plane/qa.testworker.report.event-envelope.v1.sample.json` |
