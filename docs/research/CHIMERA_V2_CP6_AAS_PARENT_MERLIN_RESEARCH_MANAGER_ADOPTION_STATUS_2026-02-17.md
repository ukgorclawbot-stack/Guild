# CHIMERA V2 CP6 AAS Parent Merlin Research Manager Adoption Status

Cycle ID: `CHIMERA-V2-RESEARCH-AND-EXECUTION-2026-02-15`
Phase: `CP6 Cross-Repo Orchestration Wave`
Artifact Date Label: `2026-02-17`
Refreshed UTC: `2026-02-19T23:53:24Z`

FUNCTION_STATEMENT
- Refreshed parent-layer CP6 Merlin research-manager adoption with live runtime proof now passing for health, capabilities, success flow (`create -> signal -> brief`), and expected failure branches.

EVIDENCE_REFERENCES
- `core/integrations/merlin_client.py`
- `core/merlin_manager.py`
- `hub.py`
- `core/managers/hub.py`
- `scripts/workspace/with_repo_python.sh`
- `scripts/workspace/shims/python`
- `scripts/governance/validate_merlin_port_lane_policy.py`
- `docs/governance/MERLIN_PORT_LANE_POLICY.md`
- `tests/test_validate_merlin_port_lane_policy.py`
- `scripts/governance/run_merlin_live_runtime_proof.py`
- `tests/test_merlin_manager.py`
- `artifacts/diagnostics/merlin_live_runtime_proof_latest.json`
- `artifacts/diagnostics/hub_merlin_binding_live_proof_latest.json`
- `artifacts/diagnostics/merlin_port_lane_policy_status.json`
- `docs/research/CHIMERA_V2_CP6_AAS_PARENT_MERLIN_RESEARCH_MANAGER_ADOPTION_STATUS_2026-02-17.md`

CHANGES_APPLIED
1. Updated `core/merlin_manager.py` to include health-based runtime detection (`runtime_source=pid|health|none`) so hub status remains accurate when pid files are stale or missing.
2. Updated `core/merlin_manager.py` stop behavior on POSIX to terminate process groups (`killpg`) so launcher + uvicorn stop together when managed by hub.
3. Updated `hub.py` Merlin UX output to include runtime source/health URL and explicit external-unmanaged stop messaging.
4. Added `tests/test_merlin_manager.py` covering health fallback, start short-circuit, early-exit external runtime mapping, unmanaged stop handling, and process-group stop signaling.
5. Added repo-local Python shim wrappers (`scripts/workspace/shims/python`, `scripts/workspace/with_repo_python.sh`) so required `python -c` style checks can run deterministically without host-level alias changes.
6. Added Merlin lane policy contract `docs/governance/MERLIN_PORT_LANE_POLICY.md` (`hub.py` lane = `8000`, runtime-proof lane = `8001`).
7. Added fail-closed validator `scripts/governance/validate_merlin_port_lane_policy.py` plus tests in `tests/test_validate_merlin_port_lane_policy.py`.
8. Wired Merlin lane-policy validation into `scripts/check_governance_guardrails.sh` so governance runs now enforce lane drift checks automatically.
9. Updated this parent-layer adoption artifact with current command outcomes.

VERIFICATION_COMMANDS_RUN
1. `python -c "from core.integrations.merlin_client import MerlinClient; c=MerlinClient(); a=c.build_research_manager_session_create_payload(objective='o'); b=c.build_research_manager_session_signal_add_payload(session_id='s',source='src',claim='claim',confidence=0.7); d=c.build_research_manager_brief_get_payload(session_id='s'); assert a and b and d; print('PASS create->signal->brief payload builders')"`
   - Outcome: PASS
   - Result: `PASS create->signal->brief payload builders`
