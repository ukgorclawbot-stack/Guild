# AI Tool Selection Matrix (Draft)

This doc is a capability-based matrix for selecting AI tools.

It is intentionally non-prescriptive: brand names are examples, not mandates.

## Use cases

### A) Repo-local implementation (multi-file code changes)

Best fit:
- a coding agent that can apply patches and run tests

Examples:
- Codex-style coding agents
- IDE agents with repo indexing

### B) External research synthesis

Best fit:
- search-first models with good citation/navigation

Examples:
- Gemini-style "AI on Search"

### C) UI testing workers (click-through bug finding)

Best fit:
- browser automation + agent loop

Examples:
- Playwright-based test workers

### D) Rapid prototyping (throwaway scaffolds)

Best fit:
- codegen CLI + quick iteration

Examples:
- IDE scaffolding assistants

## Selection criteria

- Context handling: can it accept a context file?
- Determinism: can we run low-temperature modes?
- Tooling: can it run tests and show exact errors?
- Output control: can it emit "patch only"?
- Governance: can it log model id/config?

## AAS-specific guidance

- Use `.codex-rules.md` for coding agents.
- Use `GEMINI.md` for search-first workflows.
- Prefer micro-batches regardless of tool.
