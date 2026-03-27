# Monitoring System Testing Guide

**Purpose**: Complete end-to-end validation that the monitoring system works correctly  
**Time**: ~30 minutes (basic) to 60+ minutes (comprehensive with all scenarios)  
**Status**: Ready to execute

---

## Quick Start (5 minutes)

If you just want to verify monitoring works:

```bash
# Terminal 1: Start monitoring stack
cd monitoring
docker-compose up -d

# Terminal 2: Start test coordinator
python test_coordinator.py

# Terminal 3: Run tests
python tests/test_monitoring_scenarios.py basic
```

**Expected Result**: ✅ All basic tests pass

---

## Complete Testing Workflow

### Step 1: Prepare Environment (2 minutes)

```bash
# Ensure Python dependencies are installed
pip install fastapi uvicorn prometheus_client psutil requests

# Verify key files exist
ls -la core/mesh_metrics.py test_coordinator.py tests/test_monitoring_scenarios.py monitoring/docker-compose.yml
```

---

### Step 2: Start Monitoring Stack (2 minutes)

**Terminal 1**:
```bash
cd monitoring
docker-compose up -d

# Wait for containers to start
sleep 5

# Verify all containers are running
docker-compose ps
```

**Expected Output**:
```
NAME                 STATUS      PORTS
mesh-prometheus      Up          0.0.0.0:9090->9090/tcp
mesh-grafana         Up          0.0.0.0:3000->3000/tcp
mesh-alertmanager    Up          0.0.0.0:9093->9093/tcp
mesh-node-exporter   Up          0.0.0.0:9100->9100/tcp
mesh-cadvisor        Up          0.0.0.0:8080->8080/tcp
```

---

### Step 3: Start Test Coordinator (1 minute)

**Terminal 2** (from project root):
```bash
python test_coordinator.py
```

**Expected Output**:
```
✅ Test Coordinator started
   - Metrics: http://localhost:8000/metrics
   - Health: http://localhost:8000/health
   - Status: http://localhost:8000/status
```

---

### Step 4: Verify Connectivity (3 minutes)

**Terminal 3** (from project root):
```bash
# Test coordinator metrics endpoint
curl http://localhost:8000/metrics | head -20

# Test coordinator health
curl http://localhost:8000/health

# Test coordinator status
curl http://localhost:8000/status | jq .
```

**Expected Output**:
- Metrics endpoint returns Prometheus format (lines starting with `#` or metric names)
- Health endpoint returns `{"status":"healthy",...}`
- Status endpoint returns JSON with coordinator stats

---

### Step 5: Verify Prometheus Collection (3 minutes)

**Open browser**:
```
http://localhost:9090/targets
```

**Look for**:
- ✅ "mesh-coordinator" target should show "UP" (green)
- All other targets should be "UP" (green)

**If coordinator shows "DOWN"**:
- Check Terminal 2 - is test coordinator still running?
- Check the error message for clues
- Restart test coordinator if needed

---

### Step 6: Verify Grafana Display (2 minutes)

**Open browser**:
```
http://localhost:3000
```

**Login**: `admin` / `admin`

**Navigate to**:
- Dashboards → Mesh Coordinator Dashboard

**You should see**:
- ✅ Service health status (green if up)
- ✅ Metrics panels with real data
- ✅ Entry count, provider count
- ✅ Latency and error graphs

---

## Test Scenarios

### Scenario A: Basic Connectivity (Recommended First)

```bash
python tests/test_monitoring_scenarios.py basic
```

**What It Tests**:
1. ✅ All services accessible (Prometheus, Grafana, AlertManager)
2. ✅ Prometheus scraping metrics from coordinator
3. ✅ Alert rules are loaded

**Expected Result**:
```
SCENARIO: Basic Connectivity & Metrics
============================================================
✅ PASS: Connectivity
✅ PASS: Metrics Collection
✅ PASS: Alert Rules

Basic Scenario: 3/3 checks passed
```

---

### Scenario B: Alert Firing (Advanced)

```bash
python tests/test_monitoring_scenarios.py alerts
```

**What It Tests**:
1. ✅ Coordinator down alert fires when service stops
2. ✅ High error rate alert fires with 10% error rate
3. ✅ High latency alert fires with 300ms latency

