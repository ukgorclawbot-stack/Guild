# Omnidirectional Metrics - Operational Procedures

**Version:** 1.0.0  
**Date:** March 8, 2026  
**Status:** Production Ready

---

## Overview

This document provides operational procedures for managing the omnidirectional metrics infrastructure deployed in Phase 3.8. It covers monitoring, alerting, troubleshooting, and maintenance of Lane B/C/D runtime observability.

---

## System Architecture

### Components

1. **Metrics Server** (`scripts/omnidirectional_metrics_server.py`)
   - HTTP endpoint on port 8000
   - Exposes `/metrics` endpoint for Prometheus scraping
   - Provides `/health` endpoint for liveness checks

2. **Prometheus** (Docker container on port 9090)
   - Scrapes metrics every 15 seconds
   - Stores time-series data
   - Evaluates alert rules every 30 seconds

3. **Grafana** (Docker container on port 3000)
   - Visualizes metrics via dashboards
   - Credentials: admin/admin (change in production!)
   - Dashboard: "Omnidirectional Intelligence"

4. **Metrics Sources**
   - `uaf/work_packet_event_emitter.py` - Work packet lifecycle events
   - `uaf/pattern_detector.py` - Incident pattern detection
   - `uaf/flywheel_orchestrator.py` - Reliability flywheel cycles
   - `uaf/policy_orchestrator.py` - Routing confidence scores

---

## Starting the Metrics Infrastructure

### Prerequisites

- Docker installed and running
- Python 3.10+ with virtual environment activated
- Port 8000, 9090, and 3000 available

### Startup Sequence

1. **Start Prometheus**:
   ```powershell
   cd "c:\Dev library\AaroneousAutomationSuite"
   docker start prometheus
   # Or if not created:
   docker run -d --name prometheus -p 9090:9090 `
     -v "${PWD}/monitoring/prometheus/prometheus.yml:/etc/prometheus/prometheus.yml:ro" `
     -v "${PWD}/monitoring/prometheus/alert_rules:/etc/prometheus/alert_rules:ro" `
     prom/prometheus:latest `
     --config.file=/etc/prometheus/prometheus.yml `
     --storage.tsdb.path=/prometheus
   ```

2. **Start Grafana**:
   ```powershell
   docker start grafana
   # Or if not created:
   docker run -d --name grafana -p 3000:3000 `
     -v "${PWD}/monitoring/grafana/provisioning:/etc/grafana/provisioning:ro" `
     -e GF_SECURITY_ADMIN_USER=admin `
     -e GF_SECURITY_ADMIN_PASSWORD=admin `
     grafana/grafana:latest
   ```

3. **Start Metrics Server**:
   ```powershell
   cd "c:\Dev library\AaroneousAutomationSuite"
   & ".venv\Scripts\python.exe" scripts/omnidirectional_metrics_server.py --port 8000
   ```

   **Note:** For production, run as Windows service or background process:
   ```powershell
   Start-Process -NoNewWindow -FilePath ".venv\Scripts\python.exe" `
     -ArgumentList "scripts/omnidirectional_metrics_server.py", "--port", "8000"
   ```

---

## Health Checks

### Quick Status Check

```powershell
# Metrics Server
(Invoke-WebRequest -Uri http://localhost:8000/health -UseBasicParsing).StatusCode
# Expected: 200

# Prometheus
(Invoke-WebRequest -Uri http://localhost:9090/-/healthy -UseBasicParsing).StatusCode
# Expected: 200

# Grafana
(Invoke-WebRequest -Uri http://localhost:3000/api/health -UseBasicParsing | ConvertFrom-Json).database
# Expected: "ok"
```

### Verify Metrics Collection

```powershell
# Check if Prometheus is scraping metrics
Invoke-WebRequest -Uri "http://localhost:9090/api/v1/query?query=up{job='omnidirectional-metrics'}" `
  -UseBasicParsing | ConvertFrom-Json | Select-Object -ExpandProperty data | Select-Object -ExpandProperty result
# Expected: value should be [timestamp, "1"]
```

---

## Monitoring Procedures

### Dashboard Access

1. Open browser: `http://localhost:3000`
2. Login: admin/admin
3. Navigate: Dashboards → Omnidirectional Intelligence
4. Time range: Last 24h (default) or customize

### Key Panels

