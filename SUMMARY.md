# PR #236 Follow-Up Summary: Dependency Reduction Without Capability Loss

## What Changed
- Replaced skip-prone toolkit-only contract validation with a repo-native validator:
  - `scripts/validate_contracts.py`
- CI now enforces real contract validation even when external toolkit paths are absent:
  - `.github/workflows/ci.yml` uses `python scripts/validate_contracts.py`
- PowerShell wrapper now always runs native validation (no `exit 0` skip path):
  - `eng/validate-contracts.ps1`
- HomeGateway plugin workflow test path is now deterministic:
  - `.github/workflows/homegateway-plugin-tests.yml` runs pytest directly.
- Fixed `MyFortressClient` action mapping typo and added regression coverage:
  - `core/integrations/myfortress_client.py`
  - `tests/test_myfortress_client.py`

## Why This Preserves Capability
- Contract validation remains enforced in CI and local developer flows.
- Runtime IPC router fallback behavior remains unchanged for resilience when toolkit is absent.
- Validation coverage is now controlled in-repo via Python (`jsonschema`) instead of external tool availability.

## Fixture Policy
- CI/default validator scope: `contracts/examples/**/*.sample.json`
- Optional local extended scope: `contracts/examples/**/*.example.json` via `--include-examples`
- Reason: sample fixtures are canonical CI fixtures; example fixtures include legacy/non-normalized payloads and remain opt-in until normalized.

## Local Commands
```bash
# Core contract validation (CI-equivalent)
python scripts/validate_contracts.py

# Expanded local sweep (includes *.example.json)
python scripts/validate_contracts.py --include-examples

# Run focused tests added in this pass
python -m pytest -q tests/test_validate_contracts.py tests/test_myfortress_client.py
```

## Outcome
- Dependency reduction wins are retained.
- Contract enforcement is fail-closed and repo-native.
- No skip-to-green path remains for contract validation in CI.
