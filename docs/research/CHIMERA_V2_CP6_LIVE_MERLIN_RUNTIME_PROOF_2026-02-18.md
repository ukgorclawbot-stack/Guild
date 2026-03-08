# CHIMERA V2 CP6 Live Merlin Runtime Proof

FUNCTION_STATEMENT
- Brought up Merlin locally with required dependencies and captured live runtime proof for capability discovery, success envelope flow (`create -> signal -> brief`), and expected failure branch (`VALIDATION_ERROR` via invalid `session_id`).

EVIDENCE_REFERENCES
- `Merlin/merlin_api_server.py`
- `Merlin/artifacts/merlin_server_8001.log`
- `artifacts/diagnostics/merlin_live_startup_proof_2026-02-18.json`
- `Maelstrom/scripts/probe_merlin_research_manager_capabilities.py`

CHANGES_APPLIED
1. Installed Merlin prerequisites from `Merlin/requirements-dev.txt` in local runtime.
2. Hardened Merlin startup instrumentation path in `Merlin/merlin_api_server.py` to avoid startup failure when middleware instrumentation is attempted after app start.
3. Launched Merlin on `http://localhost:8001` and recorded live proof artifact.
4. Added automated smoke gate script: `scripts/governance/run_merlin_live_runtime_proof.py` with unit coverage in `tests/test_run_merlin_live_runtime_proof.py`.

VERIFICATION_COMMANDS_RUN
1. `python3 -m pip install -r requirements-dev.txt`
   - Outcome: PASS
   - Result: missing runtime modules installed (including `python-jose`, `prometheus-fastapi-instrumentator`, `slowapi`).

2. `MERLIN_API_KEY=merlin-secret-key MERLIN_DISABLE_PROMETHEUS_METRICS=1 nohup python3 -m uvicorn merlin_api_server:app --host 0.0.0.0 --port 8001 > artifacts/merlin_server_8001.log 2>&1 &`
   - Outcome: PASS
   - Result: Merlin started and bound to port `8001` (log confirms startup complete).

3. `curl -sS http://localhost:8001/health`
   - Outcome: PASS
   - Result: `{"status":"ok","platform":"Windows","execution_mode":"safe"}`.

4. `curl -sS -H "X-Merlin-Key: merlin-secret-key" http://localhost:8001/merlin/operations/capabilities`
   - Outcome: PASS
   - Result: capability manifest includes all five research-manager operations.

5. `python3 - <<'PY' ... live create/signal/brief + invalid-session operation checks ... PY`
   - Outcome: PASS
   - Result: `create_http=200`, `signal_http=200`, `brief_http=200`, invalid branch `http_status=422`, `error_code=VALIDATION_ERROR`; artifact written.

6. `python3 scripts/probe_merlin_research_manager_capabilities.py --base-url http://localhost:8001 --require-research-manager --xunit-summary`
   - Outcome: PASS
   - Result: `status=PASS`, `selected_path=research_manager`, xUnit summary passed.

7. `MERLIN_API_KEY=merlin-secret-key MERLIN_DISABLE_PROMETHEUS_METRICS=1 MERLIN_RESEARCH_MANAGER_READ_ONLY=1 nohup python3 -m uvicorn merlin_api_server:app --host 0.0.0.0 --port 8002 > artifacts/merlin_server_8002_readonly.log 2>&1 &`
   - Outcome: PASS
   - Result: temporary read-only Merlin instance started for direct error-branch verification.

8. `python3 - <<'PY' ... POST /merlin/operations with merlin.research.manager.session.create to http://localhost:8002 ... PY`
   - Outcome: PASS
   - Result: `http_status=403`, `error_code=RESEARCH_MANAGER_READ_ONLY`.

9. `powershell.exe -NoProfile -Command '$p = Get-NetTCPConnection -LocalPort 8002 | Select-Object -First 1 -ExpandProperty OwningProcess; if ($p) { Stop-Process -Id $p -Force; Write-Output "stopped:$p" } else { Write-Output "stopped:none" }'`
   - Outcome: PASS
   - Result: temporary read-only instance stopped (`stopped:237672`).

