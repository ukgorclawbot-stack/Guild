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
1. Merlin currently runs with `MERLIN_DISABLE_PROMETHEUS_METRICS=1`; if metrics are required in this environment, instrumentator wiring should be finalized before production-like use.
2. Live proof now covers both expected branches (`VALIDATION_ERROR` and `RESEARCH_MANAGER_READ_ONLY`); next pass can wire `run_merlin_live_runtime_proof.py` into scheduled governance automation.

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
