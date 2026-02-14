# GuildTray Agent Guide

## Scope
This file defines default operating behavior for IDE agents working inside `GuildTray`.

## Primary Goals
1. Keep operations repo-local and low-overhead.
2. Preserve deterministic handoff I/O behavior.
3. Keep protocol and manifest updates synchronized.

## Search and CPU Guardrails
1. Do not recursively scan the full SuperProject from this repo.
2. Use `rg` with explicit paths (`GuildTray/*.cs`, `GuildTray/docs`, `GuildTray/protocols`) and honor `GuildTray/.rgignore`.
3. Avoid repeated broad globs in loops; prefer targeted queries.
4. Treat `bin/`, `obj/`, and `artifacts/` as generated data unless explicitly requested.

## Runtime I/O Contract
GuildTray resolves runtime paths from `aas-hive.json`:
1. `artifacts/handoff/to_codex`
2. `artifacts/handoff/from_codex`
3. `artifacts/handoff/reports`
4. `artifacts/handoff/logs`
5. `artifacts/hives/guildtray/*` for hub lanes

## Protocol Sources of Truth
1. `GuildTray/protocols/HUB_IO_NETWORK.md`
2. `GuildTray/protocols/AGENT_INTEROP_V1.md`
3. `GuildTray/docs/REPO_PROTOCOL.md`

If protocol content changes, update lock files in parent repo:
1. `bash scripts/check_guildtray_protocol_lock.sh --update-lock`
2. `bash scripts/check_guildtray_protocol_lock.sh`

## Manifest Sources of Truth
1. `GuildTray/aas-module.json`
2. `GuildTray/aas-hive.json`
3. `GuildTray/RuntimePaths.cs` must stay compatible with both manifests.

## Validation Workflow
From `AaroneousAutomationSuite` root:
1. `bash scripts/check_guildtray_protocol_lock.sh`
2. `bash scripts/check_guild_guardrails.sh --emit-json artifacts/interop/guild_guardrails_status.json`
3. `bash scripts/check_guild_guardrails_status_contract.sh --require-artifact`
