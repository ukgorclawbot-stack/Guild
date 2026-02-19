# Merlin Port Lane Policy

## Purpose
Prevent CP6 regression caused by mixed Merlin runtime lanes.

## Canonical lane split
1. Hub lifecycle lane (`hub.py merlin ...`):
   - Port: `8000`
   - Authority: `Merlin/merlin_launcher.py` and `core/merlin_manager.py`
   - Intended usage: interactive hub-managed lifecycle commands.
2. Runtime-proof lane (`scripts/governance/run_merlin_live_runtime_proof.py`):
   - Port: `8001`
   - Authority: runtime-proof harness defaults and CP6 diagnostics artifacts.
   - Intended usage: deterministic governance proof runs (`create -> signal -> brief`, expected failures).

## Client defaults
- `core/integrations/merlin_client.py` default endpoint remains `http://127.0.0.1:8001`.
- Hub lifecycle status/stop logic uses `MERLIN_API_URL` defaulting to `http://127.0.0.1:8000`.

## Required operator behavior
1. Keep hub lifecycle checks on `8000`.
2. Keep CP6 runtime-proof checks on `8001`.
3. If custom endpoints are needed, override via environment variables and keep lane intent unchanged.

## Enforcement command
Run:

```bash
python3 scripts/governance/validate_merlin_port_lane_policy.py \
  --json-out artifacts/diagnostics/merlin_port_lane_policy_status.json
```

The validator fails closed on lane drift.