10. `python3 scripts/governance/run_merlin_live_runtime_proof.py --repo-root . --base-url http://localhost:8001 --api-key merlin-secret-key --artifact artifacts/diagnostics/merlin_live_runtime_proof_latest.json --verify-read-only-branch --disable-metrics-on-start`
   - Outcome: PASS
   - Result: automated smoke gate emitted a full proof artifact with success flow and both expected failure branches.

11. `python3 -m pytest -q tests/test_run_merlin_live_runtime_proof.py`
   - Outcome: PASS
   - Result: `3 passed`.

ARTIFACTS_PRODUCED
- `artifacts/diagnostics/merlin_live_startup_proof_2026-02-18.json`
- `artifacts/diagnostics/merlin_live_runtime_proof_latest.json`
- `Merlin/artifacts/merlin_server_8001.log`
- `Merlin/artifacts/merlin_server_8002_readonly.log`
- `Library/artifacts/diagnostics/merlin_capabilities_live_2026-02-18.json`
- `MyFortress/artifacts/diagnostics/merlin_capabilities_live_2026-02-18.json`
- `Workbench/artifacts/diagnostics/merlin_capabilities_live_2026-02-18.json`

RISKS_AND_NEXT_PASS
1. Metrics-enabled managed runtime proof now passes in this environment; `MERLIN_DISABLE_PROMETHEUS_METRICS=1` remains a compatibility fallback, not a hard runtime dependency.
2. Live proof now covers both expected branches (`VALIDATION_ERROR` and `RESEARCH_MANAGER_READ_ONLY`) and is already wired into scheduled governance automation; next pass is cadence-health monitoring via `artifacts/automation/merlin_live_proof_suite_scheduler.log`.

## 2026-02-20 Refresh

FUNCTION_STATEMENT
- Revalidated live runtime proof with plain `python` invocation and confirmed managed startup now resolves to a repo venv path (`.venv` or `.venv_wsl`) automatically.

EVIDENCE_REFERENCES
- `scripts/governance/run_merlin_live_runtime_proof.py`
- `scripts/governance/run_hub_merlin_binding_live_proof.py`
- `tests/test_run_merlin_live_runtime_proof.py`
- `tests/test_run_hub_merlin_binding_live_proof.py`
- `artifacts/diagnostics/merlin_live_runtime_proof_latest.json`
- `artifacts/diagnostics/hub_merlin_binding_live_proof_latest.json`

VERIFICATION_COMMANDS_RUN
1. `python scripts/governance/run_merlin_live_runtime_proof.py --base-url http://127.0.0.1:8001 --api-key merlin-secret-key --verify-read-only-branch --auto-start --disable-metrics-on-start`
   - Outcome: PASS
   - Result: `artifacts/diagnostics/merlin_live_runtime_proof_latest.json`
2. `python - <<'PY' ... read managed python + check result codes from merlin_live_runtime_proof_latest.json ... PY`
   - Outcome: PASS
   - Result: `managed_python` resolves to repo venv (`.venv` or `.venv_wsl`), `health_ok=True`, `success_sequence=create->signal->brief`, `invalid_code=VALIDATION_ERROR`, `readonly_code=RESEARCH_MANAGER_READ_ONLY`.
3. `python -m pytest -q tests/test_run_merlin_live_runtime_proof.py`
   - Outcome: PASS
   - Result: `6 passed`.
4. `python scripts/governance/run_hub_merlin_binding_live_proof.py --base-url http://127.0.0.1:8000 --api-key merlin-secret-key`
   - Outcome: PASS
   - Result: `artifacts/diagnostics/hub_merlin_binding_live_proof_latest.json` refreshed with `success_flow.sequence=create->signal->brief` and expected invalid-session branch `error_code=VALIDATION_ERROR`.
