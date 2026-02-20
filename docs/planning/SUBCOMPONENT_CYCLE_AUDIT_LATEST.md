# AAS Subcomponent Divide-and-Conquer Cycle Audit

- Generated UTC: `2026-02-20T17:08:43Z`

| Component | Branch | Head | Dirty | TODO/FIXME/TBD | NEXT_PASS | CP6 Doc |
| --- | --- | --- | ---: | ---: | ---: | --- |
| AaroneousAutomationSuite | tools/opencode-autopilot | bf7efbe8 | 437 | 48 | 13 | /mnt/c/Dev library/AaroneousAutomationSuite/docs/research/CHIMERA_V2_CP6_LIVE_MERLIN_RUNTIME_PROOF_2026-02-18.md |
| AndroidApp | main | 4d0db09 | 72 | 0 | 2 | /mnt/c/Dev library/AaroneousAutomationSuite/AndroidApp/docs/research/CHIMERA_V2_CP6_PARALLEL_CONSUMER_MERLIN_RESEARCH_MANAGER_ADOPTION_STATUS_2026-02-17.md |
| guild | main | b58d314 | 33 | 26 | 1 | /mnt/c/Dev library/AaroneousAutomationSuite/guild/docs/research/CHIMERA_V2_CP6_PARALLEL_CONSUMER_MERLIN_RESEARCH_MANAGER_ADOPTION_STATUS_2026-02-17.md |
| Library | main | 6eed2d1 | 74 | 0 | 12 | /mnt/c/Dev library/AaroneousAutomationSuite/Library/docs/research/CHIMERA_V2_CP6_PARALLEL_CONSUMER_MERLIN_RESEARCH_MANAGER_ADOPTION_STATUS_2026-02-17.md |
| Maelstrom | main | fd2f0d9 | 69 | 0 | 30 | /mnt/c/Dev library/AaroneousAutomationSuite/Maelstrom/docs/research/CHIMERA_V2_CP6_PARALLEL_CONSUMER_MERLIN_RESEARCH_MANAGER_ADOPTION_STATUS_2026-02-17.md |
| Merlin | main | 407ab2e | 286 | 0 | 13 | /mnt/c/Dev library/AaroneousAutomationSuite/Merlin/docs/research/CHIMERA_V2_CP6_GATE_RESCORE_RUNBOOK_2026-02-18.md |
| MyFortress | main | a76b72a | 44 | 0 | 2 | /mnt/c/Dev library/AaroneousAutomationSuite/MyFortress/docs/research/CHIMERA_V2_CP6_PARALLEL_CONSUMER_MERLIN_RESEARCH_MANAGER_ADOPTION_STATUS_2026-02-17.md |
| Workbench | main | 4b8fdac | 205 | 0 | 1 | /mnt/c/Dev library/AaroneousAutomationSuite/Workbench/docs/research/CHIMERA_V2_CP6_PARALLEL_CONSUMER_MERLIN_RESEARCH_MANAGER_ADOPTION_STATUS_2026-02-17.md |

## Prioritized Queue

1. `AaroneousAutomationSuite` priority=460 (dirty=437, todo_hits=48, next_pass_hits=13)
   - Merlin currently runs with `MERLIN_DISABLE_PROMETHEUS_METRICS=1`; if metrics are required in this environment, instrumentator wiring should be finalized before production-like use.
   - Live proof now covers both expected branches (`VALIDATION_ERROR` and `RESEARCH_MANAGER_READ_ONLY`); next pass can wire `run_merlin_live_runtime_proof.py` into scheduled governance automation.
2. `Merlin` priority=290 (dirty=286, todo_hits=0, next_pass_hits=13)
3. `Workbench` priority=205 (dirty=205, todo_hits=0, next_pass_hits=1)
4. `Maelstrom` priority=89 (dirty=69, todo_hits=0, next_pass_hits=30)
   - Local Merlin capabilities endpoint is currently offline from this repo context, blocking live create/signal/brief validation despite passing targeted tests.
   - Prior CP6 live attempts in this packet captured a `422` create-path contract mismatch when capabilities were online; this pass adds tolerant `/operations` envelope retries to reduce that mismatch risk.
   - Next pass:
   - stabilize local Merlin process availability for consistent probe execution
5. `Library` priority=88 (dirty=74, todo_hits=0, next_pass_hits=12)
   - Strict live checks still fail while Merlin is unreachable on `localhost:8001`; expected behavior under `--strict-reachable`.
   - `CP6_REQUIRE_MERLIN_LIVE=true` now depends on explicitly configured URL/key contract and will fail fast on misconfiguration (`config_error`).
   - Next pass: apply real CI values for `CP6_MERLIN_CAPABILITIES_URL` and `CP6_MERLIN_API_KEY` in the target runner environment, then enable strict gate there.
6. `AndroidApp` priority=82 (dirty=72, todo_hits=0, next_pass_hits=2)
   - Live capabilities evidence remains blocked because local Merlin endpoint `localhost:8001` is unavailable.
   - Next pass should rerun the exact curl command when local Merlin is up and attach returned `/merlin/operations/capabilities` payload.
7. `MyFortress` priority=54 (dirty=44, todo_hits=0, next_pass_hits=2)
   - This pass validates deterministic envelope/fallback semantics without live Merlin endpoint calls.
   - Next pass should add a local capabilities fixture from live Merlin payload and run one live probe when endpoint is available.
8. `guild` priority=48 (dirty=33, todo_hits=26, next_pass_hits=1)
   - Environment mismatch risk: required exact `python` command strings still fail because `python` binary is unavailable; local verification requires `python3`.
   - Merlin availability risk: latest capabilities probe failed (`localhost:8001` unavailable), so runtime selection currently degrades to `legacy_capability_fallback`.
   - Backend contract risk: even when capabilities are available, execution may return `HTTP_ERROR`; this is now mapped deterministically to `legacy_contract_mismatch_fallback`, but backend/endpoint alignment is still required.
   - Next pass 1: stabilize local Merlin service uptime and repeat live capability + execute evidence in a single capture window.
