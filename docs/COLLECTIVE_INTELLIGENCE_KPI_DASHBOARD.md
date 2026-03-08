# Collective Intelligence KPI Dashboard

This dashboard defines the **Phase 4** KPIs for policy orchestration across routing, budget, and quality gates.

## Telemetry Source

Telemetry events are emitted by:
- `uaf/policy_orchestrator.py`
- `scripts/guild_idle_scheduler.py`
- `tools/opencode_autopilot/autopilot.py`

Default sink path:
- `.opencode/runs/telemetry/orchestrator_events.jsonl`

Override path:
- `AAS_ORCHESTRATOR_TELEMETRY_PATH=<path>`

## KPI Definitions

1. **Merlin Routing Efficacy**
   - Definition: percentage of `economy-first` routing decisions that were dispatched by scheduler.
   - Target: **>= 85%**.

2. **Guild Claim Rate**
   - Definition: unique dispatched task IDs per observed hour.
   - Target: **>= 1.5x baseline**.

3. **Autopilot Success Rate**
   - Definition: percentage of tasks where all recorded gates passed.
   - Target: **>= 90%**.

4. **Budget Utilization**
   - Definition: estimated reserved spend divided by assumed daily ceiling (`$100 * active_tenants`).
   - Target: **70% to 80%**.

5. **Gate Failure Distribution**
   - Definition: count of failed gate executions by gate name.
   - Target: actionable top offenders identified each run.

## Event Shapes

### `routing_decision`
- `task_id`
- `policy_profile`
- `selected_model`
- `fallback_chain`
- `estimated_cost`
- `repo_type`
- `result`

### `budget_allocation`
- `task_id`
- `tenant_id`
- `estimated_cost`
- `actual_spend`
- `result`
- `allocation_id`

### `gate_result`
- `task_id`
- `gate_name`
- `passed`
- `duration_ms`
- `failure_reason`

## How to Run the Dashboard

Run the KPI CLI:

`python scripts/aas_show_kpis.py`

With a custom telemetry file:

`python scripts/aas_show_kpis.py --telemetry-path C:\\path\\to\\orchestrator_events.jsonl`

For rollout verdict checks, run the Phase 5 validator:

`python scripts/aas_phase5_go_no_go.py --baseline-claim-rate <tasks_per_hour>`

## Validation Workflow

1. Run scheduler + autopilot on a representative task batch.
2. Verify events are written in telemetry sink.
3. Run KPI CLI and compare output to targets.
4. If targets fail, inspect gate failures and routing outcomes before Phase 5 go/no-go.
