# Governance Scripts

## Validate Component Registry
```bash
python scripts/governance/validate_component_registry.py
```

Optional strict path check:
```bash
python scripts/governance/validate_component_registry.py --strict-paths
```

## Validate Capability Naming
Non-blocking report (default):
```bash
python scripts/governance/validate_capability_naming.py
```

Blocking mode (CI-style):
```bash
python scripts/governance/validate_capability_naming.py --max-unmapped 0 --fail-on-duplicates
```

Build deterministic alias-candidate proposals from naming diagnostics:
```bash
python scripts/governance/build_capability_alias_candidates.py \
  --input-json artifacts/diagnostics/governance_capability_naming_validation.json \
  --json-out artifacts/diagnostics/capability_alias_candidates.json
```

## Validate Next-Agent Prompt Block
Default scan targets:
- `.aas/alignment/SESSION_MEMORY_*.md`
- `.aas/alignment/HANDOFF_NEXT_AGENT_*.md`

Strict:
```bash
python scripts/governance/validate_next_agent_prompt_block.py --require-files
```

Optional/report-only:
```bash
python scripts/governance/validate_next_agent_prompt_block.py --report-only --json-out artifacts/diagnostics/governance_next_agent_prompt_validation.json
```

CI default:
```bash
python scripts/governance/validate_next_agent_prompt_block.py --require-files --json-out artifacts/diagnostics/governance_next_agent_prompt_validation.json
```

## Generate Next-Agent Prompt Block
Print to stdout:
```bash
python scripts/governance/generate_next_agent_prompt_block.py \
  --task-id AAS-123 \
  --objective "Complete phase 1 wrapper" \
  --status in_progress \
  --primary-repo AaroneousAutomationSuite \
  --first-action "bash scripts/workspace/preflight_scope.sh -SkipApplyProfile" \
  --verify-command "bash scripts/check_governance_guardrails.sh"
```

Apply directly to a handoff file:
```bash
python scripts/governance/generate_next_agent_prompt_block.py \
  --task-id AAS-123 \
  --objective "Complete phase 1 wrapper" \
  --status in_progress \
  --primary-repo AaroneousAutomationSuite \
  --first-action "bash scripts/workspace/preflight_scope.sh -SkipApplyProfile" \
  --verify-command "bash scripts/check_governance_guardrails.sh" \
  --apply-to .aas/alignment/HANDOFF_NEXT_AGENT_2026-02-13.md
```

## Render Codex Prompt (Default Pre-Stage Wiring)
Render base prompt + pre-stage override + auto repo override:
```bash
python scripts/governance/render_codex_prompt.py \
  --task-id AAS-123 \
  --objective "Complete phase 1 wrapper" \
  --repo-path "/mnt/c/Dev library/AaroneousAutomationSuite" \
  --output .aas/alignment/ACTIVE_PROMPT.md
```

Render GPT-5.3-CodeX Xhigh template (with placeholders filled):
```bash
python scripts/governance/render_codex_prompt.py \
  --template gpt53_xhigh \
  --task-id AAS-123 \
  --objective "Complete phase 1 wrapper" \
  --repo-path "/mnt/c/Dev library/AaroneousAutomationSuite" \
  --output .aas/alignment/ACTIVE_PROMPT_GPT53.md
```

List valid override keys:
```bash
python scripts/governance/render_codex_prompt.py --list-repo-keys
```

## Lint Session Memory
Validate required continuity sections:
```bash
python scripts/governance/lint_session_memory.py --require-files --require-checkpoint-entry
```

Optional fallback-ledger strictness:
```bash
python scripts/governance/lint_session_memory.py --require-files --require-fallback-ledger
```

## Session Memory Compaction Check
Recommend compaction for oversized memory artifacts:
```bash
python scripts/governance/check_session_compaction.py --require-files --json-out artifacts/diagnostics/session_memory_compaction.json
```

Fail when compaction is recommended:
```bash
python scripts/governance/check_session_compaction.py --require-files --fail-on-recommend
```

## Handoff Continuity Drill
Run restart/handoff continuity checks and emit evidence:
```bash
python scripts/governance/run_handoff_continuity_drill.py \
  --json-out artifacts/diagnostics/handoff_continuity_drill.json
```

Guild-unavailable simulation mode:
```bash
python scripts/governance/run_handoff_continuity_drill.py \
  --simulate-guild-unavailable \
  --run-guild-fallback-command \
  --guild-fallback-command "python3 scripts/aas_cli.py task list"
```