2. `python3 -c "from core.integrations.merlin_client import MerlinClient; c=MerlinClient(); a=c.build_research_manager_session_create_payload(objective='o'); b=c.build_research_manager_session_signal_add_payload(session_id='s',source='src',claim='claim',confidence=0.7); d=c.build_research_manager_brief_get_payload(session_id='s'); assert a and b and d; print('PASS create->signal->brief payload builders')"`
   - Outcome: PASS
   - Result: `PASS create->signal->brief payload builders`
3. `python3 -c "from core.integrations.merlin_client import MerlinClient; c=MerlinClient(); a=c.build_operation_envelope(operation_name='merlin.research.manager.session.create', payload=c.build_research_manager_session_create_payload(objective='o')); b=c.build_operation_envelope(operation_name='merlin.research.manager.session.signal.add', payload=c.build_research_manager_session_signal_add_payload(session_id='s',source='src',claim='claim',confidence=0.7)); d=c.build_operation_envelope(operation_name='merlin.research.manager.brief.get', payload=c.build_research_manager_brief_get_payload(session_id='s')); assert a['operation']['name']=='merlin.research.manager.session.create' and b['operation']['name']=='merlin.research.manager.session.signal.add' and d['operation']['name']=='merlin.research.manager.brief.get'; print('PASS create->signal->brief envelope flow')"`
   - Outcome: PASS
   - Result: `PASS create->signal->brief envelope flow`
4. `python -c "from core.integrations.merlin_client import MerlinClient; c=MerlinClient(); ro=c.map_research_manager_fallback({'success':False,'data':{'payload':{'error':{'code':'RESEARCH_MANAGER_READ_ONLY'}}}}); ve=c.map_research_manager_fallback({'success':False,'data':{'payload':{'error':{'code':'VALIDATION_ERROR'}}}}); assert ro and ve and ro.get('code')=='RESEARCH_MANAGER_READ_ONLY' and ve.get('code')=='VALIDATION_ERROR'; print('PASS expected failure branches')"`
   - Outcome: PASS
   - Result: `PASS expected failure branches`
5. `python3 -c "from core.integrations.merlin_client import MerlinClient; c=MerlinClient(); ro=c.map_research_manager_fallback({'success':False,'data':{'payload':{'error':{'code':'RESEARCH_MANAGER_READ_ONLY'}}}}); ve=c.map_research_manager_fallback({'success':False,'data':{'payload':{'error':{'code':'VALIDATION_ERROR'}}}}); assert ro and ve and ro.get('code')=='RESEARCH_MANAGER_READ_ONLY' and ve.get('code')=='VALIDATION_ERROR'; print('PASS expected failure branches')"`
   - Outcome: PASS
   - Result: `PASS expected failure branches`
6. `python -c "from pathlib import Path; print(Path('docs/research/CHIMERA_V2_CP6_AAS_PARENT_MERLIN_RESEARCH_MANAGER_ADOPTION_STATUS_2026-02-17.md').exists(), Path('docs/research/CHIMERA_V2_CP6_HUB_MERLIN_RESEARCH_MANAGER_BINDING_STATUS_2026-02-17.md').exists())"`
   - Outcome: PASS
   - Result: `True True`
7. `python3 -c "from pathlib import Path; print(Path('docs/research/CHIMERA_V2_CP6_AAS_PARENT_MERLIN_RESEARCH_MANAGER_ADOPTION_STATUS_2026-02-17.md').exists(), Path('docs/research/CHIMERA_V2_CP6_HUB_MERLIN_RESEARCH_MANAGER_BINDING_STATUS_2026-02-17.md').exists())"`
   - Outcome: PASS
   - Result: `True True`
8. `/mnt/c/Dev\ library/AaroneousAutomationSuite/.venv_wsl/bin/python scripts/governance/run_merlin_live_runtime_proof.py --base-url http://127.0.0.1:8001 --api-key merlin-secret-key --verify-read-only-branch --auto-start --disable-metrics-on-start`
   - Outcome: PASS
   - Result: `artifacts/diagnostics/merlin_live_runtime_proof_latest.json` emitted with:
     - `health.ok=true` (HTTP 200)
     - `capabilities.required_research_operations_present=true`
     - `success_flow.sequence=create->signal->brief` with `create_http_status=200`, `signal_http_status=200`, `brief_http_status=200`
     - `expected_failure_invalid_session.error_code=VALIDATION_ERROR` (HTTP 422)
     - `expected_failure_read_only.error_code=RESEARCH_MANAGER_READ_ONLY` (HTTP 403)