5. `python -m pytest -q tests/test_run_hub_merlin_binding_live_proof.py`
   - Outcome: PASS
   - Result: `4 passed`.
6. `python -m pytest -q tests/test_merlin_research_manager_consumer.py tests/test_run_merlin_live_runtime_proof.py tests/test_run_hub_merlin_binding_live_proof.py`
   - Outcome: PASS
   - Result: `17 passed`.
7. `python scripts/governance/verify_merlin_live_proofs.py --merlin-artifact artifacts/diagnostics/merlin_live_runtime_proof_latest.json --hub-artifact artifacts/diagnostics/hub_merlin_binding_live_proof_latest.json`
   - Outcome: PASS
   - Result: validator output reports both artifacts as PASS with latest generated timestamps and venv-scoped managed runtime python.
8. `python scripts/governance/run_merlin_live_proof_suite.py --runtime-base-url http://127.0.0.1:8001 --hub-base-url http://127.0.0.1:8000 --api-key merlin-secret-key`
   - Outcome: PASS
   - Result: `artifacts/diagnostics/merlin_live_proof_suite_latest.json` with `success=True` and zero failed steps.
9. `python scripts/governance/check_merlin_live_proof_scheduler_health.py --log-path artifacts/automation/merlin_live_proof_suite_scheduler.log --max-age-minutes 90 --json-out artifacts/diagnostics/merlin_live_proof_scheduler_health.json`
   - Outcome: PASS
   - Result: scheduler health check passed using latest `done exit=0` record and emitted `artifacts/diagnostics/merlin_live_proof_scheduler_health.json`.

ARTIFACTS_PRODUCED
- `artifacts/diagnostics/merlin_live_runtime_proof_latest.json` (refreshed)
- `artifacts/diagnostics/hub_merlin_binding_live_proof_latest.json` (refreshed)
- `artifacts/diagnostics/merlin_live_proof_suite_latest.json` (new)
- `artifacts/diagnostics/merlin_live_proof_scheduler_health.json` (new)

RISKS_AND_NEXT_PASS
1. Keep `.venv_wsl` provisioned in repo bootstrap paths because managed runtime proof now depends on that interpreter priority.
2. Scheduled gate is now enabled (`AAS_Merlin_LiveProofSuite_30m`) and observed with `LastResult=0`; next pass is to monitor repeated cadence health in `artifacts/automation/merlin_live_proof_suite_scheduler.log`.

## 2026-02-20 Scheduler + CI Hardening Refresh

FUNCTION_STATEMENT
- Hardened scheduled-run reliability and wired CP6 smoke checks into CI with non-blocking scheduler-health reporting.

EVIDENCE_REFERENCES
- `scripts/governance/merlin_live_proof_suite_scheduled_run.ps1`
- `scripts/governance/check_merlin_live_proof_scheduler_health.py`
- `.github/workflows/ci.yml`
- `scripts/check_governance_guardrails.sh`

VERIFICATION_COMMANDS_RUN
1. `bash scripts/governance/merlin_live_proof_suite_scheduled_run.sh`
   - Outcome: PASS
   - Result: wrapper exits `0`; index log records `done exit=0`.
2. `(bash scripts/governance/merlin_live_proof_suite_scheduled_run.sh ...) & sleep 1; bash scripts/governance/merlin_live_proof_suite_scheduled_run.sh ...`
   - Outcome: PASS
   - Result: overlap is controlled with `skip reason=lock-held mutex=Global\AAS_MerlinLiveProofSuiteScheduler`.
3. `python3 scripts/governance/check_merlin_live_proof_scheduler_health.py --log-path artifacts/automation/does_not_exist_scheduler.log --max-age-minutes 90 --report-only --json-out artifacts/diagnostics/merlin_live_proof_scheduler_health_missing_log.json`
   - Outcome: PASS
   - Result: exits `0` and writes JSON with `reasons=["log_not_found"]`.
4. `python3 -m pytest -q tests/test_check_merlin_live_proof_scheduler_health.py tests/test_merlin_live_proof_scheduler_shell_scripts.py`
   - Outcome: PASS
   - Result: `7 passed`.
