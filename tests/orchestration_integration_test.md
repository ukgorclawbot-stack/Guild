# Orchestration Integration Test Template

## Purpose
Validate that contract orchestration and agent handoff flows work as expected.

## Test Steps
1. Prepare test contracts in `contracts/examples/`.
2. Run orchestration script:
   ```powershell
   .\eng\opencode_orchestrate.ps1 -Contracts @('contracts/examples/command-batch.v1.sample.json')
   ```
3. Verify output log (`opencode_orchestrate.log`) for success and error entries.
4. Check that processed contracts are archived or deadlettered as appropriate.

## Acceptance Criteria
- All contracts are processed by the correct adapter/agent.
- Errors are logged and deadlettered contracts are handled.
- Output log contains clear success/failure entries.

---
Extend this template for additional contract types and agent flows as needed.
