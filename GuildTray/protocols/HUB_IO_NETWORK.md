# GuildTray Hub I/O Network

Protocol Version: `1.0.0`
Contract ID: `guildtray-hub-io-network`

## Purpose
Define GuildTray-owned input/output lanes on top of AAS hub communication primitives.

## Transport Stack
1. `event_bus`: low-latency in-process signaling.
2. `outbox`: durable replay and ACK-aware delivery state.
3. `nats`: cross-process and cross-repo propagation.

## Topic Policy
1. Primary inbound topic namespace: `guildtray.inbox.*`
2. Primary outbound topic namespace: `guildtray.outbox.*`
3. Status and heartbeat namespace: `guildtray.status.*`
4. Subject prefix for NATS routing: `aas.hive.guildtray`

## Envelope Requirements
1. Use universal envelope fields (`schemaName`, `schemaVersion`, `kind`, `topic`).
2. Include `message_id`, `module_id`, and `sequence` for dedupe and replay.
3. Preserve `trace_id` and `correlation_id` across adapters and bridges.
4. Set `require_ack=true` for state-changing commands.

## Storage and Replay
1. Hive storage root: `artifacts/hives/guildtray`
2. Durable outbox path: `artifacts/hives/guildtray/outbox`
3. Inbound lane path: `artifacts/hives/guildtray/inbox`
4. Status lane path: `artifacts/hives/guildtray/status`

## Compatibility
1. Keep all new event types additive.
2. Do not remove or rename existing event types without a deprecation window.
3. Consumers should ignore unknown payload fields.