**Expected Result**:
```
SCENARIO: Alert Firing
============================================================
✅ PASS: Coordinator Down
✅ PASS: High Error Rate
✅ PASS: High Latency

Alert Scenario: 3/3 tests passed
```

**Note**: This may take 2-3 minutes due to alert evaluation delays

---

### Manual Alert Testing (If Automated Tests Fail)

**Test 1: Coordinator Down Alert**

```bash
# In coordinator terminal 2, press Ctrl+C to stop it
# OR: curl -X POST http://localhost:8000/sim/crash

# Wait 2 minutes for alert to fire
# Check: http://localhost:9090/alerts
# Look for: MeshCoordinatorDown (should be red/firing)

# Restart coordinator
python test_coordinator.py
# OR: curl -X POST http://localhost:8000/sim/recover
```

**Test 2: High Error Rate**

```bash
# Set 20% error rate
curl -X POST http://localhost:8000/sim/high-error-rate -H "Content-Type: application/json" -d '{"rate": 0.2}'

# Generate traffic
for i in {1..50}; do curl -s http://localhost:8000/api/providers &  done; wait

# Wait 5 minutes for error rate evaluation
# Check: http://localhost:9090/alerts
# Look for: MeshCoordinatorErrorRate

# Reset
curl -X POST http://localhost:8000/sim/reset-errors
```

**Test 3: High Latency**

```bash
# Set 400ms latency
curl -X POST http://localhost:8000/sim/high-latency -H "Content-Type: application/json" -d '{"boost_ms": 400}'

# Generate traffic
for i in {1..20}; do curl -s http://localhost:8000/api/providers &  done; wait

# Wait 5 minutes for latency evaluation
# Check: http://localhost:9090/alerts
# Look for: MeshCoordinatorVeryHighLatency or MeshCoordinatorHighLatency

# Reset
curl -X POST http://localhost:8000/sim/reset-latency
```

---

## What to Check

### In Prometheus (http://localhost:9090)

**Targets Tab**:
- All targets green (UP)
- "mesh-coordinator" shows UP
- Check status and last scrape time

**Graph Tab** - Query these metrics:
```promql
# Service availability
up{job="mesh-coordinator"}

# Total entries
mesh_coordinator_total_entries

# Error rate
rate(mesh_directory_errors_total[5m])

# Latency p99
histogram_quantile(0.99, rate(mesh_directory_lookup_latency_seconds_bucket[5m]))

# Memory
process_resident_memory_bytes / 1024 / 1024
```

**Alerts Tab**:
- Check what rules exist
- See which are firing/inactive
- Verify alert state changes when coordinator changes

---

### In Grafana (http://localhost:3000)

**Dashboard: Mesh Coordinator**:
- Service health status
- Entry count graph
- Provider count
- Request latency
- Error rate

**What it should show**:
- ✅ Service UP (green)
- ✅ Entries: ~42
- ✅ Providers: ~12
- ✅ Capabilities: ~8
- ✅ Latency: ~10-50ms

---

### In AlertManager (http://localhost:9093)

- Shows current firing alerts
- Should be empty until you trigger an alert

---

## Troubleshooting

### Problem: "Coordinator target is DOWN"

**Solution**:
```bash
# Check if test coordinator is running
ps aux | grep test_coordinator.py

# Check if metrics endpoint works
curl http://localhost:8000/metrics

# Check coordinator logs
# Look at terminal where you ran "python test_coordinator.py"

# Restart coordinator
# Ctrl+C in terminal, then:
python test_coordinator.py
```

### Problem: "No metrics in Prometheus"

**Solution**:
```bash
# Wait 30 seconds for first scrape
sleep 30

# Refresh Prometheus: http://localhost:9090/graph
# Query: up{job="mesh-coordinator"}

# Check Prometheus logs
docker-compose -f monitoring/docker-compose.yml logs prometheus | tail -20

# If still empty, restart Prometheus
docker-compose -f monitoring/docker-compose.yml restart prometheus
```

### Problem: "Grafana shows no data"

**Solution**:
```bash
# Verify datasource works
# Grafana → Gear icon → Data Sources → Prometheus → Test

# Wait for data collection (first 2 minutes)
sleep 120

# Refresh dashboard
# Grafana → Dashboards → Mesh Coordinator

# If still empty, restart Grafana
docker-compose -f monitoring/docker-compose.yml restart grafana
```