9. `python3 -c "import json; from pathlib import Path; obj=json.loads(Path('artifacts/diagnostics/merlin_live_runtime_proof_latest.json').read_text(encoding='utf-8')); checks=obj['checks']; assert checks['health']['ok'] is True; assert checks['success_flow']['sequence']=='create->signal->brief'; assert checks['success_flow']['trace']['create']['correlation_id']; assert checks['expected_failure_invalid_session']['error_code']=='VALIDATION_ERROR'; assert checks['expected_failure_read_only']['error_code']=='RESEARCH_MANAGER_READ_ONLY'; assert checks['expected_failure_read_only']['trace']['correlation_id']; print('PASS live proof trace assertions')"`
   - Outcome: PASS
   - Result: `PASS live proof trace assertions` (create correlation ID `cc242ac2-f716-4ef7-aa81-2063e92de566`, read-only correlation ID `580a4ea8-9ddd-41d3-a63b-4220d49c1f60`)
10. `set -euo pipefail; cd "Merlin"; MERLIN_API_KEY=merlin-secret-key MERLIN_DISABLE_PROMETHEUS_METRICS=1 /mnt/c/Dev\ library/AaroneousAutomationSuite/.venv_wsl/bin/python -m uvicorn merlin_api_server:app --host 127.0.0.1 --port 8001 > ../artifacts/diagnostics/merlin_cap_probe_server.log 2>&1 & PID=$!; trap 'kill "$PID" >/dev/null 2>&1 || true' EXIT; for i in $(seq 1 40); do if curl -fsS "http://127.0.0.1:8001/health" >/dev/null 2>&1; then break; fi; sleep 0.5; done; curl -sS -H "X-Merlin-Key: merlin-secret-key" http://127.0.0.1:8001/merlin/operations/capabilities | python3 -c "import sys,json; d=json.load(sys.stdin); names=[c['name'] if isinstance(c,dict) else c for c in d.get('capabilities',[])]; req=['merlin.research.manager.session.create','merlin.research.manager.sessions.list','merlin.research.manager.session.get','merlin.research.manager.session.signal.add','merlin.research.manager.brief.get']; print('required_present=' + str(all(r in names for r in req))); print('capability_count=' + str(len(names)))"`
   - Outcome: PASS
   - Result: `required_present=True`, `capability_count=52`
11. `python3 -c "import json;from pathlib import Path; obj=json.loads(Path('artifacts/diagnostics/hub_merlin_binding_live_proof_latest.json').read_text(encoding='utf-8')); c=obj['checks']; assert c['health_after_hub_start']['ok'] is True; assert c['capability_gate']['enabled'] is True; assert c['success_flow']['sequence']=='create->signal->brief'; assert c['success_flow']['create_flow_path']=='research_manager_operations'; assert c['expected_failure_invalid_session']['error_code']=='VALIDATION_ERROR'; print('PASS hub binding live proof assertions')"`
   - Outcome: PASS
   - Result: `PASS hub binding live proof assertions`