## Step-Back Telemetry Report
Aggregate step-back recovery/hard-block metrics from trace artifacts:
```bash
python scripts/governance/build_step_back_telemetry.py \
  --trace-dir artifacts/local_agent/work_packet_traces \
  --require-files \
  --json-out artifacts/diagnostics/step_back_telemetry.json
```

Validate fallback playbook bundle (network/tool/dependency absence coverage):
```bash
python scripts/governance/validate_step_back_playbooks.py \
  --playbooks config/governance/step_back_fallback_playbooks.json \
  --json-out artifacts/diagnostics/step_back_playbook_validation.json
```

Validate host-control policy packs against schema and semantic duplicate checks:
```bash
python scripts/governance/validate_host_control_policy_packs.py \
  --policy-packs scripts/governance/host_control_policy_packs.json \
  --schema scripts/governance/schemas/host_control_policy_packs.schema.json \
  --json-out artifacts/diagnostics/host_control_policy_pack_validation.json
```

Validate salvage manifests (provenance/license/risk-class contract):
```bash
python scripts/governance/validate_salvage_manifests.py \
  --manifests scripts/governance/salvage_manifests.json \
  --schema scripts/governance/schemas/salvage_manifests.schema.json \
  --json-out artifacts/diagnostics/salvage_manifest_validation.json
```

Validate AAS read-only Library consumption contract:
```bash
python scripts/validate_library_consumption_contract.py \
  --json-out artifacts/diagnostics/library_consumption_contract_status.json
```

Run portable governance meta-gate (policy-gate-equivalent without `make`):
```bash
bash scripts/governance/governance_meta_gate.sh
```

Run divide-and-conquer unfinished-work cycle audit across AAS + submodules:
```bash
python scripts/governance/run_subcomponent_cycle_audit.py \
  --command-timeout-seconds 180 \
  --json-out artifacts/diagnostics/subcomponent_cycle_audit_latest.json \
  --markdown-out docs/planning/SUBCOMPONENT_CYCLE_AUDIT_LATEST.md
```
Note: default per-command timeout is `300` seconds; set `--command-timeout-seconds 0` to disable internal timeouts.

Run sequential phase-cycle status checks (inventory -> checks -> next actions):
```bash
python scripts/governance/run_subcomponent_phase_cycle.py \
  --json-out artifacts/diagnostics/subcomponent_phase_cycle_latest.json \
  --markdown-out docs/planning/SUBCOMPONENT_PHASE_CYCLE_STATUS_LATEST.md
```
Bounded mode (recommended; prevents long-running subprocess hangs):
```bash
python scripts/governance/run_subcomponent_phase_cycle.py \
  --command-timeout-seconds 180 \
  --json-out artifacts/diagnostics/subcomponent_phase_cycle_latest.json \
  --markdown-out docs/planning/SUBCOMPONENT_PHASE_CYCLE_STATUS_LATEST.md
```
Note: default per-command timeout is `300` seconds; set `--command-timeout-seconds 0` to disable internal timeouts.

Deep component verification mode (adds repo-specific consumer smoke checks):
```bash
python scripts/governance/run_subcomponent_phase_cycle.py \
  --run-consumer-smoke \
  --json-out artifacts/diagnostics/subcomponent_phase_cycle_latest.json \
  --markdown-out docs/planning/SUBCOMPONENT_PHASE_CYCLE_STATUS_LATEST.md
```
CI mode (skip heavy component-targeted tests but still emit phase status):
```bash
python scripts/governance/run_subcomponent_phase_cycle.py \
  --skip-merlin-tests \
  --json-out artifacts/diagnostics/subcomponent_phase_cycle_latest.json \
  --markdown-out docs/planning/SUBCOMPONENT_PHASE_CYCLE_STATUS_LATEST.md
```

Run meta-gate with strict single-writer canary:
```bash
bash scripts/governance/governance_meta_gate.sh \
  --enforce-single-writer \
  --single-writer-capability game.command
```

Preview meta-gate chain without writes:
```bash
bash scripts/governance/governance_meta_gate.sh --dry-run
```

Build deterministic Library canonical -> AAS mirror (dry-run):
```bash
python scripts/build_library_control_plane_mirror.py \
  --dry-run \
  --json-out artifacts/diagnostics/library_control_plane_mirror.json
```