5. `bash scripts/check_governance_guardrails.sh --emit-json artifacts/diagnostics/governance_guardrails_status.json`
   - Outcome: PASS
   - Result: summary now includes `checks.merlin_scheduler_health` + `merlin_scheduler_health.report`.

ARTIFACTS_PRODUCED
- `artifacts/diagnostics/merlin_live_proof_scheduler_health.json` (refreshed)
- `artifacts/diagnostics/merlin_live_proof_scheduler_health_missing_log.json` (new)
- `artifacts/diagnostics/governance_guardrails_status.json` (refreshed)

## FOLLOW_UP_2026_02_28_VERIFICATION

1. `python3 scripts/governance/run_merlin_live_runtime_proof.py --auto-start --disable-metrics-on-start --verify-read-only-branch --artifact artifacts/diagnostics/merlin_live_runtime_proof_2026-02-28.json`
   - Outcome: PASS
   - Result: live proof succeeded with `capability_count=66`, `create/signal/brief=200/200/200`, invalid-session `VALIDATION_ERROR`, and read-only `RESEARCH_MANAGER_READ_ONLY`.
2. Linux cross-host interpreter probe hardening:
   - Updated `scripts/governance/run_merlin_live_runtime_proof.py` to ignore `OSError` in `_probe_merlin_runtime_python(...)` so incompatible Windows venv executables are skipped instead of crashing (`Exec format error` path).
3. `python3 scripts/governance/run_merlin_live_runtime_proof.py --auto-start --disable-metrics-on-start --verify-read-only-branch --artifact artifacts/diagnostics/merlin_live_runtime_proof_latest.json`
   - Outcome: PASS
   - Result: refreshed canonical latest artifact (`generated_at_utc=2026-02-28T23:11:04Z`) used by governance runtime context.
4. `python3 -m pytest -q tests/test_run_merlin_live_runtime_proof.py`
   - Outcome: PASS (`7 passed`)
5. Governance timeout hardening for long-running orchestration commands:
   - Updated `scripts/governance/run_subcomponent_phase_cycle.py` with internal per-command timeout support (`--command-timeout-seconds`, default `300`, `0` disables).
   - Updated `scripts/governance/run_subcomponent_cycle_audit.py` with the same internal per-command timeout support and options payload capture.
   - Added timeout-path tests:
     - `tests/test_run_subcomponent_phase_cycle.py`
     - `tests/test_run_subcomponent_cycle_audit.py`
   - Verification: `python3 -m pytest -q tests/test_run_subcomponent_cycle_audit.py tests/test_run_subcomponent_phase_cycle.py` -> PASS (`46 passed`).
6. Hub/live-proof suite compatibility hardening:
   - Updated `scripts/governance/run_hub_merlin_binding_live_proof.py` to use direct `/merlin/operations` capability + envelope calls and to skip non-runnable cross-host venv candidates.
   - Updated `scripts/governance/verify_merlin_live_proofs.py` to accept valid managed Python paths outside `.venv` (while rejecting WindowsApps stubs) and to validate both legacy/new hub success-flow field shapes.
   - Verification: `python3 scripts/governance/run_merlin_live_proof_suite.py --runtime-base-url http://127.0.0.1:8001 --hub-base-url http://127.0.0.1:8000 --api-key merlin-secret-key` -> PASS (`success=true`, `failure_count=0`).
7. Scheduler shell fallback hardening (Linux/no-PowerShell):
   - Updated `scripts/governance/merlin_live_proof_suite_scheduled_run.sh` and `scripts/governance/install_merlin_live_proof_suite_scheduler.sh` to gracefully operate without the missing bridge script (`scripts/workspace/_powershell_bridge.sh`), preserve dry-run behavior, and emit scheduler index-log entries in fallback mode.
   - Scheduler health verification refreshed:
     - `python3 scripts/governance/check_merlin_live_proof_scheduler_health.py --log-path artifacts/automation/merlin_live_proof_suite_scheduler.log --max-age-minutes 90 --json-out artifacts/diagnostics/merlin_live_proof_scheduler_health.json`
     - Outcome: PASS (`latest_done exit=0`).