1. **Work Packet Events / 5m** - Event rate indicator
2. **Incident Patterns Detected** - Total pattern count
3. **Pattern Severity Scores** - Current severity levels
4. **Flywheel Effectiveness** - Reliability improvement score
5. **Routing Confidence Distribution** - Policy orchestrator health

### SLO Baselines (Established March 8, 2026)

- **Work Packet Event Rate**: 1-1000 events/sec (normal)
- **Pattern Detection Rate**: 0-50 patterns/sec (normal)
- **Flywheel Effectiveness**: ≥ 0.4 (acceptable), ≥ 0.6 (good)
- **Routing Confidence**: median ≥ 0.7 (acceptable)

---

## Alert Response Procedures

### Critical Alerts

#### `HighIncidentPatternSeverity`
- **Trigger**: Severity score > 0.9 for 5 minutes
- **Impact**: System experiencing significant degradation
- **Response**:
  1. Check logs: `c:\Dev library\AaroneousAutomationSuite\logs\`
  2. Review pattern details in work packet events
  3. Escalate to on-call engineer if sustained
  4. Consider manual intervention in affected systems

#### `CriticalIncidentPatternsDetected`
- **Trigger**: Critical patterns detected (rate > 0 for 1 min)
- **Impact**: Immediate attention required
- **Response**:
  1. Identify pattern type from labels
  2. Check related system health (Guild, Maelstrom, etc.)
  3. Initiate flywheel cycle manually if needed
  4. Document in incident log

### Warning Alerts

#### `LowFlywheelEffectiveness`
- **Trigger**: Effectiveness < 0.4 for 10 minutes
- **Impact**: Reliability improvements not effective
- **Response**:
  1. Review recent flywheel cycles
  2. Check if recommendations are being applied
  3. Verify data quality in pattern detection
  4. Consider recalibration

#### `RoutingConfidenceDegraded`
- **Trigger**: Median confidence < 0.7 for 5 minutes
- **Impact**: Policy orchestrator uncertain
- **Response**:
  1. Review routing profile distribution
  2. Check for missing context or ambiguous patterns
  3. Verify policy rules are up to date
  4. Consider adding more training data

---

## Troubleshooting

### Metrics Server Not Responding

**Symptoms**: Cannot access `http://localhost:8000/metrics`

**Solutions**:
1. Check if process is running:
   ```powershell
   Get-Process -Name python | Where-Object {$_.MainWindowTitle -like "*metrics_server*"}
   ```

2. Check logs for errors:
   ```powershell
   # Server logs will be in terminal output or redirect to file
   ```

3. Verify port 8000 is not in use:
   ```powershell
   Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue
   ```

4. Restart server:
   ```powershell
   & ".venv\Scripts\python.exe" scripts/omnidirectional_metrics_server.py --port 8000
   ```

### Prometheus Not Scraping

**Symptoms**: `up{job="omnidirectional-metrics"} == 0`

**Solutions**:
1. Verify metrics server is accessible:
   ```powershell
   Invoke-WebRequest -Uri http://localhost:8000/metrics -UseBasicParsing
   ```

2. Check Prometheus targets:
   - Open `http://localhost:9090/targets`
   - Look for "omnidirectional-metrics" job
   - Check error message if unhealthy

3. Verify Prometheus configuration:
   ```powershell
   docker exec prometheus cat /etc/prometheus/prometheus.yml | Select-String "omnidirectional"
   ```

4. Reload Prometheus config:
   ```powershell
   Invoke-WebRequest -Method POST -Uri http://localhost:9090/-/reload -UseBasicParsing
   ```

### Grafana Dashboard Shows "No Data"

**Symptoms**: All panels empty or "No data"

**Solutions**:
1. Verify datasource connectivity:
   ```powershell
   $headers = @{ "Authorization" = "Basic " + [Convert]::ToBase64String([Text.Encoding]::ASCII.GetBytes("admin:admin")) }
   Invoke-WebRequest -Uri "http://localhost:3000/api/datasources/proxy/1/-/healthy" -Headers $headers -UseBasicParsing
   ```

2. Check if metrics exist in Prometheus:
   ```powershell
   Invoke-WebRequest -Uri "http://localhost:9090/api/v1/query?query=work_packet_events_total" -UseBasicParsing
   ```

3. Verify time range in dashboard (may need recent data)

4. Test query manually in Grafana Explore view

### Metrics Not Being Emitted

**Symptoms**: Prometheus shows `work_packet_events_total` but no recent increases

