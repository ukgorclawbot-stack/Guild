# Task #10: Omnidirectional Metrics - Production Operational Procedures

**Status**: Production Deployment Guide  
**Date**: March 8, 2026  
**Environment**: Production (Phase 3.8+)

---

## Overview

This document defines operational procedures for omnidirectional metrics in production:
- Enabling metrics collection in prod
- Configuring alert routing
- Setting SLO baselines
- On-call runbook procedures
- Escalation paths

---

## 1. Production Enablement

### 1.1 Enable Metrics Collector

Set environment variable before service startup:

```bash
# Bash/Linux
export METRICS_ENABLED=true
export METRICS_PORT=8000

# PowerShell
$env:METRICS_ENABLED = "true"
$env:METRICS_PORT = "8000"

# Docker
ENV METRICS_ENABLED=true
ENV METRICS_PORT=8000
```

**Verification**:
```bash
curl http://localhost:8000/metrics | grep work_packet_events_total
# Should return: work_packet_events_total{...} <count>
```

### 1.2 Start Prometheus Scraper

```bash
# Kubernetes
kubectl apply -f monitoring/prometheus/prometheus.yml

# Docker Compose
docker-compose up -d prometheus

# Systemd
systemctl start prometheus
```

**Verification**:
```
http://localhost:9090/targets
# Status: omnidirectional-metrics [UP]
```

### 1.3 Import Grafana Dashboard

See: [TASK_9_GRAFANA_IMPORT_GUIDE_2026_03_08.md](TASK_9_GRAFANA_IMPORT_GUIDE_2026_03_08.md)

---

## 2. Alert Configuration

### 2.1 Alert Rules Loaded

Alert rules automatically loaded from:
```
monitoring/prometheus/alert_rules/omnidirectional.yml
```

**Verify in Prometheus**:
```
http://localhost:9090/alerts
# Count: Should show 14+ omnidirectional alert rules
```

### 2.2 Alertmanager Configuration

Configure Alertmanager routes for omnidirectional alerts:

```yaml
# monitoring/alertmanager/config.yml
route:
  receiver: 'default'
  routes:
    - match:
        service: lane-c
      receiver: 'lane-c-oncall'
      group_wait: 10s
      group_interval: 5m
      repeat_interval: 4h
    
    - match:
        service: lane-d
      receiver: 'lane-d-oncall'
      group_wait: 15s
      group_interval: 10m
      repeat_interval: 4h
    
    - match:
        service: lane-b
      receiver: 'lane-b-oncall'
      group_wait: 5s
      group_interval: 5m
      repeat_interval: 2h
    
    - match:
        severity: critical
      receiver: 'critical-escalation'
      group_wait: 0s
      group_interval: 5m
      repeat_interval: 15m

receivers:
  - name: 'default'
    slack_configs:
      - api_url: '${SLACK_WEBHOOK_URL}'
        channel: '#aas-alerts'
  
  - name: 'lane-c-oncall'
    pagerduty_configs:
      - service_key: '${PAGERDUTY_LANE_C_KEY}'
  
  - name: 'lane-d-oncall'
    pagerduty_configs:
      - service_key: '${PAGERDUTY_LANE_D_KEY}'
  
  - name: 'lane-b-oncall'
    pagerduty_configs:
      - service_key: '${PAGERDUTY_LANE_B_KEY}'
  
  - name: 'critical-escalation'
    pagerduty_configs:
      - service_key: '${PAGERDUTY_CRITICAL_KEY}'
    slack_configs:
      - api_url: '${SLACK_WEBHOOK_URL}'
        channel: '#aas-critical'
```

### 2.3 Enable Alertmanager

```bash
# Start Alertmanager
docker-compose up -d alertmanager

# Verify
curl http://localhost:9093/api/v1/alerts
```

---

## 3. SLO Baseline Configuration

### 3.1 Define SLO Targets

Add to `docs/deployment/OMNIDIRECTIONAL_SLO_TARGETS.md`:

