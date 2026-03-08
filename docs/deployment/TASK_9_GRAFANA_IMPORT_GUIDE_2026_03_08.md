# Task #9: Grafana Dashboard Import - Omnidirectional Metrics

**Status**: Ready to Deploy  
**Date**: March 8, 2026  
**Dashboard**: `omnidirectional-intelligence.json` (8,215 bytes)

---

## Dashboard Overview

**Name**: Omnidirectional Intelligence  
**Purpose**: Visualize Lane B/C/D runtime observability metrics  
**Panels**: 8 total  
**Time Range**: Configurable (default: last 24 hours)  
**Refresh Rate**: 30 seconds

---

## Panels Included

### Lane C - Work Packets
1. **Work Packet Event Rate**
   - Metric: `rate(work_packet_events_total[5m])`
   - Type: Graph
   - Threshold: 1000 events/sec warning

2. **Work Packet Events by Type**
   - Metric: `work_packet_events_total{event_type=~".*"}`
   - Type: Table with time series
   - Labels: event_type, source_system

### Lane C - Pattern Detection
3. **Incident Patterns Detected (total)**
   - Metric: `increase(incident_patterns_detected_total[5m])`
   - Type: Graph
   - Status: Critical if > 50 patterns/min

4. **Critical Incident Patterns (total)**
   - Metric: `increase(incident_patterns_critical_total[5m])`
   - Type: Graph
   - Alert: Any detection is critical

5. **Pattern Severity Score**
   - Metric: `incident_pattern_severity_score`
   - Type: Gauge
   - Thresholds: Yellow > 0.7, Red > 0.9

### Lane D - Flywheel Cycles
6. **Flywheel Cycles Completed (total)**
   - Metric: `increase(flywheel_cycles_completed_total[5m])`
   - Type: Graph
   - Alert: 0 cycles in 15m = stall

7. **Flywheel Effectiveness Score**
   - Metric: `flywheel_effectiveness_score`
   - Type: Gauge
   - Thresholds: Yellow < 0.4, Red < 0.2

### Lane B - Routing
8. **Routing Confidence Distribution**
   - Metric: `histogram_quantile(0.5, routing_confidence)`
   - Type: Heatmap
   - Thresholds: Yellow < 0.7, Red < 0.5

---

## Import Instructions

### Method 1: Via Grafana UI (Recommended)

1. **Open Grafana**:
   ```
   http://localhost:3000/
   ```
   Login: `admin` / `admin` (default)

2. **Go to Dashboards → Import**:
   - Click menu (≡) → Dashboards → Import
   - Or direct URL: `http://localhost:3000/dashboard/import`

3. **Upload Dashboard JSON**:
   - Option A: Paste JSON directly
     - Click "Paste dashboard JSON"
     - Open: `monitoring/grafana/dashboards/omnidirectional-intelligence.json`
     - Copy entire contents
     - Paste into text area
   
   - Option B: Upload file
     - Click "Upload JSON file"
     - Select: `omnidirectional-intelligence.json`

4. **Configure Import**:
   - **Dashboard Name**: `Omnidirectional Intelligence` (default)
   - **Folder**: `Omnidirectional Observability` (or create new)
   - **Unique ID**: Auto-generated
   - Keep defaults, click "Import"

5. **Verify Import**:
   - Dashboard loads successfully
   - All 8 panels visible (no red errors)
   - Panels show "Loading..." initially
   - After ~30 sec, panels populate with data

### Method 2: Via Grafana Provisioning

If using provisioned Grafana deployments:

1. **Copy dashboard JSON**:
   ```bash
   cp monitoring/grafana/dashboards/omnidirectional-intelligence.json \
      /etc/grafana/provisioning/dashboards/
   ```

2. **Copy dashboard provider config**:
   ```bash
   cp monitoring/grafana/provisioning/dashboards/omnidirectional_provider.yml \
      /etc/grafana/provisioning/dashboard-providers/
   ```

3. **Restart Grafana**:
   ```bash
   systemctl restart grafana-server
   ```

4. **Verify**:
   - Dashboard appears automatically in Dashboards list
   - No manual import needed

---

## Success Criteria

✅ All panels load without "no data" errors  
✅ Metrics appear in all 8 panels within 30 seconds  
✅ Time range selector works  
✅ Refresh updates data in real-time  
✅ Click-through to metric details works  

---

## Troubleshooting

### Panel Shows "No Data"

**Cause**: Prometheus not scraping metrics  
**Solution**:
1. Verify Prometheus scrape config (Task #8)
2. Check Prometheus targets: `http://localhost:9090/targets`
3. Ensure omnidirectional-metrics job shows "UP"

### Panels Load Slowly

**Cause**: Prometheus query performance  
**Solution**:
1. Check Prometheus query execution time
2. Review query complexity in dashboard JSON
3. Increase Prometheus `scrape_timeout` if needed

### Dashboard Import Fails

**Cause**: Invalid JSON or dashboard version mismatch  
**Solution**:
1. Validate JSON: `python -m json.tool omnidirectional-intelligence.json`
2. Try importing without changes first
3. Check Grafana logs: `docker logs grafana`

### Metrics Not Updating

**Cause**: Service not emitting metrics  
**Solution**:
1. Run staging verification: `python scripts/staging_verify_omnidirectional.py`
2. Verify service has `/metrics` endpoint active
3. Check firewall: `telnet localhost 8000`

---

## Dashboard Customization

### Add Custom Thresholds

Edit `omnidirectional-intelligence.json`:

```json
"thresholds": {
  "mode": "absolute",
  "steps": [
    { "color": "green", "value": null },
    { "color": "yellow", "value": 0.5 },
    { "color": "red", "value": 0.8 }
  ]
}
```

### Add New Panels

1. Edit dashboard in Grafana UI
2. Click "+ Add Panel"
3. Choose visualization type
4. Enter metric query
5. Save dashboard
6. Export JSON for version control

### Set Alert Rules

1. Click panel title → Edit
2. Click "Alert" tab
3. Define conditions
4. Set notification channel
5. Save panel

---

## Quick Reference

| Metric | Panel | Query |
|--------|-------|-------|
| Work packet rate | #1 | `rate(work_packet_events_total[5m])` |
| Pattern detection | #3 | `increase(incident_patterns_detected_total[5m])` |
| Flywheel cycles | #6 | `increase(flywheel_cycles_completed_total[5m])` |
| Routing confidence | #8 | `histogram_quantile(0.5, routing_confidence)` |

---

## Next Steps

After import completes:
1. Verify all panels display live metrics
2. Monitor dashboard for 5 minutes
3. Proceed to Task #10 (Production alerting)
4. Configure notification channels in Grafana

---

**Dashboard Location**: `monitoring/grafana/dashboards/omnidirectional-intelligence.json`  
**Provisioning Config**: `monitoring/grafana/provisioning/dashboards/omnidirectional_provider.yml`  
**Related**: [Task #8 (Prometheus)](../prometheus/prometheus.yml) | [Task #10 (Alerting)](../prometheus/alert_rules/omnidirectional.yml)