**Solutions**:
1. Verify UAF components are running and processing work
2. Check if MetricsCollector is enabled:
   ```powershell
   python -c "from kernel.reliability.metrics import get_collector; print(f'Enabled: {get_collector().enabled}')"
   ```

3. Confirm prometheus_client is installed in venv:
   ```powershell
   & ".venv\Scripts\python.exe" -c "import prometheus_client; print('OK')"
   ```

4. Check application logs for metric recording errors

---

## Maintenance Procedures

### Updating Alert Rules

1. Edit `monitoring/prometheus/alert_rules/omnidirectional.yml`
2. Validate syntax:
   ```powershell
   docker exec prometheus promtool check rules /etc/prometheus/alert_rules/omnidirectional.yml
   ```
3. Reload Prometheus:
   ```powershell
   Invoke-WebRequest -Method POST -Uri http://localhost:9090/-/reload -UseBasicParsing
   ```

### Updating Dashboard

1. Edit in Grafana UI or regenerate:
   ```powershell
   & ".venv\Scripts\python.exe" monitoring/scripts/bootstrap_omnidirectional_dashboard.py
   ```
2. Re-import via API or manually in Grafana

### Data Retention

- **Prometheus**: Default 15 days (configurable in docker run command)
- **Grafana**: No raw data stored (queries Prometheus)
- **Logs**: Rotate daily, keep 30 days (configure as needed)

### Backup Procedures

**Prometheus Data**:
```powershell
docker exec prometheus tar -czf /prometheus-backup.tar.gz /prometheus
docker cp prometheus:/prometheus-backup.tar.gz ./backups/prometheus-$(Get-Date -Format 'yyyyMMdd').tar.gz
```

**Grafana Dashboards**:
```powershell
# Export via API
$headers = @{ "Authorization" = "Basic " + [Convert]::ToBase64String([Text.Encoding]::ASCII.GetBytes("admin:admin")) }
Invoke-WebRequest -Uri "http://localhost:3000/api/dashboards/uid/omnidirectional-intelligence" `
  -Headers $headers -UseBasicParsing -OutFile "./backups/grafana-dashboard-$(Get-Date -Format 'yyyyMMdd').json"
```

---

## Performance Tuning

### Scrape Interval Adjustment

Default: 15 seconds. To adjust:

1. Edit `monitoring/prometheus/prometheus.yml`:
   ```yaml
   - job_name: 'omnidirectional-metrics'
     scrape_interval: 30s  # Increase for lower overhead
   ```

2. Reload Prometheus config

### Metric Cardinality Management

Current metrics use low-cardinality labels:
- `event_type`, `source_system` (work packets)
- `pattern_type` (incident patterns)
- `recommendation_type` (flywheel)
- `routing_profile` (routing confidence)

**Warning**: Avoid adding high-cardinality labels (e.g., user IDs, timestamps)

---

## On-Call Runbook

### Severity Levels

- **P0 (Critical)**: System down or critical degradation
  - Response time: 15 minutes
  - Examples: HighIncidentPatternSeverity, CriticalIncidentPatternsDetected

- **P1 (High)**: Significant impact, workaround available
  - Response time: 1 hour
  - Examples: FlywheelCycleNoProgress

- **P2 (Medium)**: Minor impact
  - Response time: 4 hours
  - Examples: LowFlywheelEffectiveness, RoutingConfidenceDegraded

### Escalation Path

1. **Tier 1**: On-call engineer (acknowledge within 15 min)
2. **Tier 2**: System architect (if unresolved after 1 hour)
3. **Tier 3**: Engineering manager (if unresolved after 4 hours)

### Contact Information

- **On-Call**: [Configure PagerDuty/Ops Genie integration]
- **Slack Channel**: #omnidirectional-alerts
- **Email**: oncall@aaroneous.com

---

## References

- [Phase 3.8 Quick Start Guide](../PHASE_3_8_QUICK_START_TASKS_8_10.md)
- [Omnidirectional Staging Runbook](./OMNIDIRECTIONAL_STAGING_RUNBOOK_2026-03-08.md)
- [Metrics Module Documentation](../../kernel/reliability/metrics.py)
- [Prometheus Documentation](https://prometheus.io/docs/)
- [Grafana Documentation](https://grafana.com/docs/)

---

**Document Version History**:
- v1.0.0 (2026-03-08): Initial production release