12. `python3 -c "from core.integrations.merlin_client import MerlinClient; c=MerlinClient(base_url='http://127.0.0.1:8000', api_key='merlin-secret-key'); create=c.create_research_session(objective='hub scope validation flow'); assert create.get('success') and (create.get('flow') or {}).get('path')=='research_manager_operations'; sid=((create.get('data') or {}).get('payload') or {}).get('session',{}).get('session_id'); assert sid; signal=c.add_research_signal(session_id=sid, source='hub_scope_validation', claim='proof', confidence=0.8); brief=c.get_research_brief(session_id=sid); assert signal.get('success') and brief.get('success'); assert (signal.get('flow') or {}).get('path')=='research_manager_operations'; assert (brief.get('flow') or {}).get('path')=='research_manager_operations'; print('PASS hub-targeted create->signal->brief via port 8000', sid)"`
   - Outcome: PASS
   - Result: `PASS hub-targeted create->signal->brief via port 8000 8ab0a1bb2f864b4abd01ce5972ee78fb`
13. `python3 -c "from core.integrations.merlin_client import MerlinClient; c=MerlinClient(base_url='http://127.0.0.1:8000', api_key='merlin-secret-key'); bad=c.get_research_session(session_id='../bad'); err=((bad.get('data') or {}).get('payload') or {}).get('error') or {}; code=err.get('code'); fb=c.map_research_manager_fallback({'success':bool(bad.get('success')),'data':bad.get('data'),'error':bad.get('error')}); assert (bad.get('flow') or {}).get('path')=='research_manager_operations_error'; assert code=='VALIDATION_ERROR'; assert fb and fb.get('code')=='VALIDATION_ERROR'; print('PASS hub-targeted expected failure VALIDATION_ERROR')"`
   - Outcome: PASS
   - Result: `PASS hub-targeted expected failure VALIDATION_ERROR`
14. `python3 -m pytest -q tests/test_merlin_manager.py`
   - Outcome: PASS
   - Result: `5 passed`
15. `python3 -m pytest -q tests/test_merlin_research_manager_consumer.py tests/test_run_merlin_live_runtime_proof.py`
   - Outcome: PASS
   - Result: `11 passed`
16. `"/mnt/c/Dev library/AaroneousAutomationSuite/.venv_wsl/bin/python" hub.py merlin status`
   - Outcome: PASS
   - Result: `Merlin status: RUNNING`, `Runtime Source: health` when unmanaged runtime was detected.
17. `"/mnt/c/Dev library/AaroneousAutomationSuite/.venv_wsl/bin/python" hub.py merlin stop`
   - Outcome: PASS
   - Result: explicit non-destructive protection branch: `external runtime is healthy but not managed by this pid file`.
18. `"/mnt/c/Dev library/AaroneousAutomationSuite/.venv_wsl/bin/python" hub.py merlin start`
   - Outcome: PASS
   - Result: `Merlin started (PID 448482)`; follow-up `hub.py merlin start` returned `Merlin already running via pid ...` confirming deduped running-state detection.
19. `"/mnt/c/Dev library/AaroneousAutomationSuite/.venv_wsl/bin/python" hub.py merlin stop`
   - Outcome: PASS
   - Result: `Merlin stopped (PID 448482)` and no residual `uvicorn merlin_api_server:app` process remained after cleanup.
20. `bash scripts/workspace/with_repo_python.sh python -c "from core.integrations.merlin_client import MerlinClient; c=MerlinClient(); a=c.build_research_manager_session_create_payload(objective='o'); b=c.build_research_manager_session_signal_add_payload(session_id='s',source='src',claim='claim',confidence=0.7); d=c.build_research_manager_brief_get_payload(session_id='s'); assert a and b and d; print('PASS create->signal->brief payload builders')"`
   - Outcome: PASS
   - Result: `PASS create->signal->brief payload builders`
21. `bash scripts/workspace/with_repo_python.sh python -c "from core.integrations.merlin_client import MerlinClient; c=MerlinClient(); ro=c.map_research_manager_fallback({'success':False,'data':{'payload':{'error':{'code':'RESEARCH_MANAGER_READ_ONLY'}}}}); ve=c.map_research_manager_fallback({'success':False,'data':{'payload':{'error':{'code':'VALIDATION_ERROR'}}}}); assert ro and ve and ro.get('code')=='RESEARCH_MANAGER_READ_ONLY' and ve.get('code')=='VALIDATION_ERROR'; print('PASS expected failure branches')"`
   - Outcome: PASS
   - Result: `PASS expected failure branches`
