<!-- NEXT_AGENT_PROMPT_BEGIN -->
# AAS Stabilization Handoff (Next Agent)

Date: 2026-02-26
Owner handoff point: $(date -u +"%Y-%m-%dT%H:%M:%SZ")

## Objective
- Execute the established divide-and-conquer subcomponent workflow, driving down the `subcomponent_cycle_audit` priority queue.
- Prioritize unblocking the 3 components currently `runtime_blocked_now=True` (AndroidApp, guild, Library). 
- To unblock them, you must establish a stable local Merlin process, re-run `scripts/governance/run_merlin_live_runtime_proof.py`, and ensure the capabilities endpoint is available.

## Current Repo State (AAS)
- Superproject governance tools are strictly enforced. All governance and boundary checks are green.
- `AAS_CONTROL_PLANE_ALIGNMENT.md` and submodule pointers (`git ls-tree HEAD`) are synced correctly to their respective SHAs.
- The `artifacts/diagnostics/subcomponent_cycle_audit_latest.json` provides the true status of work remaining per repo.
- The `artifacts/diagnostics/subcomponent_phase_cycle_status_latest.json` provides the true test/runtime status per repo.
- We just fully normalized guild's line endings inside the `AAS/core` adapter and verified all tests pass across the superproject test suite.

## What Was Implemented
- Subcomponent runtime blocker logic has been updated:
  - Extract runtime gate to its own builder: `scripts/governance/build_runtime_blocked_gate_status.py`
  - False positives for `merlin_runtime_blocked_now` due to offline CP6 documents are now cleared dynamically if a fresh artifact proves runtime is available or if the probe currently succeeds.
- Governance validators tightened and added for Ownership Maps and Pointer Integrity.
- Submodule synchronization logic stabilized against LFS errors on Windows.

## Prioritized Queue (To Action)
1. `Merlin`: priority=310 (dirty=295). Needs test cleanup and host-global pytest health recovery.
2. `Workbench`: priority=177.
3. `Maelstrom`: priority=111.
4. `AndroidApp`: priority=89. Blocked by Merlin.
5. `guild`: priority=80. Blocked by Merlin.
6. `MyFortress`: priority=63.
7. `Library`: priority=43. Blocked by Merlin.

## Next Safe Commands
1. Read the exact blocker details from the audit file:
   - `cat docs/planning/SUBCOMPONENT_CYCLE_AUDIT_LATEST.md`
2. Run the autonomy cycle loop to evaluate overall orchestration health:
   - `bash scripts/governance/autonomy_cycle_scheduled_run.sh`
3. Bring Merlin online safely and generate a fresh live runtime proof:
   - `MERLIN_API_KEY=merlin-secret-key MERLIN_API_HOST=0.0.0.0 MERLIN_API_PORT=8001 python scripts/governance/run_merlin_live_runtime_proof.py --auto-start --artifact artifacts/diagnostics/merlin_live_runtime_proof_latest.json`
4. Update the cycle audit afterwards to see blockers drop:
   - `python scripts/governance/run_subcomponent_cycle_audit.py`
5. Proceed into the specific risk lines assigned to the top priority component in the queue.

## Quick Verification Checklist For Next Agent
- Confirm the `subcomponent_cycle_audit_latest.json` has `runtime_blocked_component_count` matching expectations.
- Run `bash scripts/check_governance_guardrails.sh` - it must exit cleanly before proceeding with deeper subcomponent work.
<!-- NEXT_AGENT_PROMPT_END -->
<!-- NEXT_AGENT_PROMPT_END -->