```
Lane B (Routing) SLO:
- Routing Confidence: >= 0.85 median (99% of decisions)
- Decision Latency: <= 50ms p95
- Success Rate: >= 99.9%

Lane C (Work Packets) SLO:
- Event Processing: <= 100ms p95 per packet
- Pattern Detection Rate: >= 10 patterns/min baseline
- Packet Success Rate: >= 99.95%

Lane D (Flywheel) SLO:
- Cycle Completion: >= 1 cycle per 30 min (prod baseline)
- Effectiveness: >= 0.6 (60% improvement per cycle)
- Update Latency: <= 5 min cluster-wide propagation
```

### 3.2 Set Alert Thresholds

Based on SLO targets, calculate alert thresholds:

| Alert | SLO | Warning | Critical |
|-------|-----|---------|----------|
| Routing Confidence | >= 0.85 | < 0.80 | < 0.70 |
| Pattern Severity | < 0.7 avg | > 0.70 | > 0.90 |
| Flywheel Cycles | 1 per 30m | 0 in 30m | 0 in 60m |
| Packet Success | >= 99.95% | < 99.9% | < 99.5% |

### 3.3 Document Baselines

Create `docs/deployment/OMNIDIRECTIONAL_BASELINES_2026_03_08.md`:

```markdown
# Omnidirectional Metrics Baselines (Prod)

## Measured from Staging Environment (March 8, 2026)

### Lane B (Routing)
- Median Confidence: 0.85
- P95 Confidence: 0.92
- P5 Confidence: 0.68
- Success Rate: 100%

### Lane C (Work Packets)
- Event Rate: 3-5 events/sec (baseline)
- Pattern Detection: 0.2-0.5 patterns/sec
- Critical Pattern Rate: 0 per hour (baseline)

### Lane D (Flywheel)
- Cycle Rate: 1 cycle per 30 min (expected)
- Avg Effectiveness: 0.66
- Min Effectiveness: 0.45
```

---

## 4. On-Call Runbook

### Alert: WorkPacketEventRateLow

**Severity**: ⚠️ Warning  
**Duration**: 10 minutes without events

**Diagnosis**:
1. Check service health: `curl http://localhost:9091/health`
2. Verify emitter running: `ps aux | grep work_packet`
3. Check for errors: `tail -50 /var/log/aas/uaf/work_packet_event_emitter.log`

**Resolution**:
- Restart emitter service
- Check NATS connectivity
- Verify database connection

### Alert: CriticalIncidentPatternsDetected

**Severity**: 🔴 Critical  
**Duration**: 1 minute threshold

**Diagnosis**:
1. Check pattern detector: `curl http://localhost:9091/patterns/current`
2. Review incidents: Query `incident_patterns_critical_total` in Prometheus
3. Check logs: `tail -100 /var/log/aas/uaf/pattern_detector.log`

**Resolution**:
- Page on-call architect
- Prepare incident summary
- Have rollback plan ready
- Escalate if critical patterns persist > 5 minutes

**Escalation**:
```
Level 1: Page Lane C Owner (5 min timeout)
Level 2: Page Team Lead (2 min timeout)
Level 3: Page Director of Reliability (1 min timeout)
```

### Alert: LowFlywheelEffectiveness

**Severity**: ⚠️ Warning  
**Duration**: 10 minutes threshold

**Diagnosis**:
1. Check last cycle: `curl http://localhost:9091/flywheel/last-cycle`
2. Compare effectiveness trends
3. Review policy updates: `tail -50 /var/log/aas/uaf/flywheel_orchestrator.log`

**Resolution**:
- If < 0.4 (low): Investigate policy changes
- If < 0.2 (critical): Prepare rollback
- Archive last cycle for analysis

**Action Items**:
- Notify Lane D team
- Schedule root cause analysis
- Document pattern for future reference

### Alert: RoutingConfidenceCritical

**Severity**: 🔴 Critical  
**Duration**: 2 minutes threshold

**Diagnosis**:
1. Check routing decisions: `curl http://localhost:9091/policy/recent-decisions`
2. Compare with baseline: Expected median > 0.85
3. Check logs: `tail -100 /var/log/aas/uaf/policy_orchestrator.log`

