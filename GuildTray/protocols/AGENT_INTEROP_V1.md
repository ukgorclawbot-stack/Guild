# Agent Interop Protocol V1

Protocol Version: `1.0.0`
Contract ID: `guildtray-agent-interop-v1`

This repo adopts the AAS inter-repo protocol baseline for deterministic multi-agent operations.

## Version
1. Protocol version: `1.0.0`
2. Repo: `GuildTray`

## Core Request Fields
1. `protocol_version`
2. `operation_id`
3. `request_id`
4. `source_repo`
5. `target_repo`
6. `initiator`
7. `intent`
8. `constraints`
9. `expected_outputs`
10. `timeout_sec`
11. `created_at_utc`

## Core Response Fields
1. `protocol_version`
2. `operation_id`
3. `request_id`
4. `ack`
5. `status`
6. `message`
7. `artifacts`
8. `updated_at_utc`

## Status Enum
1. `acknowledged`
2. `in_progress`
3. `blocked`
4. `completed`
5. `failed`
6. `cancelled`

## Compatibility
1. Major version changes are breaking.
2. Minor changes must be additive.
3. Unknown fields should be ignored, not rejected.

## Artifact Location Convention
1. Response artifacts should use safe repo-relative paths rooted under `GuildTray/`.
2. Handoff artifacts should remain under `artifacts/handoff/`.
3. Hive transport artifacts should remain under `artifacts/hives/guildtray/`.