Build deterministic Library canonical -> AAS mirror:
```bash
python scripts/build_library_control_plane_mirror.py \
  --json-out artifacts/diagnostics/library_control_plane_mirror.json
```

Build deterministic Library dependency mirror (fail-closed by default):
```bash
python scripts/build_library_dependency_mirror.py \
  --json-out artifacts/diagnostics/library_dependency_mirror.json \
  --db-write-mode never
```

Emit per-model dependency read-model artifacts:
```bash
python scripts/build_library_dependency_mirror.py \
  --consumer-dependencies-out artifacts/diagnostics/consumer_dependencies.json \
  --dependency-consumers-out artifacts/diagnostics/dependency_consumers.json \
  --dependency-alternatives-out artifacts/diagnostics/dependency_alternatives.json \
  --db-write-mode never
```

Query dependency impact (who uses X, max criticality, alternatives):
```bash
python scripts/query_dependency_impact.py \
  --dependency-id aas-androidapp \
  --json-out artifacts/diagnostics/dependency_impact_query.json
```

Compatibility query command (mirror + optional per-model artifacts):
```bash
python scripts/query_library_dependency_impact.py \
  --dependency-id aas-androidapp \
  --json-out artifacts/diagnostics/dependency_impact_query_library.json
```

Run CP6 Merlin live runtime proof (operations + read-only branch):
```bash
python scripts/governance/run_merlin_live_runtime_proof.py \
  --base-url http://127.0.0.1:8001 \
  --api-key merlin-secret-key \
  --verify-read-only-branch \
  --auto-start \
  --disable-metrics-on-start
```

Run CP6 hub-layer Merlin binding live proof (hub start/status/stop + create->signal->brief):
```bash
python scripts/governance/run_hub_merlin_binding_live_proof.py \
  --base-url http://127.0.0.1:8000 \
  --api-key merlin-secret-key
```

Verify CP6 Merlin live-proof artifacts (fail-closed):
```bash
python scripts/governance/verify_merlin_live_proofs.py \
  --merlin-artifact artifacts/diagnostics/merlin_live_runtime_proof_latest.json \
  --hub-artifact artifacts/diagnostics/hub_merlin_binding_live_proof_latest.json
```

Run full CP6 Merlin live-proof suite (runtime proof + hub proof + verification):
```bash
python scripts/governance/run_merlin_live_proof_suite.py \
  --runtime-base-url http://127.0.0.1:8001 \
  --hub-base-url http://127.0.0.1:8000 \
  --api-key merlin-secret-key
```

Run Merlin live-proof suite scheduled entrypoint once (dry-run):
```bash
bash scripts/governance/merlin_live_proof_suite_scheduled_run.sh -DryRun
```
Note: non-dry-run execution uses a single-instance mutex lock. When an overlap is
detected, the run exits cleanly and records `skip reason=lock-held` in
`artifacts/automation/merlin_live_proof_suite_scheduler.log`.

Install recurring Merlin live-proof suite scheduler task:
```bash
bash scripts/governance/install_merlin_live_proof_suite_scheduler.sh -TaskName AAS_Merlin_LiveProofSuite_30m -EveryMinutes 30 -AtLogon
```

Check Merlin live-proof suite scheduler task status:
```bash
bash scripts/governance/install_merlin_live_proof_suite_scheduler.sh -TaskName AAS_Merlin_LiveProofSuite_30m -Status
```

Remove Merlin live-proof suite scheduler task:
```bash
bash scripts/governance/install_merlin_live_proof_suite_scheduler.sh -TaskName AAS_Merlin_LiveProofSuite_30m -Remove
```

Validate Merlin live-proof scheduler health from index log (fail-closed):
```bash
python scripts/governance/check_merlin_live_proof_scheduler_health.py \
  --log-path artifacts/automation/merlin_live_proof_suite_scheduler.log \
  --max-age-minutes 90 \
  --json-out artifacts/diagnostics/merlin_live_proof_scheduler_health.json
```
CI/report-only mode (always emits JSON, even when log is missing):
```bash
python scripts/governance/check_merlin_live_proof_scheduler_health.py \
  --log-path artifacts/automation/merlin_live_proof_suite_scheduler.log \
  --max-age-minutes 90 \
  --report-only \
  --json-out artifacts/diagnostics/merlin_live_proof_scheduler_health.json
```
The default governance guardrails run this check in report-only mode and writes
`artifacts/diagnostics/merlin_live_proof_scheduler_health.json`.

