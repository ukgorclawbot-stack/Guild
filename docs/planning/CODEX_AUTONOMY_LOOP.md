# Codex Autonomy Loop (Draft)

This doc describes a safe, repeatable loop for autonomous implementation.

Goal:
- allow an agent to iterate on code while keeping failures observable and
  changes reversible.

## Loop

1) Generate skeleton implementation
- Focus on interfaces and wiring first.
- Defer optimizations.

2) Run validation
- Contract validation for affected schemas/examples.
- Unit tests for touched modules.

3) If failing, feed back minimal errors
- Provide exact error output + file/line.
- Include only relevant context.

4) Repeat until green

## Guardrails

- Use deterministic generation for production paths (low temperature).
- Prefer micro-batches (one feature slice at a time).
- Add safety checks before widening blast radius.

## Checkpoints

- Prefer frequent local checkpoints.
- Commit only when explicitly requested.

## Security checks (planning)

Before release:
- dependency audit (pip-audit / npm audit)
- static checks where available
- targeted security review for new endpoints and file/network IO
