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
- `*.sample.json`: picked up by `contracts validate` (requires schemaName -> schema file mapping)
- `*.example.json`: payload examples that can be validated via `contracts checkfile`

Validate `*.sample.json` examples against schemas:
- `eng/validate-contracts.ps1`

Direct invocation (same underlying tool):
- `dotnet run --project Workbench/Tools/MaelstromToolkit/MaelstromToolkit.csproj -c Release -- contracts validate --root .`

Validate a specific payload file against a specific schema file:
- `dotnet run --project Workbench/Tools/MaelstromToolkit/MaelstromToolkit.csproj -c Release -- contracts checkfile --root . --schema <schema-file> --file <json-file>`

Note:
- Today, CI validates `*.sample.json` (including control-plane EventEnvelope fixtures).
- `*.example.json` payload examples are intended as canonical payload fixtures and
  are validated via `contracts checkfile` (manual/local) unless/until a dedicated
  CI step is added.