**Resolution**:
- If transient: Wait 1 minute for recovery
- If persistent: Investigate profile changes
- If critical: Switch to fallback model

**Escalation**:
```
Level 1: Notify Lane B team (immediate)
Level 2: Page service owner if persists > 5 min
Level 3: Trigger fallback to simpler routing (if available)
```

---

## 5. Dashboard Monitoring Checklist

**Daily** (09:00 UTC):
- [ ] All 8 dashboard panels loading
- [ ] Green status on all metrics
- [ ] No critical alerts firing
- [ ] Verify 24h history intact

**Weekly** (Monday 09:00 UTC):
- [ ] Review alert history (past 7 days)
- [ ] Check SLO attainment
- [ ] Verify baseline assumptions still valid
- [ ] Run staging verification again

**Monthly** (1st of month, 09:00 UTC):
- [ ] Full SLO review
- [ ] Threshold recalibration
- [ ] Alert tuning (false positive review)
- [ ] Capacity planning review

---

## 6. Troubleshooting Guide

### Issue: Metrics Not Appearing

```bash
# Step 1: Service running?
curl http://localhost:8000/metrics | head -10
# Should return Prometheus metrics lines

# Step 2: Prometheus scraping?
curl http://localhost:9090/api/v1/query?query=work_packet_events_total
# Should return data

# Step 3: Check service logs
tail -100 logs/uaf.log | grep metrics
```

### Issue: High Alert Noise

**Solution**:
1. Review alert thresholds (too tight?)
2. Check `group_wait` and `group_interval` in Alertmanager
3. Increase `for` duration in alert rules
4. Example:
   ```yaml
   - alert: WorkPacketRateHigh
     expr: ...
     for: 10m  # Increased from 5m to reduce noise
   ```

### Issue: Dashboard Panels Empty

**Solution**:
1. Verify Prometheus data: `http://localhost:9090/graph`
2. Try manual query: `work_packet_events_total`
3. Check time range (ensure data in range)
4. Refresh browser (Ctrl+Shift+R)

---

## 7. Rollback Procedures

### Disable Metrics (Emergency)

If metrics causing performance issues:

```bash
# Option 1: Environment variable
export METRICS_ENABLED=false
systemctl restart aas

# Option 2: Remove scrape job
# Edit monitoring/prometheus/prometheus.yml
# Remove omnidirectional-metrics job
# Reload Prometheus
```

### Revert Dashboard

If dashboard causing issues:

```bash
# Grafana UI: Dashboards → Omnidirectional Intelligence
# Click gear (settings) → Delete dashboard
# Reimport from backup if needed
```

---

## 8. Escalation Contacts

| Severity | Contact | Response Time |
|----------|---------|----------------|
| Critical | @lane-c-critical-oncall | 5 min |
| Critical | @lane-d-critical-oncall | 5 min |
| Critical | @lane-b-critical-oncall | 5 min |
| Warning | #aas-alerts (Slack) | 15 min |
| Info | Weekly digest | Friday EOD |

---

## Appendix: Command Reference

```bash
# Verify metrics endpoint
curl -s http://localhost:8000/metrics | grep -c "^#" 

# Check Prometheus scrape status
curl -s http://localhost:9090/api/v1/targets | jq '.data.activeTargets[] | select(.labels.job=="omnidirectional-metrics")'

# List all alerts (Prometheus)
curl -s http://localhost:9090/api/v1/rules | jq '.data.groups[].rules[] | select(.name | contains("omnidirectional"))'

# Query Alertmanager
curl -s http://localhost:9093/api/v1/alerts | jq '.data[] | select(.labels.service | contains("lane"))'

# Reload Prometheus config
curl -X POST http://localhost:9090/-/reload

# Check Grafana dashboard
curl -s http://localhost:3000/api/dashboards/uid/omnidirectional | jq '.dashboard.title'
```

---

**Document Version**: 1.0  
**Last Updated**: March 8, 2026  
**Next Review**: April 8, 2026  

