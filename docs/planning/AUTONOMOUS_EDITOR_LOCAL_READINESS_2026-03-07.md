# Autonomous Editor Local Readiness Evaluation (2026-03-07)

## Scope

Evaluation of whether the local stack already contains the required components for a full autonomous editor mode with parallel execution and multi-provider model usage (including Gemini + GitHub Student/Copilot surface).

Checklist evaluated:

1. Control plane
2. Worker pool / worktrees
3. Model router
4. Tool layer
5. Merge gates
6. Budget / quota controls
7. Guardrails

## Executive Summary

Overall status: **Partial readiness**.

- Core primitives exist across `AaroneousAutomationSuite/` and `_external/opencode/`.
- Parallel work, worktree isolation, tool execution, provider integrations, and safety guardrails are present.
- The main gaps are **cross-component integration and policy wiring** (especially dynamic model routing + budget/quota enforcement + merge gate hard requirements).

## Capability Matrix

| Capability | Status | Evidence | Notes |
|---|---|---|---|
| Control plane | **Partial** | `_external/opencode/packages/opencode/src/server/server.ts`, `AaroneousAutomationSuite/uaf/orchestrator.py`, `AaroneousAutomationSuite/scripts/guild_idle_scheduler.py` | Strong APIs and orchestration primitives exist, but not yet one unified end-to-end control plane for queue -> route -> execute -> gate -> merge. |
| Worker pool / worktrees | **Present** | `AaroneousAutomationSuite/scripts/guild_idle_scheduler.py` (slot-based scheduling + per-slot worktrees), `_external/opencode/packages/opencode/src/worktree/index.ts`, `_external/opencode/packages/opencode/src/server/routes/experimental.ts` | Parallel slot execution and worktree lifecycle are already implemented. |
| Model router | **Partial** | `_external/opencode/packages/opencode/src/provider/provider.ts`, `AaroneousAutomationSuite/tools/opencode_adapter/opencode_adapter.py`, `AaroneousAutomationSuite/tools/opencode_autopilot/autopilot.py`, `AaroneousAutomationSuite/uaf/cloud_delegates.py` | Multi-provider support exists (OpenAI/Anthropic/Gemini/Copilot ecosystems), but runtime routing is mostly static/fallback-based rather than policy-driven with live budget/latency awareness. |
| Tool layer | **Present** | `_external/opencode/packages/opencode/src/tool/batch.ts`, `_external/opencode/packages/opencode/src/server/routes/experimental.ts`, `AaroneousAutomationSuite/tools/opencode_autopilot/autopilot.py` | Rich built-in tool execution and parallel batch calls are available. |
| Merge gates (tests/lint/contracts) | **Partial** | `AaroneousAutomationSuite/tools/opencode_autopilot/autopilot.py` (`acceptance_gate` execution), `AaroneousAutomationSuite/eng/validate-contracts.ps1` | Gate hooks exist and work, but not enforced as a centralized required merge policy across all autonomous runs. |
| Budget / quota | **Partial** | `AaroneousAutomationSuite/uaf/cloud_delegates.py` (cost metadata), `AaroneousAutomationSuite/uaf/api_gateway.py` (rate limiter), `AaroneousAutomationSuite/uaf/multi_tenancy.py` (tenant quotas) | Building blocks exist, but they are not fully wired into scheduling/routing decisions for autopilot and task claiming. |
| Guardrails | **Present** | `AaroneousAutomationSuite/tools/opencode_autopilot/autopilot.py`, `AaroneousAutomationSuite/scripts/guild_idle_scheduler.py`, `AaroneousAutomationSuite/docs/AGENTS.md` | Protected branch refusal, clean-worktree checks, path allow/deny, patch-size/file-count bounds, pause/stop semantics, slot locks, and repo-scoped policy are in place. |

## Detailed Notes by Area

### 1) Control Plane

What exists:

- Opencode server already exposes core operational routes (sessions, providers, tools, events, pty, experimental worktrees).
- UAF orchestrator exists as a normalized delegate wrapper with optional cloud delegates and cache.
- Guild scheduler can claim queued tasks and run autonomous loops unattended.

What is missing for “full auto”:

- A single canonical runtime path that all autonomous jobs follow (instead of multiple partially overlapping entry points).

### 2) Worker Pool / Worktrees

What exists:

- Slot-based scheduler state and claim/resume flow.
- Per-slot git worktree preparation and cleanliness checks.
- Opencode worktree create/remove/reset APIs with event emission.

Assessment:

- This requirement is effectively satisfied for local parallelism.

### 3) Model Router

What exists:

- Extensive provider/model registry in opencode.
- Cloud delegates for OpenAI/Anthropic/Gemini with per-request metadata.
- Fallback chain support in adapter.

Gap:

- Router policy is not yet centralized around explicit objectives like:
  - “cheap-first unless quality-required”
  - hard budget ceilings
  - dynamic fallback based on rate limit/error/latency.

### 4) Tool Layer

What exists:

- Built-in command/tool surfaces and parallel batch tool execution.
- Autopilot execution backends and acceptance gate execution.

Assessment:

- Tooling capability is sufficient for autonomous execution.

### 5) Merge Gates

What exists:

- Acceptance gate command list in autopilot state.
- Contract validation script exists and can be used in the gate list.

Gap:

- No single required/standardized “must pass before merge” policy automatically attached to all autonomous branches/PRs.

### 6) Budget / Quota

What exists:

- Cost estimates in delegate metadata.
- Token-bucket/API rate limiting and tenant quota checks in UAF components.

Gap:

- Not yet connected as hard controls in task scheduler and model selection loops.

### 7) Guardrails

What exists:

- Strong execution safety checks in autopilot and scheduler.
- Approval manager exists for gate decisions (`AaroneousAutomationSuite/core/approval_manager.py`).
- Repo-scoped output policy has been codified in AGENTS docs.

Assessment:

- Baseline guardrail posture is good.

## Priority Gap Closure (Recommended Sequence)

1. **Unify runtime path (P0)**
   - Define one canonical control flow (task claim -> route -> execute -> gate -> report).
   - Keep existing components; reduce duplicate entry paths.

2. **Introduce policy-driven model router (P0)**
   - Add a routing policy contract (cost cap, provider preference, fallback order, latency target).
   - Include explicit profile for Gemini + GitHub Copilot surface.

3. **Wire budget/quota into execution decisions (P0)**
   - Enforce hard stop/degrade behavior when spend/rate thresholds are hit.
   - Persist per-run and per-day spend ledger.

4. **Standardize merge gates (P1)**
   - Define mandatory gate bundle (lint/type/test/contracts) for autonomous branches.
   - Fail-closed before merge action.

5. **Add readiness telemetry and KPI dashboard (P1)**
   - Track: task throughput, success rate, rollback/pause rate, median cycle time, cost per accepted change.

## Bottom Line

You already have most of the hard primitives locally.

The stack is **close**, but not yet “all pieces fully integrated.” The missing work is mostly **control-plane integration + policy enforcement**, not greenfield feature creation.
