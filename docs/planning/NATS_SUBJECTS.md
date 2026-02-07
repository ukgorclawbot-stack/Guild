# NATS Subject Conventions (Draft)

This doc defines subject naming conventions and recommended defaults.

Guiding principle:
- Prefer a single subject (`aas.events`) until separation is proven necessary.

## Current Subjects

General events:
- Subject: `aas.events`
- Config: `AAS_NATS_SUBJECT`

Hive reliability:
- Subject prefix: `aas.hive`
- Config: `AAS_HIVE_NATS_SUBJECT`
- Typical sub-subjects:
  - `aas.hive.msg`
  - `aas.hive.ack`

## Phase 4/5 Control-plane Subjects

### Option A (Recommended): Reuse `aas.events`

Publish Mesh/Swarm messages to `aas.events`.

Routing is performed by envelope fields:
- `kind`: `mesh` or `swarm`
- `topic`: versioned topic strings

Benefits:
- No new infrastructure wiring.
- Existing event bridge/sink patterns remain unchanged.

### Option B (Future): Dedicated subjects

When control-plane traffic becomes noisy, split subjects:
- Mesh: `aas.mesh`
- Swarm: `aas.swarm`

Implications:
- Add sinks/bridges for these subjects (or subscribe with wildcards).
- Decide whether these subjects also carry `EventEnvelope` or a dedicated
  control-plane envelope.

## Topic Table (Proposed)

These topics are stable identifiers used inside the universal envelope.

Mesh:
- `mesh.capability.advertise.v1`

Swarm:
- `swarm.membership.heartbeat.v1`
- `swarm.provider.assignment.v1`

## Subscriptions

Recommended subscriber strategy:
- Subscribe to `aas.events` and filter by `kind/topic`.

If using dedicated subjects:
- Subscribe to `aas.events`, `aas.mesh`, and `aas.swarm`.
- Keep filtering by `kind/topic` to prevent accidental loops.

## Loop Prevention Notes

Self-ignore behavior should always apply:
- Ignore messages whose `source.instanceId == AAS_INSTANCE_ID`.

If bridges re-emit to the in-proc bus, ensure sinks do not re-publish the same
message (either by source component tagging or id dedupe).
