# Environment Validation Pattern — Replication Blueprint

**Date**: March 9, 2026  
**Pattern**: Contract-based environment validation with CI automation  
**Proven Repos**: Workbench, Library, Maelstrom, Guild, opencode

This pattern standardizes config safety with three artifacts:

1. `.env.example` (developer template)
2. `config/env-contract.json` (required/optional keys + regex patterns)
3. Validation scripts + CI checks

## Minimal implementation

- Add `.env.example` with safe placeholders (never real secrets).
- Add `config/env-contract.json` with at least one `required` item:
  - `key`
  - `pattern`
  - optional `description`/`default`
- Add `scripts/validate_env_contract.py`.
- Add `config/env-contract.schema.json` + `scripts/validate_env_contract_schema.py` (meta-validation).
- Add `.github/workflows/env-template-check.yml`.

## Local verification

Run before commit:

- `python scripts/validate_env_contract_schema.py --contract config/env-contract.json --schema config/env-contract.schema.json`
- `python scripts/validate_env_contract.py --contract config/env-contract.json --env-file .env.example`

## CI verification

`env-template-check.yml` should:

- checkout code
- set up Python
- install `jsonschema`
- validate `config/env-contract.json` against schema
- validate `.env.example` against contract
- use workflow concurrency + short timeout

## Hygiene guidance

- Keep placeholders non-secret and pattern-compliant.
- Maintain `.gitleaksignore` allowlist for known-safe template artifacts.
- Prefer additive contract changes for backward compatibility.

## Extension options

- Add auto-generation (`scripts/generate_env_from_contract.py`) for fast onboarding.
- Support environment overlays (`.env.development`, `.env.staging`, `.env.production`).
- Track contract changes in roadmap + changelog for cross-repo propagation.
