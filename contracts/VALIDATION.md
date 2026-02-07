# Contract Validation in CI

Contract schemas live in `contracts/schema/`.

Validation in CI:
- `eng/validate-contracts.ps1` runs `maelstromtoolkit contracts validate`.
- This validates `*.sample.json` files under `contracts/examples/` (including
  the control-plane EventEnvelope fixtures under `contracts/examples/control-plane/`).

Payload example validation:
- Payload examples are typically `*.example.json` under `contracts/examples/`.
- These can be validated directly with:
  - `maelstromtoolkit contracts checkfile --root . --schema <schema-file> --file <example-file>`

See `.github/workflows/ci.yml` and `docs/CONTRACT_TOOLING.md`.