## FOLLOW_UP_2026_03_01_VERIFICATION

1. Re-ran bounded governance script test batches (all PASS):
   - `timeout 240s python3 -m pytest -q tests/test_run_merlin_live_runtime_proof.py`
   - `timeout 300s python3 -m pytest -q tests/test_run_subcomponent_phase_cycle.py tests/test_run_subcomponent_cycle_audit.py`
   - `timeout 300s python3 -m pytest -q tests/test_run_hub_merlin_binding_live_proof.py tests/test_verify_merlin_live_proofs.py`
   - `timeout 300s python3 -m pytest -q tests/test_merlin_live_proof_scheduler_shell_scripts.py`
2. Re-ran live proof suite and scheduler cadence checks (PASS):
   - `timeout 420s python3 scripts/governance/run_merlin_live_proof_suite.py --runtime-base-url http://127.0.0.1:8001 --hub-base-url http://127.0.0.1:8000 --api-key merlin-secret-key`
   - `timeout 420s bash scripts/governance/merlin_live_proof_suite_scheduled_run.sh`
   - `timeout 180s python3 scripts/governance/check_merlin_live_proof_scheduler_health.py --log-path artifacts/automation/merlin_live_proof_suite_scheduler.log --max-age-minutes 90 --json-out artifacts/diagnostics/merlin_live_proof_scheduler_health.json`
   - Latest scheduler status: `latest_done=2026-03-01T00:56:03Z`, `exit=0`.
3. Re-ran bounded cycle orchestrators (PASS):
   - `timeout 300s python3 scripts/governance/run_subcomponent_cycle_audit.py --command-timeout-seconds 180`
   - `timeout 420s python3 scripts/governance/run_subcomponent_phase_cycle.py --run-live-merlin-probe --skip-merlin-tests --command-timeout-seconds 180`
   - Runtime blockers remain `0`.
4. Merlin planner fallback runbook refresh:
   - `(cd Merlin && timeout 700s bash scripts/smoke_planner_fallback_runbook.sh)` -> PASS (planner `149 passed`, schema `104 passed`).
5. Workbench CP6 local checks refresh:
   - `(cd Workbench && timeout 300s python3 -m pytest -q tests/test_merlin_research_manager_consumer.py tests/test_merlin_mock_capabilities_server.py tests/test_run_merlin_cp6_local_checks.py)` -> PASS (`10 passed`).
   - `(cd Workbench && timeout 300s python3 scripts/run_merlin_cp6_local_checks.py --output-json artifacts/diagnostics/merlin_cp6_local_checks_2026-03-01.json)` -> PASS.
6. AndroidApp exact capability probe parity refresh:
   - Captured `AndroidApp/artifacts/diagnostics/merlin_operations_capabilities_probe_2026-03-01.json` using exact documented endpoint in a bounded local Merlin window.
   - Parity vs `..._2026-02-28.json`: capability count `66` vs `66`, required research-manager operations present, `added=0`, `removed=0`.
7. Maelstrom CP6 filter remains environment-blocked on Linux:
   - `timeout 240s dotnet test tests/ProjectMaelstrom.Tests/ProjectMaelstrom.Tests.csproj --filter "FullyQualifiedName~GameCommandGatewayParityTests|FullyQualifiedName~RuntimeOwnershipPlanTests|FullyQualifiedName~OwnershipRollbackPlanTests" -v minimal`
   - Outcome: BLOCKED_ENV (`MSB4019` missing `Microsoft.NET.Sdk.WindowsDesktop.targets`), unchanged requirement for Windows runner.