22. `bash scripts/workspace/with_repo_python.sh python -c "from pathlib import Path; print(Path('docs/research/CHIMERA_V2_CP6_AAS_PARENT_MERLIN_RESEARCH_MANAGER_ADOPTION_STATUS_2026-02-17.md').exists(), Path('docs/research/CHIMERA_V2_CP6_HUB_MERLIN_RESEARCH_MANAGER_BINDING_STATUS_2026-02-17.md').exists())"`
   - Outcome: PASS
   - Result: `True True`
23. `python3 scripts/governance/validate_merlin_port_lane_policy.py --json-out artifacts/diagnostics/merlin_port_lane_policy_status.json`
   - Outcome: PASS
   - Result: `status: ok` (`errors: 0`) and artifact written.
24. `python3 -m pytest -q tests/test_validate_merlin_port_lane_policy.py tests/test_merlin_manager.py tests/test_merlin_research_manager_consumer.py tests/test_run_merlin_live_runtime_proof.py`
   - Outcome: PASS
   - Result: `19 passed`
25. `python scripts/governance/run_merlin_live_runtime_proof.py --base-url http://127.0.0.1:8001 --api-key merlin-secret-key --verify-read-only-branch --auto-start --disable-metrics-on-start`
   - Outcome: FAIL
   - Result: system interpreter lacks Merlin runtime parity for harness-managed startup; health check on `8001` refused.
26. `/mnt/c/Dev\ library/AaroneousAutomationSuite/.venv_wsl/bin/python scripts/governance/run_merlin_live_runtime_proof.py --base-url http://127.0.0.1:8001 --api-key merlin-secret-key --verify-read-only-branch --auto-start --disable-metrics-on-start`
   - Outcome: PASS
   - Result: `artifacts/diagnostics/merlin_live_runtime_proof_latest.json` refreshed; `create->signal->brief`, `VALIDATION_ERROR`, and `RESEARCH_MANAGER_READ_ONLY` checks all passed.
27. `bash scripts/check_governance_guardrails.sh --emit-json artifacts/diagnostics/governance_guardrails_status.json`
   - Outcome: PASS
   - Result: governance bundle includes `merlin-port-lane-policy-validate` with `status: ok`; emitted JSON contains `checks.merlin_port_lane_policy=true`.
28. `python -m pytest -q tests/test_collect_composition_maelstrom_cp4a_status.py tests/test_collect_composition_maelstrom_cp5_status.py tests/test_collect_composition_maelstrom_cp6_status.py tests/test_orchestrator_release_posture.py tests/test_orchestrator_weekly_digest.py tests/test_append_composition_maelstrom_cp3_canary_status.py tests/test_run_cp4a_evidence_refresh_loop.py`
   - Outcome: PASS
   - Result: `20 passed`

ARTIFACTS_PRODUCED
- `docs/research/CHIMERA_V2_CP6_AAS_PARENT_MERLIN_RESEARCH_MANAGER_ADOPTION_STATUS_2026-02-17.md`
- `artifacts/diagnostics/merlin_live_runtime_proof_latest.json`
- `artifacts/diagnostics/hub_merlin_binding_live_proof_latest.json`
- `docs/governance/MERLIN_PORT_LANE_POLICY.md`
- `artifacts/diagnostics/merlin_port_lane_policy_status.json`

RISKS_AND_NEXT_PASS
1. Host-level `python` is now available; keep CP6 runtime-proof execution pinned to `.venv_wsl/bin/python` for Merlin dependency parity.
2. Port-lane policy is now codified and enforced in governance guardrails; keep `check_governance_guardrails.sh` in regular gates to prevent `8000/8001` drift.

## 2026-02-20 Venv Live-Proof Refresh

