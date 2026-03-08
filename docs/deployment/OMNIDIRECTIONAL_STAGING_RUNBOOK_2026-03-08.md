# Omnidirectional Staging Runbook (Lane B/C/D)

## Scope

This runbook stages the omnidirectional reliability loop:
- Lane B routing confidence telemetry
- Lane C work packet + pattern telemetry
- Lane D flywheel closure telemetry

## Prerequisites

- Python virtual environment available at `.venv`
- Staging host can run the local agent and monitoring stack
- Prometheus/Grafana stack configured from `monitoring/`

## 1) Refresh dashboard and detector assets

- Generate dashboard JSON:
  - `python monitoring/scripts/bootstrap_omnidirectional_dashboard.py`
- Verify dashboard artifact:
  - `monitoring/grafana/dashboards/omnidirectional-intelligence.json`
- Run pattern detection once:
  - `python scripts/pattern_detection_job.py`

## 2) Start metrics endpoint

If your runtime process does not already expose Prometheus metrics, start the endpoint from runtime bootstrap using `kernel.reliability.metrics_endpoint`.

Expected scrape target:
- `http://localhost:9090/metrics`

## 3) Validate metric families in staging

Confirm these metric names are present in `/metrics` output:
- `work_packet_events_total`
- `incident_patterns_detected_total`
- `incident_patterns_critical_total`
- `incident_pattern_severity_score`
- `flywheel_cycles_completed_total`
- `flywheel_effectiveness_score`
- `routing_confidence_bucket`

## 4) Generate traffic for each lane

- Lane B:
  - Execute orchestrator decisions with varied profiles/complexities.
- Lane C:
  - Create + advance work packets through local agent host.
  - Run `scripts/pattern_detection_job.py` after event generation.
- Lane D:
  - Execute at least one `FlywheelOrchestrator.apply_feedback_and_close_cycle(...)` call.

## 5) Verify Grafana panels

Open Grafana and confirm data appears in the Omnidirectional Intelligence dashboard:
- Event rate and event mix panels update after packet activity
- Pattern counters/severity update after detection job
- Flywheel counters/effectiveness update after cycle closure
- Routing confidence histogram receives observations from policy decisions

## 6) Rollback

If staging telemetry introduces issues:
- Disable omnidirectional traffic generation jobs
- Revert to previous dashboard JSON in `monitoring/grafana/dashboards/`
- Keep runtime features active; telemetry wiring is non-blocking and fail-safe

## Exit criteria

- At least one non-zero datapoint for each lane-specific metric family
- No failures in targeted tests:
  - `tests/test_omnidirectional_metrics_wiring.py`
  - `tests/test_pattern_detection_job.py`
  - `tests/test_bootstrap_omnidirectional_dashboard.py`
