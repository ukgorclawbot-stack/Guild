# Non-Phase P0 Remediation (Auto-Proceed)

**Date**: 2026-03-08  
**Scope**: Cross-repo release hygiene  
**Status**: ✅ Completed

## What was implemented

Added missing environment template files to reduce onboarding friction and release/config drift:

1. `Workbench/.env.example`
2. `Library/.env.example`
3. `Maelstrom/.env.example`
4. `_external/opencode/.env.example`

Added README quickstart normalization in three repos:

5. `Workbench/README.md` (`Setup`, `Run`, `Test` sections)
6. `Library/README.md` (`Setup`, `Run`, `Test` sections)
7. `Maelstrom/README.md` (`Setup`, `Run`, `Test` sections)

Added lightweight CI guardrails for env template presence:

8. `Workbench/.github/workflows/env-template-check.yml`
9. `Library/.github/workflows/env-template-check.yml`
10. `Maelstrom/.github/workflows/env-template-check.yml`
11. `_external/opencode/.github/workflows/env-template-check.yml`

Bootstrapped Library smoke tests and CI wiring:

12. `Library/tests/test_smoke_baseline.py`
13. `Library/.github/workflows/ci.yml` (`Library tests smoke suite` step)

Strengthened CI env validation with required key checks:

14. `Workbench/.github/workflows/env-template-check.yml` (required keys enforced)
15. `Library/.github/workflows/env-template-check.yml` (required keys enforced)
16. `Maelstrom/.github/workflows/env-template-check.yml` (required keys enforced)
17. `_external/opencode/.github/workflows/env-template-check.yml` (required keys enforced)

## Why this matters

- Standardizes local setup expectations across repos.
- Reduces configuration-related failures in development and CI.
- Provides explicit placeholders without exposing secrets.
- Establishes a baseline for future README/CI alignment work.

## Validation

Verified files are present and tracked as new files in each git repository:
- Workbench: `?? .env.example`
- Library: `?? .env.example`
- Maelstrom: `?? .env.example`
- opencode: `?? .env.example`

Verified additional tracked changes:
- Workbench: `M README.md`, `?? .github/workflows/env-template-check.yml`
- Library: `M README.md`, `?? .github/workflows/env-template-check.yml`
- Maelstrom: `M README.md`, `?? .github/workflows/env-template-check.yml`
- opencode: `?? .github/workflows/env-template-check.yml`

Validated Library smoke tests locally:
- Command: `python -m unittest discover -s tests -p "test_*.py" -v`
- Result: `Ran 3 tests ... OK`

Validated required env keys locally across all target repos:
- Workbench: `ASPNETCORE_ENVIRONMENT`, `WORKBENCH_LOG_LEVEL`, `LIBRARY_DISCOVERY_ENDPOINT`, `WORKBENCH_ARTIFACTS_DIR`
- Library: `LIBRARY_ENV`, `LIBRARY_LOG_LEVEL`, `FEDERATION_MODE`, `LIBRARY_DISCOVERY_OUTPUT_DIR`
- Maelstrom: `MAELSTROM_ENV`, `MAELSTROM_LOG_LEVEL`, `GAME_PROFILE`, `WIZARD101_INSTALL_PATH`
- opencode: `OPENCODE_ENV`, `OPENCODE_LOG_LEVEL`, `OPENCODE_API_BASE_URL`, `OPENCODE_PORT`

## Suggested immediate follow-up (next non-Phase assignment)

1. Normalize README quickstart in `_external/opencode` only if approved (large upstream-facing README).
2. Add optional value-shape checks (URL format, integer ranges) for env keys.
3. Add a small contract file per repo to centralize expected env keys and avoid duplication in workflow YAML.

## Acceptance criteria achieved

- [x] Missing `.env.example` templates created in all P0-target repos.
- [x] Templates include safe defaults and integration endpoint placeholders.
- [x] No secrets committed.
- [x] Changes are git-visible in each repo.
- [x] README quickstart sections normalized (Workbench/Library/Maelstrom).
- [x] CI env-template checks added (Workbench/Library/Maelstrom/opencode).
- [x] Library smoke tests added under `tests/` and executed locally.
- [x] Library CI updated to execute smoke tests.
- [x] Key-level env validation added to CI checks (all four target repos).

## Addendum (2026-03-09): Value-Shape Validation Rollout

Strengthened the env-template workflows with value-shape regex checks in:

- `Workbench/.github/workflows/env-template-check.yml`
- `Library/.github/workflows/env-template-check.yml`
- `Maelstrom/.github/workflows/env-template-check.yml`
- `_external/opencode/.github/workflows/env-template-check.yml`

Coverage includes:
- Enumerated environment names and log-level values
- URL-like endpoint validation (`https?://`)
- Numeric validation for interval/port keys
- Boolean toggle validation where applicable

Local simulation of all new regex checks: ✅ pass.

## Addendum (2026-03-09): Contract-Centralized Env Validation

Centralized env validation rules into per-repo contract files:

- `Workbench/config/env-contract.json`
- `Library/config/env-contract.json`
- `Maelstrom/config/env-contract.json`
- `_external/opencode/config/env-contract.json`

Refactored each `env-template-check.yml` to run a contract-driven Python validation step that:

1. Parses `.env.example`
2. Loads `config/env-contract.json`
3. Enforces required keys and regex patterns
4. Fails with clear per-key error output

Validation results (local):
- Workbench: `PASS`
- Library: `PASS`
- Maelstrom: `PASS`
- opencode: `PASS`

This removes duplicated regex logic from workflows and makes future updates a contract-file-only change.

## Addendum (2026-03-09): Workflow Tax Reduction

Reduced workflow maintenance overhead by moving validation logic out of inline YAML and into reusable scripts:

- `Workbench/scripts/validate_env_contract.py`
- `Library/scripts/validate_env_contract.py`
- `Maelstrom/scripts/validate_env_contract.py`
- `_external/opencode/scripts/validate_env_contract.py`

Each `env-template-check.yml` now calls a single command:

`python3 scripts/validate_env_contract.py --contract config/env-contract.json --env-file .env.example`

Benefits:
- Less YAML duplication
- Faster future updates (edit contract file, not workflow code)
- Reusable local/CI validation path
- Cleaner workflow diffs and lower review burden

Local script execution results: ✅ pass in all four target repos.

## Addendum (2026-03-09): Uninterrupted Execution Mode + Validator Hardening

Execution policy applied for this session:
- Continue through obstacles without pausing for routine confirmations
- Emit progress notes while continuing execution
- Stop only for true blockers (credentials/access/destructive fork)

Technical hardening added to all four validator scripts:
- Duplicate key detection in `.env.example`
- Malformed line handling (empty key)
- Clear parse error output with non-zero exit code

Scripts hardened:
- `Workbench/scripts/validate_env_contract.py`
- `Library/scripts/validate_env_contract.py`
- `Maelstrom/scripts/validate_env_contract.py`
- `_external/opencode/scripts/validate_env_contract.py`

Post-hardening local validation: ✅ pass across all target repos.

## Addendum (2026-03-09): Contract Self-Validation

Further hardened validator scripts to validate the contract shape before checking env values:

- `required` must be a list
- each `required[i]` must be an object
- each object must contain non-empty string fields: `key`, `pattern`

This protects CI from malformed contract files and keeps failures explicit.

Re-validated after hardening:
- Workbench: `PASS`
- Library: `PASS`
- Maelstrom: `PASS`
- opencode: `PASS`
