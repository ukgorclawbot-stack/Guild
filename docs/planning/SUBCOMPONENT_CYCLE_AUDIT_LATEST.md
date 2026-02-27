# AAS Subcomponent Divide-and-Conquer Cycle Audit

- Generated UTC: `2026-02-27T00:47:38Z`
- Merlin Live Runtime Context: available=False basis=fresh_artifact_checks endpoint_now=False reason=checks_incomplete generated_at_utc=2026-02-27T00:02:08Z max_age_hours=6.0
- Runtime Blockers Now: count=3 components=AndroidApp, guild, Library

| Component | Branch | Head | Dirty | TODO/FIXME/TBD | NEXT_PASS | CP6 Doc |
| --- | --- | --- | ---: | ---: | ---: | --- |
| AAS | tools/opencode-autopilot | 0deb650f | 7 | 47 | 32 | C:\Dev library\AaroneousAutomationSuite\docs\research\CHIMERA_V2_CP6_LIVE_MERLIN_RUNTIME_PROOF_2026-02-18.md |
| AndroidApp | main | 4d0db09 | 64 | 0 | 2 | C:\Dev library\AaroneousAutomationSuite\AndroidApp\docs\research\CHIMERA_V2_CP6_PARALLEL_CONSUMER_MERLIN_RESEARCH_MANAGER_ADOPTION_STATUS_2026-02-17.md |
| guild | main | b58d314 | 46 | 48 | 1 | C:\Dev library\AaroneousAutomationSuite\guild\docs\research\CHIMERA_V2_CP6_PARALLEL_CONSUMER_MERLIN_RESEARCH_MANAGER_ADOPTION_STATUS_2026-02-17.md |
| Library | chore/ci-triage-close-schedule | b617774 | 12 | 0 | 20 | C:\Dev library\AaroneousAutomationSuite\Library\docs\research\CHIMERA_V2_CP6_PARALLEL_CONSUMER_MERLIN_RESEARCH_MANAGER_ADOPTION_STATUS_2026-02-17.md |
| Maelstrom | main | fd2f0d9 | 57 | 153 | 43 | C:\Dev library\AaroneousAutomationSuite\Maelstrom\docs\research\CHIMERA_V2_CP6_RUNTIME_ALIAS_DRAIN_STATUS_2026-02-17.md |
| Merlin | main | 4523125 | 295 | 5 | 13 | C:\Dev library\AaroneousAutomationSuite\Merlin\docs\research\CHIMERA_V2_CP6_PLANNER_ORCHESTRATION_STATUS_2026-02-17.md |
| MyFortress | main | a76b72a | 53 | 0 | 2 | C:\Dev library\AaroneousAutomationSuite\MyFortress\docs\research\CHIMERA_V2_CP6_PARALLEL_CONSUMER_MERLIN_RESEARCH_MANAGER_ADOPTION_STATUS_2026-02-17.md |
| Workbench | main | 4b8fdac | 177 | 0 | 1 | C:\Dev library\AaroneousAutomationSuite\Workbench\docs\research\CHIMERA_V2_CP6_PARALLEL_CONSUMER_MERLIN_RESEARCH_MANAGER_ADOPTION_STATUS_2026-02-17.md |

## Prioritized Queue

1. `Merlin` priority=310 (dirty=295, todo_hits=5, next_pass_hits=13, runtime_blocked_now=False)
    - [RISK] Host-global pytest remains unhealthy; keep using isolated venv execution for deterministic CP6 checks.
    - [RISK] Re-run full planner fallback runbook after host pytest repair for parity with local helper scripts.
2. `Workbench` priority=177 (dirty=177, todo_hits=0, next_pass_hits=1, runtime_blocked_now=False)
3. `Maelstrom` priority=111 (dirty=57, todo_hits=153, next_pass_hits=43, runtime_blocked_now=False)
    - [RISK] Keep monitoring for regressions when alias retirement switches from planning to enforcement window.
    - [RISK] Re-run this exact filter after any gateway or ownership-plan changes.
4. `AndroidApp` priority=89 (dirty=64, todo_hits=0, next_pass_hits=2, runtime_blocked_now=True)
    - [RISK] Live capabilities evidence remains blocked because local Merlin endpoint `localhost:8001` is unavailable.
    - [RISK] Next pass should rerun the exact curl command when local Merlin is up and attach returned `/merlin/operations/capabilities` payload.
5. `guild` priority=80 (dirty=46, todo_hits=48, next_pass_hits=1, runtime_blocked_now=True)
    - [RISK] Merlin availability risk: latest capabilities probe failed (`localhost:8001` unavailable), so runtime selection currently degrades to `legacy_capability_fallback`.
    - [RISK] Backend contract risk: even when capabilities are available, execution may return `HTTP_ERROR`; this is now mapped deterministically to `legacy_contract_mismatch_fallback`, but backend/endpoint alignment is still required.
    - [RISK] Next pass 1: stabilize local Merlin service uptime and repeat live capability + execute evidence in a single capture window.
6. `MyFortress` priority=63 (dirty=53, todo_hits=0, next_pass_hits=2, runtime_blocked_now=False)
    - [RISK] This pass validates deterministic envelope/fallback semantics without live Merlin endpoint calls.
    - [RISK] Next pass should add a local capabilities fixture from live Merlin payload and run one live probe when endpoint is available.
7. `Library` priority=43 (dirty=12, todo_hits=0, next_pass_hits=20, runtime_blocked_now=True)
    - [RISK] Strict live checks still fail while Merlin is unreachable on `localhost:8001`; expected behavior under `--strict-reachable`.
    - [RISK] `CP6_REQUIRE_MERLIN_LIVE=true` now depends on explicitly configured URL/key contract and will fail fast on misconfiguration (`config_error`).
    - [RISK] Next pass: apply real CI values for `CP6_MERLIN_CAPABILITIES_URL` and `CP6_MERLIN_API_KEY` in the target runner environment, then enable strict gate there.
8. `AAS` priority=36 (dirty=7, todo_hits=47, next_pass_hits=32, runtime_blocked_now=False)
    - [RISK] Merlin currently runs with `MERLIN_DISABLE_PROMETHEUS_METRICS=1`; if metrics are required in this environment, instrumentator wiring should be finalized before production-like use.
    - [RISK] Live proof now covers both expected branches (`VALIDATION_ERROR` and `RESEARCH_MANAGER_READ_ONLY`); next pass can wire `run_merlin_live_runtime_proof.py` into scheduled governance automation.
