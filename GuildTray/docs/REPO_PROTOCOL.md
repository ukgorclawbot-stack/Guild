# GuildTray Repo Protocol

## Scope
This document defines how agents and tools should operate inside `GuildTray` so the tray remains low-overhead, deterministic, and aligned with the AAS hub contracts.

Repo-local agent defaults are in `GuildTray/AGENTS.md`.

## Canonical Protocols
GuildTray now has repo-owned protocol docs:

1. `protocols/HUB_IO_NETWORK.md`: hub-facing transport, topic, and storage policy.
2. `protocols/AGENT_INTEROP_V1.md`: per-repo agent request/response envelope compatibility.

When protocol behavior changes, update those files first, then update this summary.

## Runtime Channels
GuildTray uses these handoff directories by default (from `aas-hive.json`):

1. `artifacts/handoff/to_codex`: outbound prompts to coding agents.
2. `artifacts/handoff/from_codex`: inbound results from coding agents.
3. `artifacts/handoff/reports`: generated reports and API outputs.
4. `artifacts/handoff/logs`: tray runtime logs.

GuildTray also reserves hive storage lanes:

1. `artifacts/hives/guildtray/inbox`
2. `artifacts/hives/guildtray/outbox`
3. `artifacts/hives/guildtray/status`

## Plugin Allowance
GuildTray plugin paths are declared in `aas-module.json`:

1. `plugins`

Guidelines:

1. Treat plugins as optional adapters; core tray UX must still run without plugin load.
2. Keep plugin logic isolated from handoff watcher internals.
3. Prefer additive plugin contracts over mutable behavior in core handlers.

## Agent Operating Rules
1. Prefer repo-local execution. Do not recursively scan the full SuperProject from this module.
2. Use `rg` only against source/docs and respect `.rgignore`.
3. Treat `bin/`, `obj/`, and `artifacts/` as generated/runtime data unless explicitly targeted.
4. Prefer filesystem events + debounce over directory polling loops.
5. Keep polling intervals conservative (minimum 5 seconds) unless faster feedback is required.

## File Handoff Contract
1. Producers write complete files atomically where possible (temp file then rename).
2. Consumers ignore transient files (`*.tmp`, `*.partial`, swap files) and debounce events.
3. Consumers suppress duplicate notifications for unchanged latest files.
4. Results should be markdown or text with UTC timestamps for traceability.

## Inter-Repo Collaboration
1. Keep repo-specific protocol changes in this repo under `protocols/` and `docs/`.
2. If cross-repo contracts change, update upstream orchestrator docs and link the commit in PR notes.
3. Use absolute or repo-relative paths in automation instructions so IDE agents can execute without assumptions.

## Baseline Reliability Checklist
1. No token or secret material stored in plain text.
2. Network calls use explicit timeouts and bounded retries/backoff.
3. UI-triggered async actions create fresh cancellation scopes per action.
4. Error states surface to tray notifications and logs.