Run dependency-mirror scheduled entrypoint once (PowerShell runner via bash bridge):
```bash
bash scripts/governance/library_dependency_mirror_scheduled_run.sh -DbWriteMode never -DryRun
```

Install recurring dependency-mirror scheduler task:
```bash
bash scripts/governance/install_library_dependency_mirror_scheduler.sh -TaskName AAS_Library_DependencyMirror_15m -EveryMinutes 15 -AtLogon -DbWriteMode never
```

Check dependency-mirror scheduler task status:
```bash
bash scripts/governance/install_library_dependency_mirror_scheduler.sh -TaskName AAS_Library_DependencyMirror_15m -Status
```

Remove dependency-mirror scheduler task:
```bash
bash scripts/governance/install_library_dependency_mirror_scheduler.sh -TaskName AAS_Library_DependencyMirror_15m -Remove
```

Swarm aggression tier contract reference:
```bash
cat scripts/governance/swarm_aggression_tier_contract.json
```

Build consolidated orchestrator readiness status artifact:
```bash
python scripts/governance/build_readiness_status.py \
  --json-out artifacts/diagnostics/readiness_status.json
```

Build rolling transport diagnostics trend artifact (history + degradation
clusters):
```bash
python scripts/governance/build_transport_diagnostics_trend.py \
  --json-out artifacts/diagnostics/usurper_transport_diagnostics_trend.json
```

Run safe local host-control transport probe to refresh diagnostics confidence:
```bash
python scripts/governance/run_host_control_transport_probe.py \
  --iterations 5 \
  --diagnostics-out artifacts/diagnostics/usurper_transport_diagnostics.json \
  --preserve-existing
```

Run deterministic cross-host replay harness (desktop/android latch-sense-influence-release loops):
```bash
python scripts/governance/run_cross_host_replay_harness.py \
  --json-out artifacts/diagnostics/cross_host_replay_harness_status.json
```

## Capability Ratchet Evaluation
Evaluate capability drift against scheduled governance wave thresholds:
```bash
python scripts/governance/evaluate_capability_ratchet.py \
  --report artifacts/diagnostics/governance_capability_naming_validation.json \
  --schedule config/governance/capability_ratchet_schedule.json \
  --json-out artifacts/diagnostics/governance_capability_ratchet_status.json
```

Append ratchet wave execution log:
```bash
python scripts/governance/log_capability_ratchet_wave.py \
  --status-json artifacts/diagnostics/governance_capability_ratchet_status.json
```

Build governance evidence bundle:
```bash
python scripts/governance/build_governance_evidence_bundle.py \
  --output artifacts/diagnostics/governance_evidence_bundle.json
```

Capture promotion rollback evidence (default dry-run metadata capture):
```bash
python scripts/governance/capture_promotion_rollback_evidence.py \
  --pilot-id local_agent_host_promotion \
  --pre-check-cmd "bash scripts/check_governance_guardrails.sh --emit-json artifacts/diagnostics/governance_guardrails_status.json" \
  --rollback-cmd "echo rollback drill placeholder" \
  --post-check-cmd "python3 scripts/governance/build_governance_evidence_bundle.py" \
  --json-out artifacts/diagnostics/promotion_rollback_evidence.json
```

CP4-A AAS lane runner (strict gate + rollback + collector + snapshots):
```bash
bash scripts/governance/cp4a_aas_lane.sh --max-snapshots 20 --require-green-status
```
Note: rollback-window collector checks are written to probe artifacts under
`artifacts/diagnostics/composition_maelstrom_cp4a_collector_status_rollback_probe.tmp.*`
so canonical collector artifacts stay stable until strict restore completes.
CP4-A rollback evidence is written to phase-scoped artifact
`artifacts/diagnostics/promotion_rollback_evidence_cp4a.json` by default.

Preview CP4-A AAS lane chain without executing:
```bash
bash scripts/governance/cp4a_aas_lane.sh --dry-run
```

Append latest CP4-A continuity snapshot to CP3 canary status:
```bash
python scripts/governance/append_composition_maelstrom_cp3_canary_status.py
```

Append and retain only recent snapshots:
```bash
python scripts/governance/append_composition_maelstrom_cp3_canary_status.py --max-snapshots 20
```

