# Self-Building Software: Feature Map (Draft)

This doc maps "smart AI features for self-building software" to AAS concepts.

The goal is to adapt useful ideas without breaking AAS invariants:
- kernel/plugin boundaries
- contracts-first communication
- micro-batched execution
- policy-driven memory

## Feature map (idea -> AAS adaptation)

### 1) Natural language app generation

Idea:
- user describes an app in plain English; system generates structure/UI/backend.

AAS adaptation:
- Treat NL app generation as a contract-driven pipeline:
  1) interpret request -> `AppSpec` (structured)
  2) scaffold code -> plugin/module skeletons
  3) validate -> tests + contract checks

Contracts:
- `AppSpec`
- `AppGenerateRequest`
- `AppGenerateResult`

Status:
- Draft contracts exist under `contracts/schema/`:
  - `app-spec.v1.schema.json`
  - `app-generate.v1.schema.json`
  - `app-generate-result.v1.schema.json`

Guardrail:
- always produce a plan and constraints first; code generation is a follow-on.

### 2) Autonomous coding agents

Idea:
- agents write/debug/iterate autonomously.

AAS adaptation:
- Use the existing autonomy loop:
  - `docs/planning/CODEX_AUTONOMY_LOOP.md`
- Keep work micro-batched and auditable (schema validation + tests + trace ids).

### 3) Visual drag-and-drop editors

Idea:
- realtime UI adjustments to AI-generated structures.

AAS adaptation:
- A "builder UI" should not bypass contracts.
- UI should emit structured intents (contracts), not direct code changes.

Planned concept:
- visual editor produces `AppSpec` updates + `MemoryIngest` notes.

### 4) AI-powered database + API setup

Idea:
- AI proposes schema + connects APIs quickly.

AAS adaptation:
- Schema generation must be schema-aware and validated.
- Prefer:
  - contracts for API payloads
  - explicit migration artifacts

Guardrails:
- never invent dependencies without verification
- run security checks for dependencies

### 5) Autonomous testing and refinement (mini-workers)

Idea:
- worker agents interact with the app (click, find bugs), report back.

AAS adaptation:
- Treat workers as test providers that emit structured reports.

Contracts:
- `TestWorkerTask`
- `TestWorkerReport`

Status:
- Draft contracts exist under `contracts/schema/`:
  - `test-worker-task.v1.schema.json`
  - `test-worker-report.v1.schema.json`

### 6) Context-aware code completion

Idea:
- editor-aware completion improves local dev.

AAS adaptation:
- Use it as a productivity tool, not a source of truth.
- Require contract/test gates before accepting changes.

### 7) Multi-agent collaboration

Idea:
- agents specialize (UI/API/DB) and coordinate.

AAS adaptation:
- Align to hive/swarm/mesh:
  - Swarm: role assignment and failover
  - Mesh: capability discovery
  - Hive: reliable execution and persistence

### 8) Immersive audio "gamepacks" (future idea)

Idea:
- Commercial products like "Immerse Gamepack" market spatial audio for specific games.

AAS adaptation (planning only):
- Treat this as an "audio immersion pack" capability class with explicit guardrails.
- Start with a safe advisor mode (no audio capture/injection):
  - detect conflicting spatializers (Windows Sonic / Dolby / headset DSP)
  - recommend sample rate and game-specific tuning knobs
  - document what it will/won't fix (directionality vs mix/volume balance)
- Optional later step: a separate out-of-process spatialization worker for allowed contexts
  using permissive DSP engines (example: Valve Steam Audio).

Guardrails:
- Default to "recommendations only" and one-click rollback.
- Do not stack multiple spatializers (conflict detection + warnings).
- Avoid anti-cheat risk by keeping any DSP work out-of-process and opt-in.

## Tool notes (non-prescriptive)

The listed products (Cursor/Create.xyz/Softr/OutSystems/etc.) are examples.
For AAS planning, focus on capabilities:
- IDE assist
- codegen CLI
- orchestration loop
- test-worker automation

## Suggested next steps (drafting)

1) Add "coding agent challenges" doc (guardrails/checklists).
2) Add "tool selection matrix" doc (capability-based).
3) Draft `AppSpec` and `TestWorkerReport` contracts (micro-batches).
