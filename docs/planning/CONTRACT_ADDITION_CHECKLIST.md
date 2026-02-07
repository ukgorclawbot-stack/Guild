# Contract Addition Checklist (Scaffolding)

Use this checklist when adding a new JSON Schema contract.

## 1) Add the Schema

- Create `contracts/schema/<name>.v1.schema.json`
- Include:
  - `$schema`
  - `$id` under `https://aas.local/contracts/.../v1`
  - `schemaName` + `schemaVersion` constants
- Prefer `additionalProperties: false` for payload schemas.

## 2) Add an Example

- Create a payload example:
  - `contracts/examples/<name>.v1.example.json`
- Ensure `schemaName` matches the schema constants.

Optional (recommended once tooling supports it):
- Add a `*.sample.json` file so `contracts validate` can discover it by
  `schemaName`.

## 3) Wire into Contract Validation Tooling

- Update `Workbench/Tools/MaelstromToolkit/Program.cs`:
  - map `schemaName` -> schema filename
- Run validation:
  - `eng/validate-contracts.ps1`

Fallback validation (no schemaName mapping required):
- `dotnet run --project Workbench/Tools/MaelstromToolkit/MaelstromToolkit.csproj -c Release -- contracts checkfile --root . --schema <schema-file> --file <json-file>`

Note:
- `Workbench/` is a git submodule. Changes to the validation tool typically
  require a separate commit/PR in the Workbench repository and then updating the
  submodule pointer in this repo.

## 4) Document Conventions

- Add/adjust planning references:
  - message `kind` and `topic`
  - NATS subject convention (if applicable)
- Update `docs/planning/COMM_NETWORK.md` if this impacts transports.

## 5) Optional: Runtime Strict Validation

Current strict validation validates envelopes, not payload contracts.

If a payload contract must be strictly validated at runtime:
- add a dedicated validation point (ingress/egress)
- decide schema draft support (Draft7 vs 2020-12)