Build compact CP4-A blocker snapshot:
```bash
python scripts/governance/build_composition_maelstrom_cp4a_blocker_snapshot.py
```

Check CP4-A collector/doc/work-packet consistency (report-only by default):
```bash
python scripts/governance/check_composition_maelstrom_doc_consistency.py
```

Run periodic CP4-A evidence refresh and append deltas:
```bash
python scripts/governance/run_cp4a_evidence_refresh_loop.py \
  --iterations 3 \
  --sleep-sec 60 \
  --session-memory-path .aas/alignment/SESSION_MEMORY_CHIMERA-V2-RESEARCH-AND-EXECUTION-2026-02-15.md
```

Validate CP4-A JSON artifacts against maintained schemas:
```bash
python scripts/governance/validate_composition_maelstrom_artifact_schemas.py --strict
```
When rollback probe collector artifacts exist, validation auto-includes them as an
additional check (same collector schema).

Print one-screen CP4-A status:
```bash
python scripts/governance/print_cp4a_status.py
```
Includes rollback probe recommendations when
`composition_maelstrom_cp4a_collector_status_rollback_probe.tmp.json` is present.

Fail closed when status is not GREEN:
```bash
python scripts/governance/print_cp4a_status.py --require-green --expected-rollback-pilot-prefix chimera_v2_cp4a_
```

Run idle maintenance loop between directed prompts:
```bash
bash scripts/governance/cp4a_idle_maintain.sh --max-snapshots 20 --require-green-status
```

Preview idle maintenance chain without executing:
```bash
bash scripts/governance/cp4a_idle_maintain.sh --dry-run
```

Collect CP5 rehearsal status across AAS + minimum lane artifacts:
```bash
python scripts/governance/collect_composition_maelstrom_cp5_status.py
```

Run CP5 AAS lane chain (strict baseline + rollback evidence + collectors):
```bash
bash scripts/governance/cp5_aas_lane.sh
```

Run CP5 idle maintenance loop between prompts:
```bash
bash scripts/governance/cp5_idle_maintain.sh --require-green-status
```

Print one-screen CP5 status:
```bash
python scripts/governance/print_cp5_status.py
```

Collect CP6 cross-repo orchestration status (lanes A-H):
```bash
python scripts/governance/collect_composition_maelstrom_cp6_status.py
```

Build CP6 per-repo dispatch manifest + prompt queue files:
```bash
python scripts/governance/build_cp6_dispatch_manifest.py
```

Run CP6 hybrid dispatch control plane (file bus + optional API queue):
```bash
python scripts/governance/cp6_dispatch_control_plane.py --dispatch-mode auto --update-manifest
```

Watch CP6 wave progression and status board:
```bash
python scripts/governance/watch_cp6_wave_status.py --iterations 3 --sleep-sec 30
```
By default, watcher-driven collector runs now apply strict governance refresh first;
use `--no-strict-before-collector` only when strict refresh is intentionally managed elsewhere.

One-command CP6 orchestration wave runner:
```bash
bash scripts/governance/cp6_orchestration_wave.sh --dispatch-mode auto
```

Flexible CP5+CP6 loop orchestrator (profile-driven):
```bash
bash scripts/governance/cp56_flex_loop.sh --profile steady --iterations 2 --sleep-sec 30
```

Aggressive catch-up mode (lane-chain + delegated CP6 wave):
```bash
bash scripts/governance/cp56_flex_loop.sh --profile aggressive --cp6-delegate-verify
```

Observation-first mode (status/watch posture):
```bash
bash scripts/governance/cp56_flex_loop.sh --profile observe --cp6-watch-iterations 3 --cp6-watch-sleep-sec 20
```
CP56 loop/matrix runs apply strict refresh before CP6 collector refresh by default.
Disable only when needed via `--no-cp6-strict-before-collector`.

Run a sequence of profiles for maximum operational flexibility:
```bash
bash scripts/governance/cp56_flex_matrix.sh --profiles steady,observe,cp6-pulse --sleep-sec 10
```

The existing inline AAS tray (`scripts/AAS Tray.bat` -> `hub.py`) now includes an
"Automation Center" submenu with live CP5/CP6 + scheduler posture, run-once actions,
and preset scheduler install/remove actions so user control stays in a single tray surface.

