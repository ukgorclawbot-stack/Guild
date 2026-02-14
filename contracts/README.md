# Contract Hygiene & Validation

All contracts must:
- Use JSON Schema in `contracts/schema/`
  - Payload contracts should use draft 2020-12.
  - Envelope/boundary contracts may use Draft 7 when runtime validation tooling requires it.
- Provide at least one example under `contracts/examples/` that validates against the schema
  - `*.example.json` is the canonical payload fixture naming.
  - `*.sample.json` is typically used for `contracts validate` discovery.
- Be registered in `contracts/contracts.json`
- Prefer additive/backwards-compatible changes; breaking changes require a new schema version

## CI Requirements
- All contract examples are validated in CI using `eng/validate-contracts.ps1`
- Validation failures must be fixed before merging

## Versioning
- Increment schema version for any change
- Deprecate old versions only after migration

## How to Add a Contract
1. Create schema in `contracts/schema/`
2. Add example(s) in `contracts/examples/`
3. Register in `contracts/contracts.json`
4. Run `eng/validate-contracts.ps1` to verify

## Interop Baseline
- Agent repo interoperability session envelope:
  - `contracts/schema/agent-repo-interop-envelope.v1.schema.json`
  - `contracts/examples/agent-repo-interop-envelope.v1.example.json`
- Guild guardrail status envelope:
  - `contracts/schema/guild-guardrails-status.v1.schema.json`
  - `contracts/examples/guild-guardrails-status.v1.example.json`
  - generated artifact path: `artifacts/interop/guild_guardrails_status.json`

---
See main README for architecture and orchestration details.
