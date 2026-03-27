# Planning and Prompting Protocol (Phase X)

Status: Active draft (implementation-ready)
Owner: AAS planning + orchestration
Scope: AAS and connected repos using Omni-map and Library authority model

## Purpose

Standardize how planning context is discovered, packaged, prompted, and verified so operators can run AI sessions from files instead of manual copy/paste.

## Goals

1. Make planning artifacts easy to find and reuse.
2. Reduce repeated context loading and token waste.
3. Enforce bounded scope, authority order, and fail-closed checks.
4. Support continuation packets (delta-only sessions).

## Canonical source order

When prompt inputs overlap, resolve in this order:

1. `docs/planning/OMNIDIRECTIONAL_VECTORED_BRANCHING_ROADMAP_UNIFIED_INDEX_2026.md`
2. `Library/docs/MASTER_ROADMAP_SYNC.md`
3. `docs/planning/INDEX.md`
4. Lane plans (`LANE_A_*`, `LANE_B_*`, `LANE_C_*`, `LANE_D_*`)
5. Reference-only imported docs

## Standard workflow

1. Intake
   - Define objective, lane, owner, and bounded file scope.
2. Plan
   - Select authoritative docs and required validation commands.
3. Pack
   - Generate a `PromptPacket` JSON and matching prompt markdown from templates.
   - Use `scripts/prompting/build_prompt_packet.py` to automate this.
4. Execute
   - Run AI against the prompt file only (no ad-hoc paste context expansion).
   - Use `scripts/prompting/run_packet.ps1` for building and executing in one flow.
5. Verify
   - Run scope, contract, quality, and drift checks.
6. Continue or stop
   - Publish continuation packet with delta summary, or emit `SAFETY_STOP`.

## Packet contract

Use schema: `docs/planning/prompting/PROMPT_PACKET_SCHEMA_V1.json`

Minimum required fields:

- `packet_id`
- `objective`
- `lane`
- `authorities`
- `file_scope`
- `constraints`
- `validation_commands`
- `output_contract`
- `token_budget`

## Directory conventions

All prompting assets live under `docs/planning/prompting/`.

- `INDEX.md`: fast navigation
- `OPERATOR_QUICKSTART.md`: one-minute usage
- `PROMPT_PACKET_SCHEMA_V1.json`: packet schema
- `TEMPLATE_IMPLEMENTATION_PROMPT.md`: implementation prompt template
- `TEMPLATE_ORCHESTRATOR_PROMPT.md`: orchestrator prompt template
- `TEMPLATE_VERIFIER_PROMPT.md`: independent verification prompt template

Recommended run output location:

- `docs/planning/prompting/packs/YYYY-MM-DD/`

Each run folder should contain:

1. `context_pack.json`
2. `gemini_prompt.md`
3. `operator_card.md`
4. `verification_report.md`

## Safety gates (fail-closed)

Each batch must pass all gates before next batch:

1. Scope gate: changed files are in `file_scope`.
2. Contract gate: schemas and protocol checks pass.
3. Quality gate: tests/lint for touched scope pass.
4. Drift gate: no unintended cross-lane/cross-owner edits.
5. Token gate: continuation includes concise `delta_summary`.

If any gate fails, stop and output:

- `decision: safety_stop`
- `root_cause`
- `minimal_fix_plan`

## Prompt types

1. Implementation: produce changes and verification commands.
2. Orchestrator: coordinate waves and checkpoint discipline.
3. Verifier: independent review with stop/continue decision.

## Success metrics

1. Prompt preparation time under 2 minutes.
2. One-command execution from file pipe.
3. Fewer repeated context loads across sessions.
4. Higher first-pass completion rate for planned work packets.

## Usage note

This protocol complements existing lane planning and Omni-map governance. It does not replace authority, contracts, or release gates.