Run scheduled entrypoint once (PowerShell runner via bash bridge):
```bash
bash scripts/governance/cp56_flex_scheduled_run.sh -Mode matrix -DryRun
```

Install recurring scheduler task (every 15 minutes):
```bash
bash scripts/governance/install_cp56_flex_scheduler.sh -TaskName AAS_CP56_Flex_Matrix_15m -Mode matrix -Profiles "steady,observe,cp6-pulse" -EveryMinutes 15 -AtLogon
```

Check scheduler task status:
```bash
bash scripts/governance/install_cp56_flex_scheduler.sh -TaskName AAS_CP56_Flex_Matrix_15m -Status
```

Remove scheduler task:
```bash
bash scripts/governance/install_cp56_flex_scheduler.sh -TaskName AAS_CP56_Flex_Matrix_15m -Remove
```

Run one full autonomy cycle (guardrails + sync + readiness + Merlin proof + digest):
```bash
python scripts/governance/run_autonomy_cycle.py \
  --repo-root . \
  --auto-start-merlin \
  --disable-metrics-on-merlin-start \
  --verify-read-only-branch
```
Primary outputs:
- `artifacts/diagnostics/autonomy_cycle_status.json`
- `artifacts/guild/intake/autonomy_cycle_escalation_latest.json`
- `artifacts/guild/intake/autonomy_cycle_task_payload_latest.json`
- `guild/ACTIVE_TASKS.md` (auto-upsert row `AAS-AUTO-CYCLE` by default)
- `artifacts/guild/intake/QUEUE_PRESSURE_FOCUS_LATEST.json`
- `artifacts/guild/intake/QUEUE_PRESSURE_FOCUS_LATEST.md`

Optional autonomy-cycle task-board controls:
```bash
python scripts/governance/run_autonomy_cycle.py \
  --skip-guild-task-board-upsert
```
```bash
python scripts/governance/run_autonomy_cycle.py \
  --skip-task-board-upsert-when-inactive
```
```bash
python scripts/governance/run_autonomy_cycle.py \
  --queue-pressure-focus-max-tasks 15
```
```bash
python scripts/governance/run_autonomy_cycle.py \
  --skip-queue-pressure-focus-intake
```

Run autonomy cycle scheduled entrypoint once (PowerShell runner via bash bridge):
```bash
bash scripts/governance/autonomy_cycle_scheduled_run.sh -DryRun
```

Install recurring autonomy cycle scheduler task (every 30 minutes):
```bash
bash scripts/governance/install_autonomy_cycle_scheduler.sh -TaskName AAS_Autonomy_Cycle_30m -EveryMinutes 30 -AtLogon
```

Check autonomy cycle scheduler task status:
```bash
bash scripts/governance/install_autonomy_cycle_scheduler.sh -TaskName AAS_Autonomy_Cycle_30m -Status
```

Remove autonomy cycle scheduler task:
```bash
bash scripts/governance/install_autonomy_cycle_scheduler.sh -TaskName AAS_Autonomy_Cycle_30m -Remove
```

Install multiple scheduler presets in one command:
```bash
bash scripts/governance/install_cp56_flex_presets.sh -AtLogon
```
If logon companion tasks are denied by local policy, minute-cadence tasks are still installed.

Preview preset install/remove operations:
```bash
bash scripts/governance/install_cp56_flex_presets.sh -DryRun
```

Preview any profile chain without writes:
```bash
bash scripts/governance/cp56_flex_loop.sh --profile steady --dry-run --print-plan
```

Latest scheduled failure summary (written only when a scheduler run exits non-zero):
`artifacts/automation/cp56_flex_scheduler_latest_nonzero.json`

The CP5 collector enforces artifact-quality verdict checks for lanes B/C/D/E
(`PASS`/`green` required), not just file presence.

## Unified Governance Guardrails (Recommended)
Default-safe (strict registry + next-agent prompt validation, non-blocking naming drift):
```bash
bash scripts/check_governance_guardrails.sh --emit-json artifacts/diagnostics/governance_guardrails_status.json
```

Note: when `config/governance/components.json` is not available at `HEAD`, the guardrail
wrapper seeds `artifacts/diagnostics/governance_lifecycle_baseline_components.json`
and uses it as a local lifecycle baseline for change-guard comparisons.

Strict mode (for later CI hardening):
```bash
bash scripts/check_governance_guardrails.sh --strict-capabilities --max-unmapped 0 --fail-on-duplicates
```
