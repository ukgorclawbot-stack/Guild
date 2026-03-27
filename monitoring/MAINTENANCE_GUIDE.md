# Monitoring System Maintenance Guide

**For**: Aarogaming (Solo Maintainer)  
**Purpose**: Day-to-day operations, troubleshooting, and long-term maintenance  
**Last Updated**: March 27, 2026  
**Status**: Active & Operational

---

## Table of Contents

1. [Quick Start](#quick-start)
2. [Daily Operations](#daily-operations)
3. [Health Checks](#health-checks)
4. [Common Tasks](#common-tasks)
5. [Performance Tuning](#performance-tuning)
6. [Maintenance Schedule](#maintenance-schedule)
7. [Emergency Procedures](#emergency-procedures)

---

## Quick Start

### Start the Monitoring Stack

```bash
cd monitoring
docker-compose up -d
```

**Expected Output**:
```
 Container mesh-prometheus      Running
 Container mesh-grafana         Running
 Container mesh-alertmanager    Running
 Container mesh-node-exporter   Running
 Container mesh-cadvisor        Running
```

### Stop the Stack

```bash
docker-compose down
```

### Access Services

| Service | URL | Purpose |
|---------|-----|---------|
| Grafana | http://localhost:3000 | View dashboards & alerts |
| Prometheus | http://localhost:9090 | Query metrics & alerts |
| AlertManager | http://localhost:9093 | Manage notifications |
| Node Exporter | http://localhost:9100 | Raw host metrics |
| cAdvisor | http://localhost:8080 | Raw container metrics |

---

## Daily Operations

### Morning: Check System Health (5 minutes)

```bash
# 1. Verify all containers are running
docker-compose -f monitoring/docker-compose.yml ps

# 2. Check Prometheus is scraping targets
curl -s http://localhost:9090/api/v1/targets | grep health

# 3. Check for firing alerts
curl -s http://localhost:9090/api/v1/alerts | grep state

# 4. View Grafana dashboard
# Open browser to http://localhost:3000
```

**What to look for**:
- All 5 containers should show "Up"
- Most targets should show "up": true
- Few or no alerts firing (unless you're stress testing)
- Grafana dashboard loads without errors

### Throughout the Day: Monitor

**Alerts to watch for**:
- `MeshCoordinatorDown` - Application is not running or crashed
- `MeshCoordinatorCriticalErrorRate` - High error rate (>5%)
- `NodeHighMemoryUsage` - Host memory pressure (>85%)
- `NodeHighDiskUsage` - Disk space running low (>85%)

**If you see an alert**:
1. Click on it in Grafana to see details
2. Check the corresponding section below (Troubleshooting)
3. Review logs: `docker-compose logs <service>`

### Evening: Graceful Shutdown

```bash
# Stop all services gracefully
docker-compose down

# This flushes metrics to disk and cleans up properly
```

---

## Health Checks

### 1. Container Health (30 seconds)

```bash
docker-compose -f monitoring/docker-compose.yml ps
```

**Expected Output**:
```
NAME                 STATUS              PORTS
mesh-alertmanager    Up                  9093
mesh-cadvisor        Up (healthy)        8080
mesh-grafana         Up                  3000
mesh-node-exporter   Up                  9100
mesh-prometheus      Up                  9090
```

**If any show "Down"**: See [Emergency Procedures](#emergency-procedures)

---

### 2. Metrics Collection (1 minute)

Check that Prometheus is actually collecting metrics:

```bash
# Check number of active metrics
curl -s http://localhost:9090/api/v1/query?query=up | grep -o '"value":"[^"]*"' | wc -l

# Should return a number > 0 (ideally 4-5 for active targets)
```

Or visually in Prometheus UI:
1. Go to http://localhost:9090
2. Click "Targets" tab
3. Look for "4 UP" (or 5 if Mesh Coordinator is running)

---

### 3. Alert System (2 minutes)

Check that alert rules are loaded and evaluating:

```bash
# Get alert rules status
curl -s http://localhost:9090/api/v1/rules | grep -o '"name":"[^"]*"' | head -20

# Should show alert rule names like:
# "MeshCoordinatorDown"
# "MeshCoordinatorHighMemory"
# etc.
```

Or visually:
1. Go to http://localhost:9090
2. Click "Alerts" tab
3. Should see ~16 alert rules listed
4. Most should be "Inactive" (green) unless triggered

---

### 4. Grafana Datasource (1 minute)

Verify Grafana can read metrics from Prometheus:

```bash
# Check Grafana health
curl -s http://localhost:3000/api/health
```

**Expected Output**:
```json
{
  "database": "ok",
  "version": "12.3.1",
  "commit": "...",
}
```

Or visually:
1. Go to http://localhost:3000
2. Log in (admin/admin) if needed
3. Click gear icon → "Data Sources"
4. Click "Prometheus"
5. Click "Test" button
6. Should say "Data source is working"

---

### 5. Storage Health (2 minutes)

Check TSDB storage isn't getting full:

```bash
# Check storage usage
du -sh monitoring/prometheus/

# Should be reasonable (< 10GB for typical usage)
# If > 50GB, may need to enable retention policies
```

---

## Common Tasks

### Task 1: View Recent Metrics

**Goal**: See what the system is actually measuring

**Steps**:
```bash
# 1. Go to Prometheus: http://localhost:9090
# 2. Click "Graph" tab
# 3. Enter a query, e.g.:
#    up{job="prometheus"}
#    process_resident_memory_bytes
#    node_memory_MemAvailable_bytes
# 4. Click "Execute"
# 5. See graph and raw values
```

**Useful Queries**:
```promql
# System availability
up{job="mesh-coordinator"}

# Memory usage (MB)
process_resident_memory_bytes{job="mesh-coordinator"} / 1024 / 1024

# Disk usage percentage
(1 - (node_filesystem_avail_bytes / node_filesystem_size_bytes)) * 100

# Error rate (%)
(rate(mesh_directory_errors_total[5m]) / rate(mesh_directory_requests_total[5m])) * 100

# Latency p99 (seconds)
histogram_quantile(0.99, rate(mesh_directory_lookup_latency_seconds_bucket[5m]))
```

---

### Task 2: Enable Slack Notifications

**Goal**: Get alerts sent to Slack instead of console

**Steps**:

1. Get Slack webhook URL:
   - Go to https://api.slack.com/apps
   - Create new app or select existing
   - Enable "Incoming Webhooks"
   - Create webhook for your channel
   - Copy webhook URL

2. Set environment variable:
   ```bash
   export SLACK_WEBHOOK_URL="https://hooks.slack.com/services/YOUR/WEBHOOK/URL"
   ```

3. Update `alertmanager.yml`:
   ```yaml
   receivers:
   - name: mesh-critical
     slack_configs:
     - api_url: '${SLACK_WEBHOOK_URL}'
       channel: '#alerts'
       title: 'Critical Alert'
   ```

4. Restart AlertManager:
   ```bash
   docker-compose restart alertmanager
   ```

---

### Task 3: Add Custom Alert Rule

**Goal**: Create a new alert for something you want to monitor

**Steps**:

1. Edit `prometheus-rules.yml`:
   ```yaml
   - alert: MyCustomAlert
     expr: your_metric_name > 100
     for: 5m
     labels:
       severity: warning
       component: my-component
     annotations:
       summary: "My custom alert fired"
       description: "Value: {{ $value }}"
   ```

2. Reload Prometheus:
   ```bash
   curl -X POST http://localhost:9090/-/reload
   ```

3. Verify in http://localhost:9090/alerts

---

### Task 4: Export Metrics to CSV

**Goal**: Get data out for analysis

**Steps**:
```bash
# Query Prometheus API and export to CSV
curl -s 'http://localhost:9090/api/v1/query_range?query=up&start=1704067200&end=1704153600&step=3600' | jq '.data.result[] | [.metric.job, .values[]]' > metrics.json

# Then parse to CSV as needed
```

Or use Grafana:
1. Create dashboard panel
2. Click panel title → "Inspect" → "Data"
3. Download as CSV

---

### Task 5: Create Backup

**Goal**: Save your monitoring data

**Steps**:
```bash
# Backup Prometheus data
tar -czf prometheus-backup-$(date +%Y%m%d).tar.gz monitoring/prometheus/

# Backup configuration
cp prometheus.yml prometheus-rules.yml alertmanager.yml ~/backups/

# List all backups
ls -lh *.tar.gz ~/backups/
```

---

### Task 6: Restore from Backup

**Goal**: Recover from data loss

**Steps**:
```bash
# Stop monitoring stack
docker-compose down

# Remove old data
rm -rf monitoring/prometheus/data/*

# Extract backup
tar -xzf prometheus-backup-YYYYMMDD.tar.gz

# Restart
docker-compose up -d

# Verify
docker-compose logs prometheus | tail -20
```

---

## Performance Tuning

### Reduce Disk Usage

**Problem**: Prometheus data growing too large

**Solution 1 - Shorter retention**:
```yaml
# In prometheus.yml
global:
  retention:
    size: '5GB'           # Keep max 5GB
    retention: 30d        # Keep max 30 days
```

**Solution 2 - Lower scrape frequency**:
```yaml
# In prometheus.yml
global:
  scrape_interval: 30s    # Instead of 15s (less data)
```

**Solution 3 - Increase storage**:
```bash
# Check current usage
du -sh monitoring/prometheus/

# If container disk space is issue, mount larger volume
```

---

### Improve Query Performance

**Problem**: Prometheus queries are slow

**Solution 1 - Use recording rules**:
```yaml
# In prometheus-rules.yml
- record: mesh_coordinator:error_rate:5m
  expr: rate(mesh_directory_errors_total[5m]) / rate(mesh_directory_requests_total[5m])
```

Then query the recording rule instead of doing calculation each time.

**Solution 2 - Reduce time range**:
```
# Instead of querying 1 year of data
# Query last 7 days
```

**Solution 3 - Add indexes**:
Prometheus automatically indexes labels, but having fewer label combinations helps.

---

### Reduce Memory Usage

**Problem**: Containers using too much memory

**Solution 1 - Limit time series**:
```yaml
# In prometheus.yml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: 'go_.*'
    action: drop  # Don't collect Go runtime metrics if not needed
```

**Solution 2 - Limit scrape targets**:
```yaml
# Only scrape what you need
scrape_configs:
  - job_name: 'mesh-coordinator'  # Instead of all targets
```

**Solution 3 - Adjust container limits**:
```yaml
# In docker-compose.yml
services:
  prometheus:
    mem_limit: 1g  # Limit to 1GB
```

---

## Maintenance Schedule

### Daily (5 minutes)
- [ ] Check all containers running
- [ ] Verify no critical alerts
- [ ] Spot check Grafana dashboard

**Command**:
```bash
docker-compose -f monitoring/docker-compose.yml ps && \
curl -s http://localhost:9090/api/v1/alerts | grep -c state
```

---

### Weekly (30 minutes)
- [ ] Review error logs: `docker-compose logs prometheus | grep error`
- [ ] Check disk usage: `du -sh monitoring/`
- [ ] Test alert routing (send test alert)
- [ ] Verify backups exist

**Commands**:
```bash
# Check logs for errors
docker-compose logs --since 7d 2>&1 | grep -i error

# Check disk usage
du -sh monitoring/prometheus/

# List backups
ls -lh prometheus-backup-*.tar.gz
```

---

### Monthly (1 hour)
- [ ] Review alert rule effectiveness (did they catch issues?)
- [ ] Update Prometheus/Grafana/AlertManager images
- [ ] Review and clean up stale recording rules
- [ ] Full system test (stop/start/verify)
- [ ] Update documentation if things changed

**Commands**:
```bash
# Check versions
docker images | grep -E 'prometheus|grafana|alertmanager'

# Update images
docker-compose pull
docker-compose up -d

# Verify everything still works
docker-compose ps
curl http://localhost:9090/api/v1/rules | grep -c alert
```

---

### Quarterly (2 hours)
- [ ] Full disaster recovery test (restore from backup)
- [ ] Review and update alert thresholds
- [ ] Plan capacity (do we need more disk/memory?)
- [ ] Review monitoring costs (if using cloud resources)
- [ ] Update runbooks based on incidents encountered

**Disaster Recovery Test**:
```bash
# 1. Create backup
tar -czf prometheus-backup-test-$(date +%Y%m%d).tar.gz monitoring/prometheus/

# 2. Simulate data loss
rm -rf monitoring/prometheus/data/*

# 3. Restore
docker-compose down
rm -rf monitoring/prometheus/data/*
tar -xzf prometheus-backup-test-$(date +%Y%m%d).tar.gz

# 4. Verify
docker-compose up -d
sleep 10
curl http://localhost:9090/api/v1/targets
```

---

## Emergency Procedures

### Emergency 1: A Container Won't Start

**Symptoms**: `docker-compose ps` shows "Restarting" or "Exited"

**Solution**:

```bash
# Step 1: Check logs
docker-compose logs <service-name>

# Step 2: Identify the error
# Common issues:
#   - "port already in use" → Another process using port
#   - "no such file" → Config file missing
#   - "permission denied" → Volume mount issue

# Step 3: Fix based on error
# Port already in use?
lsof -i :9090  # Check what's using port 9090
kill -9 <PID>

# Missing config?
ls -la monitoring/*.yml  # Verify files exist

# Volume issue?
ls -la monitoring/prometheus/  # Check directory permissions

# Step 4: Restart
docker-compose restart <service-name>

# Step 5: Verify
docker-compose ps
docker-compose logs <service-name> | tail -10
```

---

### Emergency 2: Metrics Have Gone Backward in Time

**Symptoms**: Grafana shows metrics going backward, or timestamps are old

**Solution**:

```bash
# This usually means Prometheus clock is wrong

# Check container time
docker exec mesh-prometheus date

# Check host time
date

# If different, sync container:
docker-compose restart prometheus

# If that doesn't help, restart all
docker-compose down
docker-compose up -d
sleep 30
curl http://localhost:9090/api/v1/targets
```

---

### Emergency 3: Prometheus Out of Disk Space

**Symptoms**: 
- Alerts about disk full
- Prometheus slow or unresponsive
- `du -sh monitoring/` shows huge size

**Solution**:

```bash
# Immediate: Stop and reduce data
docker-compose down

# Delete oldest data
rm -rf monitoring/prometheus/data/wal/*

# Or reduce retention
# Edit prometheus.yml and set:
# global:
#   retention:
#     size: '2GB'

# Restart
docker-compose up -d

# Monitor disk space
watch -n 5 'du -sh monitoring/'
```

---

### Emergency 4: Alert System Not Working

**Symptoms**: 
- Alerts not firing in Grafana
- AlertManager not receiving alerts
- Slack notifications not arriving

**Solution**:

```bash
# Step 1: Verify rules are loaded
curl http://localhost:9090/api/v1/rules | grep -c alert
# Should show > 0

# Step 2: Verify AlertManager is running
docker-compose ps alertmanager
# Should show "Up"

# Step 3: Check AlertManager config
curl http://localhost:9093/api/v2/status
# Should return valid JSON

# Step 4: Test alert manually
# Go to http://localhost:9090/alerts
# Look for alert and click "Copy" on expression
# Paste into http://localhost:9090/graph
# If result > 0, alert should fire

# Step 5: Check AlertManager logs
docker-compose logs alertmanager

# Step 6: Restart alert system
docker-compose restart prometheus alertmanager
docker-compose logs prometheus | grep -i alert
```

---

### Emergency 5: Grafana Won't Load

**Symptoms**:
- Can't connect to http://localhost:3000
- Get "connection refused"
- Grafana shows "Loading..." forever

**Solution**:

```bash
# Step 1: Check if running
docker-compose ps grafana
# Should show "Up"

# Step 2: Check logs
docker-compose logs grafana | tail -50

# Step 3: Common issues
# - Port 3000 in use
lsof -i :3000
kill -9 <PID>

# - Database issue
docker-compose logs grafana | grep -i database

# - Solution: Restart Grafana
docker-compose restart grafana
sleep 10

# Step 4: Try again
curl http://localhost:3000/api/health
# Should return database: ok
```

---

### Emergency 6: Data Loss / Corruption

**Symptoms**:
- Metrics disappear
- Dashboard shows "No data"
- Error messages about corrupted data

**Solution**:

```bash
# Last resort: Restore from backup
# See "Task 6: Restore from Backup" above

# Or reset to clean state:
docker-compose down -v  # -v removes all volumes
docker-compose up -d    # Starts fresh

# New data will start collecting immediately
```

---

## Key Contacts & Resources

| Issue | Where to Look | What to Run |
|-------|---------------|-----------|
| Container issues | Docker logs | `docker-compose logs <service>` |
| Metrics not flowing | Prometheus targets | `curl http://localhost:9090/api/v1/targets` |
| Alerts not firing | Prometheus rules | `curl http://localhost:9090/api/v1/rules` |
| Grafana issues | Grafana logs | `docker-compose logs grafana` |
| Disk space | System storage | `du -sh monitoring/` |
| Port conflicts | OS network | `lsof -i :9090` |

---

## Tips & Tricks

### Quick Status Check (Copy & Paste)

```bash
echo "=== CONTAINERS ===" && \
docker-compose -f monitoring/docker-compose.yml ps && \
echo -e "\n=== PROMETHEUS TARGETS ===" && \
curl -s http://localhost:9090/api/v1/targets | grep -o '"health":"[^"]*"' | sort | uniq -c && \
echo -e "\n=== ALERT RULES ===" && \
curl -s http://localhost:9090/api/v1/rules | grep -o '"state":"[^"]*"' | sort | uniq -c && \
echo -e "\n=== DISK USAGE ===" && \
du -sh monitoring/prometheus/ && \
echo -e "\n=== STORAGE ===" && \
docker exec mesh-prometheus df -h /prometheus
```

---

### Automated Health Check Script

Save as `health_check.sh`:

```bash
#!/bin/bash

CHECKS_PASSED=0
CHECKS_FAILED=0

# Check 1: Containers running
if [ $(docker-compose -f monitoring/docker-compose.yml ps -q | wc -l) -eq 5 ]; then
    echo "✅ All containers running"
    ((CHECKS_PASSED++))
else
    echo "❌ Some containers not running"
    ((CHECKS_FAILED++))
fi

# Check 2: Prometheus targets
TARGETS=$(curl -s http://localhost:9090/api/v1/targets | grep -c '"health":"up"')
if [ $TARGETS -ge 4 ]; then
    echo "✅ Prometheus targets healthy ($TARGETS/5)"
    ((CHECKS_PASSED++))
else
    echo "❌ Prometheus targets unhealthy ($TARGETS/5)"
    ((CHECKS_FAILED++))
fi

# Check 3: Alert rules
RULES=$(curl -s http://localhost:9090/api/v1/rules | grep -c '"name"')
if [ $RULES -gt 15 ]; then
    echo "✅ Alert rules loaded ($RULES)"
    ((CHECKS_PASSED++))
else
    echo "❌ Alert rules not loaded ($RULES)"
    ((CHECKS_FAILED++))
fi

echo -e "\n📊 Result: $CHECKS_PASSED passed, $CHECKS_FAILED failed"
```

Run with:
```bash
chmod +x health_check.sh
./health_check.sh
```

---

## Document Reference

- **Architecture**: See [ARCHITECTURE.md](ARCHITECTURE.md)
- **Alerts**: See [ALERT_REFERENCE.md](ALERT_REFERENCE.md)
- **Troubleshooting**: See [TROUBLESHOOTING.md](TROUBLESHOOTING.md)
- **Verification**: See [VERIFICATION_REPORT_2026_03_27.md](VERIFICATION_REPORT_2026_03_27.md)

---

**Last Updated**: March 27, 2026  
**Next Review**: June 27, 2026 (quarterly)  
**Maintained By**: Aarogaming
