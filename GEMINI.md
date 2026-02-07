# Gemini Context (AAS)

This file is a lightweight context pack for "AI on Google Search" / Gemini
workflows.

It mirrors `.codex-rules.md` but is written for Gemini-style usage:
- large context window
- plan-first prompting
- single-action prompts

## Project overview

AaroneousAutomationSuite (AAS) is a hub + plugin architecture with strict
kernel/plugin boundaries.

Core directions:
- Out-of-process plugins by default.
- Universal communication envelopes and contracts.
- Tiered memory (contextual + shared), policy-driven ingestion and replication.

## Repo conventions

Contracts:
- JSON Schemas in `contracts/schema/`
- Examples in `contracts/examples/`
- Universal envelope fields:
  - `kind`, `topic`, `message_id`, `trace_id`, `emitted_utc`

Memory layer:
- Key/value addressing: `scope`, `namespace`, `key`
- Prefer `MemoryIngest` + `MemoryIngestionPolicy` for selective ingestion.

Operational constraints:
- Keep changes micro-batched.
- Avoid large stdout outputs in tooling.

## Prompting patterns

Plan first:
- Ask for a step-by-step plan.
- Approve the plan before coding.

Single action:
- One action per prompt (one file or one contract cluster).

Editing constraints:
- "Do not change code outside X".
- "Output only the patch".

## Checkpointing

If sessions are long:
- write a short checkpoint message with:
  - what changed
  - current assumptions
  - next micro-batch
