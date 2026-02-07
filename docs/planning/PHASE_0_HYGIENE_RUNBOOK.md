# Phase 0 Runbook: Repo Hygiene (Small Batch Only)

This runbook is designed to avoid OpenCode overload.

Rules:
- One directory per batch.
- End each batch with a path-scoped check.
- Avoid commands that print thousands of file paths.

## Scope

From `docs/planning/DECISIONS.md`:
- P0.1 artifacts allowlist
- P0.2 ignore `.vscode/**`

## Preflight Checks (read-only)

Collect only counts and small summaries:
- total porcelain entries (counts only)
- staged vs unstaged counts

## Batch Plan

### Batch 0: Stop-the-Bleed Ignores

Action:
- Ensure `.gitignore` ignores large generated outputs before any `git status` work:
  - `docs/strategies/synth_*/`
  - extra local venvs (`.venv-playwright/`, `.venv-voice/`, `.venv_py311/`)

Check:
- Untracked counts drop to a manageable number (hundreds, not tens of thousands).

### Batch 1: Untrack `.hypothesis/`

Action:
- `git rm -r --cached .hypothesis`

Check:
- `git status --porcelain=v1 -- .hypothesis` should be empty

### Batch 2: Untrack `.venv_precommit_run/`

Action:
- `git rm -r --cached .venv_precommit_run`

Check:
- `git status --porcelain=v1 -- .venv_precommit_run` should be empty

### Batch 3: Untrack `.vscode/` and ignore it

Action:
- Ensure `.gitignore` includes `.vscode/`
- `git rm -r --cached .vscode`

Check:
- `git ls-files .vscode | wc -l` should be 0

### Batch 4: NATS PID files

Action:
- Ensure `.gitignore` includes `nats/*.pid`
- `git rm --cached nats/nats.pid`

Check:
- `git ls-files nats` shows only config files (`*.conf`)

### Batch 5: Artifacts policy A (ignore-by-default + allowlist)

Action:
1) Ignore `artifacts/**` by default
2) Unignore required allowlist parents and files:
   - `!artifacts/runtime.d/`
   - `!artifacts/runtime*.json`
   - `!artifacts/runtime.d/*.json`
   - `!artifacts/tray_state.json`
   - `!artifacts/handoff/`
   - `!artifacts/handoff/registry.json`
3) Untrack `artifacts/` contents from index (except allowlist)
4) Re-add allowlist to index

Checks:
- `git ls-files artifacts | wc -l` should be close to allowlist size
- `git status --porcelain=v1 -- artifacts` should be small

## Postflight

- Run:
  - `python scripts/check_architecture_boundaries.py --fail-on-new`
  - strict comm tests (small suite) in CI or locally

## Notes

- The allowlist may include paths that are not present on all machines (e.g.
  `artifacts/handoff/registry.json`). This is OK: ignore rules can be stable
  even if the file is currently absent.

## Rollback Notes

This runbook uses `git rm --cached`, which does not delete local files.
It only stops tracking them.
