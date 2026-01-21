# Compatibility Harness Plan

This plan defines a test harness that validates plugin health, contract usage,
and compatibility across AAS core and submodules.

## Goals
- Ensure all plugins load without crashing.
- Validate manifests and contracts.
- Surface missing dependencies without breaking the hub.
- Provide a single report for CI and local health checks.

## Harness Stages

1) **Discovery**
   - Scan `plugins/*/aas-plugin.json`.
   - Validate each manifest against `PluginManifest`.

2) **Contract Validation**
   - Run `eng/validate-contracts.ps1`.
   - Validate plugin examples or fixture events against schemas.

3) **Load & Init**
   - Import plugin entry modules in a sandboxed process.
   - Call `setup()` with a lightweight `ManagerHub` stub.
   - Record init time, failures, and capabilities registered.

4) **Capability Checks**
   - Verify each declared capability is discoverable.
   - Validate required contracts are available in `contracts/contracts.json`.

5) **Event Path Smoke**
   - Emit a sample `EventEnvelope`.
   - Ensure event reaches the in-proc bus and WS adapter (if enabled).

## Output Artifacts
- `artifacts/handoff/reports/compatibility_report.json`
- `artifacts/handoff/reports/compatibility_report.md`
- Exit codes: `0` pass, `1` fail, `2` warn

## Proposed CLI
```
python scripts/compatibility_harness.py --format json --strict
```

## CI Integration
- Add a job in `ci.yml`:
  1. install dependencies
  2. run `eng/validate-contracts.ps1`
  3. run compatibility harness
  4. upload report artifacts

## Rollout Plan
- Start in warn-only mode to gather failures.
- Fix critical failures; promote to blocking in CI.
- Gate merges on compatibility success.
