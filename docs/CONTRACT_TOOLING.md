# Contract Tooling

This document describes the contract-first checks used in CI and local
validation. These checks are designed to fail fast on schema drift without
requiring full service startup.

## Proto (buf)
- Config: `buf.yaml`
- Scope: `core/ipc/protos`
- Command:
  - `python scripts/run_buf.py`
- Optional breaking check:
  - Set `BUF_BREAKING_REF` to a Buf "against" reference (ex: git tag or remote).
  - CI: define `BUF_BREAKING_REF` as a GitHub Actions secret to enable breaking checks.

## OpenAPI validation
- Scope: `**/openapi.{json,yaml,yml}` and `**/swagger.{json,yaml,yml}`
- Command:
  - `python scripts/export_hub_openapi.py --output artifacts/openapi.json`
  - `python scripts/run_openapi_validation.py`
- Requires `openapi-generator-cli` on PATH (CI installs it).

## Schemathesis (contract testing)
- Command:
  - `SCHEMATHESIS_BASE_URL=http://localhost:8100 python scripts/run_schemathesis.py`
- Optional:
  - `SCHEMATHESIS_SCHEMA` can override the default schema path.
- If `SCHEMATHESIS_BASE_URL` is not set, the run is skipped.
  - CI: define `SCHEMATHESIS_BASE_URL` (and optional `SCHEMATHESIS_SCHEMA`) as GitHub Actions secrets.

## JSON Schema validation (contracts)

Contract JSON Schemas live under `contracts/schema/` and have example payloads
under `contracts/examples/`.

Example naming conventions:
- `*.sample.json`: CI-enforced fixtures validated by the repo-native validator.
- `*.example.json`: opt-in fixtures for broader local validation while examples are normalized.

Primary command (native, fail-closed):
- `python scripts/validate_contracts.py`

PowerShell wrapper (same validation path):
- `eng/validate-contracts.ps1`

Optional expanded local coverage:
- `python scripts/validate_contracts.py --include-examples`

Validation behavior:
- Discovers schemas under `contracts/schema/**/*.json`.
- Discovers `*.sample.json` fixtures under `contracts/examples/**` by default.
- Resolves schema links locally (including `https://aas.local/...` IDs and local `$ref` files) without remote fetches.
- Fails nonzero on malformed JSON, unresolved schema mapping, or schema violations.