8. MyFortress direct live endpoint probe refresh:
   - `timeout 180s python3 -m pytest -q MyFortress/tests/test_merlin_research_manager_consumer.py` -> PASS (`4 passed`).
   - Captured `MyFortress/artifacts/diagnostics/merlin_operations_capabilities_probe_2026-03-01.json` via bounded local Merlin window + exact capabilities endpoint probe.
   - `timeout 120s python3 MyFortress/scripts/merlin_research_manager_consumer.py --capabilities-json MyFortress/artifacts/diagnostics/merlin_operations_capabilities_probe_2026-03-01.json` -> PASS (`research_manager_enabled=true`, `missing_core_operations=[]`).
   - Parity vs `artifacts/diagnostics/merlin_operations_capabilities_probe_2026-02-28.json`: count `66` vs `66`, added `0`, removed `0`.
9. guild direct live endpoint probe + targeted routing checks refresh:
   - `timeout 240s python3 -m pytest -q guild/tests/test_merlin_research_manager_consumer.py` -> PASS (`11 passed`).
   - `timeout 240s python3 -m pytest -q guild/tests/test_integration_merlin_research_routing.py -k "test_execute_http_error_after_capability_success_maps_to_contract_mismatch_fallback or test_capability_present_selects_research_flow or test_execute_validation_error_maps_to_validation_repair or test_execute_read_only_response_maps_to_non_mutating_fallback or test_success_flow_create_signal_brief_sequence"` -> PASS (`5 passed, 16 deselected`).
   - `timeout 180s python3 -m pytest -q guild/tests/test_developer_interface_merlin_op.py -k test_run_merlin_operation_dispatches_to_merlin_integration` -> PASS (`1 passed, 3 deselected`).
   - Captured `guild/artifacts/diagnostics/merlin_operations_capabilities_probe_2026-03-01.json` using exact capabilities endpoint in a bounded local Merlin window.
   - Parity vs `artifacts/diagnostics/merlin_operations_capabilities_probe_2026-02-28.json`: count `66` vs `66`, added `0`, removed `0`.
10. Library strict live-probe contract lane refresh:
   - `timeout 240s python3 -m pytest -q Library/scripts/test_chimera_v2_merlin_research_manager_consumer.py Library/scripts/test_chimera_v2_merlin_research_manager_probe.py` -> PASS (`16 passed`).
   - Re-ran strict local live probe in bounded Merlin uptime window and emitted:
     `Library/artifacts/diagnostics/merlin_capabilities_probe_ci_require_flags_live_success_2026-03-01.json`.
   - Result: `probe_status=ok`, `research_manager_enabled=true`, `missing_core_operations=[]`.
   - Remaining blocker is CI-scope only: target runner still needs real `CP6_MERLIN_CAPABILITIES_URL` + `CP6_MERLIN_API_KEY` wiring.
11. Metrics-enabled managed runtime proof sanity check:
   - `timeout 420s python3 scripts/governance/run_merlin_live_runtime_proof.py --auto-start --verify-read-only-branch --artifact artifacts/diagnostics/merlin_live_runtime_proof_no_metrics_disable_2026-03-01.json`
   - Outcome: PASS (`health=200`, `capabilities=200`, `create/signal/brief=200/200/200`, invalid-session `VALIDATION_ERROR`, read-only `RESEARCH_MANAGER_READ_ONLY`).
   - Managed runtime command resolved to `/usr/bin/python3` with no forced `MERLIN_DISABLE_PROMETHEUS_METRICS` override in this run.
12. Merlin planner lane maintenance refresh after scaffold cleanup:
   - `timeout 700s bash Merlin/scripts/smoke_planner_fallback_runbook.sh` (executed from `Merlin/` working directory) -> PASS (`149 + 104` tests).
   - `timeout 240s python3 -m pytest -q Merlin/tests/test_scaffold_incident_regression.py` -> PASS (`3 passed`).
   - `timeout 40s rg -n "TODO|FIXME|TBD" Merlin --glob '!**/.venv/**' --glob '!**/node_modules/**'` -> no matches (Merlin TODO-like markers reduced to zero in cycle audit).
