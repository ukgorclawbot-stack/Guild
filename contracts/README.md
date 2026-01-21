# Contract Hygiene & Validation

All contracts must:
- Use JSON Schema (draft 2020-12) in `contracts/schema/`
- Provide at least one example in `contracts/examples/` that validates against the schema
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

---
See main README for architecture and orchestration details.