### Problem: "Alerts not firing"

**Solutions**:
1. Wait full duration (2 minutes for "down", 5 minutes for latency/errors)
2. Check alert rule syntax: http://localhost:9090/rules
3. Manually query the alert condition: http://localhost:9090/graph
4. Restart Prometheus: `docker-compose restart prometheus`

---

## Success Criteria

### ✅ Basic Validation (Minimum)

- [ ] All 5 monitoring containers running
- [ ] Coordinator target shows UP in Prometheus
- [ ] Metrics endpoint returns valid Prometheus format
- [ ] At least one metric appears in Prometheus
- [ ] Grafana dashboard loads and shows data

### ✅ Comprehensive Validation (Recommended)

- [ ] All basic criteria above
- [ ] At least 8+ Prometheus scrape targets healthy
- [ ] 16+ alert rules loaded in Prometheus
- [ ] Grafana dashboard shows realistic data (entries, providers, etc.)
- [ ] Manual latency/error/crash tests trigger appropriate alerts
- [ ] Automated test script passes all scenarios

### ✅ Complete Validation (Thorough)

- [ ] All comprehensive criteria above
- [ ] Created custom alert test scenarios
- [ ] Documented results with screenshots
- [ ] Verified alert resolution (alert clears when condition improves)
- [ ] Tested data persistence across coordinator restarts
- [ ] Verified no false positives in normal operation

---

## Test Execution Checklist

```bash
# Pre-flight checks
[ ] Docker installed: docker --version
[ ] Python 3.9+: python --version
[ ] Dependencies installed: pip list | grep prometheus
[ ] Test files exist: ls test_coordinator.py monitoring/docker-compose.yml

# Start services
[ ] Monitoring stack started: docker-compose up -d
[ ] Test coordinator running: python test_coordinator.py
[ ] All containers healthy: docker-compose ps

# Connectivity verification
[ ] Metrics endpoint responds: curl http://localhost:8000/metrics
[ ] Prometheus up: curl http://localhost:9090/api/v1/status
[ ] Coordinator target UP: curl http://localhost:9090/api/v1/targets

# Browser verification
[ ] Prometheus loads: http://localhost:9090
[ ] Grafana loads: http://localhost:3000 (admin/admin)
[ ] AlertManager loads: http://localhost:9093
[ ] Dashboard shows data: http://localhost:3000/d/coordinator

# Automated tests
[ ] Basic tests pass: python tests/test_monitoring_scenarios.py basic
[ ] Alert tests pass: python tests/test_monitoring_scenarios.py alerts (optional - takes ~10 min)

# Cleanup
[ ] Stop test coordinator: Ctrl+C
[ ] Stop monitoring: docker-compose down
```

---

## Performance Notes

- **First metrics**: Should appear in Prometheus within 30 seconds
- **Dashboard updates**: Grafana refreshes every 30 seconds by default
- **Alert evaluation**: Every 30 seconds, but requires duration (2m, 5m, etc.)
- **Alert firing**: Requires condition + duration, can take 3-7 minutes total
- **Full test suite**: ~30 minutes for comprehensive validation

---

## Next Steps After Testing

1. **If tests pass** ✅:
   - Documentation is complete and verified
   - Monitoring system is production-ready for your Mesh Coordinator
   - Save test results for future reference

2. **If tests fail** ❌:
   - Check troubleshooting section above
   - Review logs in monitoring/TROUBLESHOOTING.md
   - Verify all services are actually running

3. **Enhancements**:
   - Enable Slack notifications (see monitoring/MAINTENANCE_GUIDE.md)
   - Create custom dashboards for your use case
   - Set up regular health checks (see monitoring/QUICK_HEALTH_CHECK.md)

---

## Reference Documents

- **System Architecture**: monitoring/ARCHITECTURE.md
- **Alert Meanings**: monitoring/ALERT_REFERENCE.md
- **Daily Maintenance**: monitoring/MAINTENANCE_GUIDE.md
- **Troubleshooting**: monitoring/TROUBLESHOOTING.md
- **Quick Checks**: monitoring/QUICK_HEALTH_CHECK.md

---

**Ready to test?** Start with Step 1 above!
