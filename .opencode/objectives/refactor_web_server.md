# Objective: Refactor `core/web_server.py` Into `core/web/*`

## Goal

Reduce the size and complexity of `core/web_server.py` by extracting cohesive route
clusters into small modules under `core/web/`, while keeping runtime behavior and
stable entrypoints intact.

## Stable Entry Points (Must Not Break)

- `core.web_server.create_app` remains the app factory
- `core.web_server` continues to register the same HTTP routes

## Guardrails

- Behavior-preserving only (no feature changes).
- Keep each commit small:
  - <= 10 files changed
  - <= ~400 net lines
- Run acceptance gates before each commit.

## Preferred Batch Pattern

Each batch should:

1) Create a new `core/web/<topic>.py` with a `register_*_routes(app, ...)` function
2) Wire it in from `core/web_server.py`
3) Delete the original inline routes from `core/web_server.py`

## Acceptance Gate

```powershell
".venv/Scripts/python" scripts/check_architecture_boundaries.py --fail-on-new
".venv/Scripts/python" -m pytest -q tests/test_config.py tests/test_adapter_plugins.py tests/test_envelope_contracts_validate.py
```
