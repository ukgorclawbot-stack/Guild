# Gemini Workflow (Draft)

This doc defines how to use Gemini / AI on Google Search effectively in this
repo.

The goal is to extract useful research and code patterns without destabilizing
the worktree.

## Context optimization

- Use `GEMINI.md` as a context file.
- Provide full file context when asking for refactors.
- Prefer repository-aware indexing when available.

## Prompting strategies

- Plan-first:
  - request a step-by-step plan
  - approve the plan
  - then execute one micro-batch at a time

- Single-action prompts:
  - one file edit or one contract cluster per prompt

- Output control:
  - "show only changed lines" or "patch only"
  - "do not modify files outside X"

## Developer tool usage

- Use IDE assist for:
  - test generation
  - refactors
- Use CLI for:
  - scaffolds
  - git summaries

## Checkpoint messages

When sessions are long, require checkpointing:
- what changed
- why
- next action

## Acceptance

- Gemini outputs are translated into AAS contracts/plans, not copied as-is.
- Work remains micro-batched.