- Refresh UTC: `2026-02-20T12:41:21Z`
- `python -c "from core.integrations.merlin_client import MerlinClient; c=MerlinClient(); a=c.build_research_manager_session_create_payload(objective='o'); b=c.build_research_manager_session_signal_add_payload(session_id='s',source='src',claim='claim',confidence=0.7); d=c.build_research_manager_brief_get_payload(session_id='s'); assert a and b and d; print('PASS create->signal->brief payload builders')"`
  - Outcome: PASS (`PASS create->signal->brief payload builders`)
- `python -c "from core.integrations.merlin_client import MerlinClient; c=MerlinClient(); ro=c.map_research_manager_fallback({'success':False,'data':{'payload':{'error':{'code':'RESEARCH_MANAGER_READ_ONLY'}}}}); ve=c.map_research_manager_fallback({'success':False,'data':{'payload':{'error':{'code':'VALIDATION_ERROR'}}}}); assert ro and ve and ro.get('code')=='RESEARCH_MANAGER_READ_ONLY' and ve.get('code')=='VALIDATION_ERROR'; print('PASS expected failure branches')"`
  - Outcome: PASS (`PASS expected failure branches`)
- `python -c "from pathlib import Path; print(Path('docs/research/CHIMERA_V2_CP6_AAS_PARENT_MERLIN_RESEARCH_MANAGER_ADOPTION_STATUS_2026-02-17.md').exists(), Path('docs/research/CHIMERA_V2_CP6_HUB_MERLIN_RESEARCH_MANAGER_BINDING_STATUS_2026-02-17.md').exists())"`
  - Outcome: PASS (`True True`)
- `python scripts/governance/run_merlin_live_runtime_proof.py --base-url http://127.0.0.1:8001 --api-key merlin-secret-key --verify-read-only-branch --auto-start --disable-metrics-on-start`
  - Outcome: PASS (`artifacts/diagnostics/merlin_live_runtime_proof_latest.json`)
  - Evidence: `managed_python` resolves to repo venv (`.venv` or `.venv_wsl`), `success_sequence=create->signal->brief`, `invalid_code=VALIDATION_ERROR`, `readonly_code=RESEARCH_MANAGER_READ_ONLY`
- `python scripts/governance/run_hub_merlin_binding_live_proof.py --base-url http://127.0.0.1:8000 --api-key merlin-secret-key`
  - Outcome: PASS (`artifacts/diagnostics/hub_merlin_binding_live_proof_latest.json`)
  - Evidence: `generated_at_utc=2026-02-20T12:41:21Z`, `capability_gate.enabled=True`, `success_flow.sequence=create->signal->brief`, `success_flow.create_flow_path=research_manager_operations`, `expected_failure_invalid_session.error_code=VALIDATION_ERROR`, `fallback_code=VALIDATION_ERROR`.
- `python -m pytest -q tests/test_merlin_research_manager_consumer.py tests/test_run_merlin_live_runtime_proof.py tests/test_run_hub_merlin_binding_live_proof.py`
  - Outcome: PASS
  - Evidence: `17 passed` (consumer capability/fallback + both live-proof runners).
- `python scripts/governance/verify_merlin_live_proofs.py --merlin-artifact artifacts/diagnostics/merlin_live_runtime_proof_latest.json --hub-artifact artifacts/diagnostics/hub_merlin_binding_live_proof_latest.json`
  - Outcome: PASS
  - Evidence: validator reports both artifacts as PASS with latest generated timestamps and venv-scoped managed runtime python.
- `python scripts/governance/run_merlin_live_proof_suite.py --runtime-base-url http://127.0.0.1:8001 --hub-base-url http://127.0.0.1:8000 --api-key merlin-secret-key`
  - Outcome: PASS (`artifacts/diagnostics/merlin_live_proof_suite_latest.json`)
  - Evidence: `generated_at_utc=2026-02-20T12:41:21Z`, `success=True`, `failure_count=0`, `steps=runtime_live_proof,hub_binding_live_proof,verify_live_proof_artifacts`.
