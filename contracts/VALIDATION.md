# Contract Validation in CI

All contract examples in `contracts/examples/` are automatically validated in CI using the `eng/validate-contracts.ps1` script. Any validation failure will fail the build and must be fixed before merging.

See `.github/workflows/ci.yml` for details.
