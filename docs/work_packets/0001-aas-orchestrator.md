# Work Packet 0001: AAS Orchestrator

Goal
- Make AAS (Local Agent Host) the orchestrator for the Plan/Research/Decide/Delegate/Do/Verify cycle.

Constraints
- Keep work in micro-batches with small, reversible commits.
- Persist packet state with versioned contracts.
- Avoid touching unrelated web server refactor work.
- Preserve existing safety posture (token gating, read-only mode).

Verification
- `powershell -NoProfile -Command "./eng/validate-contracts.ps1"`
- `".venv/Scripts/python.exe" -m pytest -q tests/test_local_agent_work_packets.py`