- `bash scripts/governance/merlin_live_proof_suite_scheduled_run.sh -DryRun`
  - Outcome: PASS
  - Evidence: prints scheduler run plan and command projection for `run_merlin_live_proof_suite.py`.
- `bash scripts/governance/install_merlin_live_proof_suite_scheduler.sh -DryRun`
  - Outcome: PASS
  - Evidence: prints scheduler install plan (`TaskName=AAS_Merlin_LiveProofSuite_30m`, `EveryMinutes=30`, `AtLogon=False`).
- `bash scripts/governance/install_merlin_live_proof_suite_scheduler.sh -TaskName AAS_Merlin_LiveProofSuite_30m -EveryMinutes 30 -AtLogon`
  - Outcome: PASS
  - Evidence: scheduler installed via `Register-ScheduledTask`.
- `bash scripts/governance/install_merlin_live_proof_suite_scheduler.sh -TaskName AAS_Merlin_LiveProofSuite_30m -Status`
  - Outcome: PASS
  - Evidence: `State: Ready`, `LastResult: 0`, `NextRun` populated; scheduler index log shows latest run `done exit=0`.
- Result: plain `python` invocation now succeeds and the managed runtime path is venv-backed by default.

## 2026-02-20 Scheduler Reliability Hardening

- Updated `scripts/governance/merlin_live_proof_suite_scheduled_run.ps1` to:
  - capture native process exit status via `Start-Process -PassThru -Wait` instead of `$LASTEXITCODE` dependence,
  - run with single-instance mutex (`Global\AAS_MerlinLiveProofSuiteScheduler`) to prevent overlap churn,
  - preserve deterministic run-log evidence (`run_log` + `done exit=...`).
- Updated `scripts/governance/check_merlin_live_proof_scheduler_health.py` local-time parsing to convert scheduler timestamps to UTC before staleness checks.
- `bash scripts/governance/merlin_live_proof_suite_scheduled_run.sh`
  - Outcome: PASS (`EXIT:0`)
  - Evidence: latest index log includes `done exit=0` and latest run-log file is non-empty.
- overlap simulation:
  - Command: `(bash scripts/governance/merlin_live_proof_suite_scheduled_run.sh ...) & sleep 1; bash scripts/governance/merlin_live_proof_suite_scheduled_run.sh ...`
  - Outcome: PASS (`RUN1:0`, `RUN2:0`)
  - Evidence: index log includes `skip reason=lock-held mutex=Global\AAS_MerlinLiveProofSuiteScheduler`.
- `python3 scripts/governance/check_merlin_live_proof_scheduler_health.py --log-path artifacts/automation/merlin_live_proof_suite_scheduler.log --max-age-minutes 90 --json-out artifacts/diagnostics/merlin_live_proof_scheduler_health.json`
  - Outcome: PASS (`latest_done=2026-02-20T16:05:32Z`, `exit=0`)
- `python3 -m pytest -q tests/test_merlin_live_proof_scheduler_shell_scripts.py tests/test_check_merlin_live_proof_scheduler_health.py`
  - Outcome: PASS (`6 passed`)

## 2026-02-20 CI Gate Wiring Refresh

- `.github/workflows/ci.yml` now includes:
  - CP6 payload/fallback smoke commands (`create->signal->brief` builders + expected failure mapping).
  - scheduler-health parser report-only command that emits
    `artifacts/diagnostics/merlin_live_proof_scheduler_health.json`.
  - diagnostics upload for `artifacts/diagnostics/merlin_live_proof_scheduler_health.json`.
- `scripts/governance/check_merlin_live_proof_scheduler_health.py` now writes JSON output in report-only mode even when scheduler log is missing (`reasons=["log_not_found"]`).
- `python3 -m pytest -q tests/test_check_merlin_live_proof_scheduler_health.py tests/test_merlin_live_proof_scheduler_shell_scripts.py`
  - Outcome: PASS (`7 passed`)
