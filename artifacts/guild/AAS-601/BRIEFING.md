# Quest Briefing: AAS-601

## NATS Event Bus Integration

**Assignee**: Unassigned
**Status**: Prepared
**Timestamp**: 2026-01-18 02:15 UTC

## Objective
Add low-latency event streaming to mirror EventEnvelope traffic and enable real-time pub/sub for plugins.

## Scope
- Capabilities: event.stream.publish.v1, event.stream.subscribe.v1
- Contracts: event-stream-message.v1, event-subscription.v1
- Plugin: `plugins/event_bus`

## MVP Slice
Publish EventEnvelope events to NATS topics and build a sample subscriber for one plugin.

## Milestones
- M1: Define stream contracts and NATS publisher adapter.
- M2: Subscriber adapter with ack/backpressure.
- M3: JetStream persistence for replay.

## Risks / Dependencies
- Operational overhead and ordering semantics.
- Duplicate delivery handling.

## Notes
- Ensure new contracts are versioned and registered in `contracts/contracts.json`.
