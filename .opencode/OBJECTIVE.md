# OpenCode Autopilot Objective

This repository uses an "autopilot" loop to run long refactor sessions in small,
safe batches.

## Current Objective

- Incrementally refactor the AAS superproject toward the planned scaffolding
  structure without breaking stable entrypoints.
- Prefer small, behavior-preserving moves (extract modules, preserve public APIs).

## Non-Negotiable Invariants

- Keep these import surfaces stable:
  - `core.web_server.create_app`
  - `from core.managers import ManagerHub`
  - `from core.config import load_config, AASConfig`
- Architecture boundaries must remain clean:
  - Core must not import plugins; plugins must not import each other.
- Do not commit secrets (`.env`, keys, tokens).

## Default Acceptance Gate

Run and require success before committing:

```powershell
".venv/Scripts/python" scripts/check_architecture_boundaries.py --fail-on-new
".venv/Scripts/python" -m pytest -q tests/test_config.py tests/test_adapter_plugins.py tests/test_envelope_contracts_validate.py
```

## Safety/Scope Rules

- Work on a branch; never push to `master`.
- Keep commits small (<= 10 files changed, <= ~400 net lines).
- If blocked by ambiguity or missing secrets, write a pause report and stop.
