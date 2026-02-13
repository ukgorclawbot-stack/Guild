# Agent Repo Interop Protocol (ARIP)

Status: Draft v0.1
Audience: IDE agents and orchestration tooling across AAS repos

## Purpose

Define a shared, low-friction protocol for multi-agent per-repo operations across
Kiro, VS Code, OpenCode, Sixth, LM Studio, and related automation.

Primary goals:
- Keep agents synchronized without opening one giant workspace.
- Reduce redundant indexing/search fan-out and avoid rg.exe CPU storms.
- Preserve reverse compatibility as the protocol evolves.

## Compatibility Principles

1. Backward-read compatibility: consumers must ignore unknown fields.
2. Forward-write compatibility: producers only add fields in minor versions.
3. Breaking changes require a major protocol version and explicit migration notes.
4. Every message includes `schema_version`.

## Schema Registry

Canonical ARIP session envelope contract:

- Schema: `contracts/schema/agent-repo-interop-envelope.v1.schema.json`
- Example: `contracts/examples/agent-repo-interop-envelope.v1.example.json`
- Registry entry: `contracts/contracts.json` (`AgentRepoInteropEnvelope`)

Validation guidance:

1. Producers should emit envelopes that satisfy the registered schema.
2. Consumers should validate required fields and ignore unknown additive fields.
3. Any breaking field-shape changes require a new schema version/id.

## Repo-Scoped Operation Model

Per task, an agent operates in one primary repo and optional neighbors.

- `primary_repo`: repo where writes are expected.
- `read_repos`: adjacent repos allowed for context reads.
- `write_repos`: explicit allowlist for writes (default: primary only).

Default safety rule:
- If a repo is not listed in `write_repos`, treat it as read-only.

## Session Envelope

Each active agent session should emit a minimal envelope:

```json
{
  "schema_version": "0.1",
  "session_id": "sess-20260213-0115-abc123",
  "agent": {
    "name": "opencode",
    "model": "openai/gpt-5.3-codex",
    "host": "vscode"
  },
  "workspace": {
    "primary_repo": "AaroneousAutomationSuite",
    "read_repos": ["Maelstrom", "Merlin"],
    "write_repos": ["AaroneousAutomationSuite"],
    "session_tag": "coding"
  },
  "resource_mode": {
    "routing": "local",
    "fallback_model": "gpt-4o-mini",
    "rg_governor": true,
    "adaptive_watch": true,
    "gpu_offload_intent": 42.8,
    "focus_window_active": true
  },
  "metrics": {
    "cpu_percent": 62.0,
    "memory_percent": 61.8,
    "gpu_percent": 8.0,
    "gpu_memory_percent": 50.1,
    "ide_cpu_percent": 14.0
  },
  "timestamps": {
    "started_at": "2026-02-13T01:15:00",
    "updated_at": "2026-02-13T01:20:00"
  }
}
```

## Handoff Contract

Handoffs should include these sections in order:

1. Runtime state (guards, routing, loaded model, adaptive watch status).
2. Active command source (scheduler vs startup fallback and exact command).
3. Next commands (copy/paste ready).
4. Risks and blocked items.
5. Last verified timestamp.

Recommended file location:
- `docs/HANDOFF_WORKSPACE_PERFORMANCE.md` for resource/routing state.

## Load-Safe Search Contract

To avoid excessive CPU from broad scans:

1. Prefer indexed search for broad queries:
   - `pwsh scripts/workspace/search_indexed.ps1 -Query "..."`
2. Use local rg wrapper for focused queries:
   - `pwsh scripts/workspace/search_local.ps1 -Query "..."`
3. Keep watch governor enabled in normal coding sessions.
4. Do not trigger parallel broad scans across all repos by default.

## Resource Posture Defaults

When CPU/RAM run high while GPU remains underutilized, default automation should:

1. Keep continuous adaptive watch enabled.
2. Prefer GPU-offload-friendly local profiles when CPU is high but memory is below critical.
3. Escalate to cloud-first only when memory crosses critical thresholds or protections trigger.
4. Require no manual profile switching during normal sessions.

## Agent Coordination Events

Standard event names:
- `session.started`
- `session.updated`
- `handoff.published`
- `task.claimed`
- `task.handoff`
- `task.blocked`
- `session.stopped`

Event payload rules:
- Include `session_id`, `primary_repo`, and `schema_version`.
- Include only repo-relative paths for changed files.
- Avoid full command output dumps; attach summary + artifact path.

## Minimal Artifact Paths

Use stable paths to reduce fragmentation:
- Runtime status: `artifacts/agentic_resource_status.json`
- Session envelope (auto-written on apply/adaptive cycles): `artifacts/agent_session_envelope.json`
- Adaptive watch state (polling + pressure snapshot): `artifacts/agentic_auto_watch.state.json`
- Adaptive watch history (rolling tuner input): `artifacts/agentic_auto_watch.history.jsonl`
- Adaptive watch logs:
  - `artifacts/agentic_auto_watch.out.log`
  - `artifacts/agentic_auto_watch.err.log`
- Diagnostic captures: `artifacts/diagnostics/`

## Security and Courtesy Rules

1. Never modify startup/scheduler commands without recording the exact new command.
2. Never remove active guards unless explicitly requested.
3. Prefer additive documentation updates over replacing historical context.
4. Keep commands deterministic and copy/paste ready.

## Versioning Plan

- `0.x`: fast iteration while validating field shapes and workflows.
- `1.0`: freeze required fields and publish migration guide.
- `1.x`: additive fields only; no breaking removals.

## Immediate Adoption Checklist

1. Use this envelope for all new session/handoff updates.
2. Keep primary-repo write scoping explicit in every handoff.
3. Keep adaptive watch + rg governor status in every runtime snapshot.
4. Record exact startup fallback command after installer runs.
5. Use `pwsh scripts/agentic_health.ps1` as the default single-line readiness check.
6. Use adaptive watch state to confirm polling behavior before tuning thresholds.
7. Wait for tuner warm-up sample minimum before evaluating auto-tuned threshold changes.
8. Keep watch history retention bounded to avoid artifact growth over long-running sessions.
