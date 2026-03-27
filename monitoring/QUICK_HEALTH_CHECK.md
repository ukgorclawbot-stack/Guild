# Quick Health Check (5 Minutes)

**Purpose**: Fast verification that everything is working  
**Time**: ~5 minutes  
**When**: Daily, weekly, or whenever you want to verify the system

---

## One-Line Health Check

```bash
docker-compose -f monitoring/docker-compose.yml ps && \
echo "✅ Containers running" && \
curl -s http://localhost:9090/api/v1/targets | grep -c '"health":"up"' && \
echo "✅ Prometheus targets healthy"
```

**Expected Output**:
```
5 containers Up
✅ Containers running
4
✅ Prometheus targets healthy
```

---

## 5-Minute Checklist

**Time Box**: 5 minutes max

```
□ [30s] Check containers: docker-compose ps
  └─ All 5 should show "Up"

□ [1m] Check Prometheus targets: 
  └─ http://localhost:9090/targets
  └─ Should show 4-5 "UP" (green)

□ [1m] Check Grafana:
  └─ http://localhost:3000
  └─ Should load login page

□ [1m] Check AlertManager:
  └─ http://localhost:9093
  └─ Should show status page

□ [1m] Check for critical alerts:
  └─ http://localhost:9090/alerts
  └─ Look for red (firing) alerts
  └─ See ALERT_REFERENCE.md if concerned
```

---

## Copy-Paste Commands

### Check Status

```bash
# All in one
cd monitoring && \
echo "=== CONTAINERS ===" && docker-compose ps && \
echo -e "\n=== DISK USAGE ===" && du -sh prometheus/ && \
echo -e "\n=== PROMETHEUS TARGETS ===" && \
curl -s http://localhost:9090/api/v1/targets | grep -o '"job":"[^"]*","instance":"[^"]*","health":"[^"]*"' | head -10
```

### Quick Status Script

Save as `quick_check.sh`:

```bash
#!/bin/bash
echo "📊 MONITORING HEALTH CHECK"
echo "=========================="

# Containers
RUNNING=$(docker-compose -f monitoring/docker-compose.yml ps -q | wc -l)
echo "Containers: $RUNNING/5"

# Targets
TARGETS=$(curl -s http://localhost:9090/api/v1/targets | grep -c '"health":"up"')
echo "Targets healthy: $TARGETS/5"

# Alerts
FIRING=$(curl -s http://localhost:9090/api/v1/alerts | grep -c '"state":"firing"')
echo "Alerts firing: $FIRING"

# Disk
DISK=$(du -sh monitoring/prometheus/ | cut -f1)
echo "Disk usage: $DISK"

# Summary
if [ $RUNNING -eq 5 ] && [ $TARGETS -ge 4 ]; then
    echo -e "\n✅ System is healthy"
else
    echo -e "\n❌ Issues detected"
fi
```

Run with:
```bash
chmod +x quick_check.sh
./quick_check.sh
```

---

## What Each Check Means

### Containers

```bash
docker-compose ps
```

| Result | Meaning | Action |
|--------|---------|--------|
| All "Up" | ✅ Good | Continue |
| One "Restarting" | ⚠️ Recovering | Wait 30s, try again |
| One "Exited" | ❌ Problem | Check logs: `docker-compose logs <service>` |

### Prometheus Targets

```bash
http://localhost:9090/targets
```

| Count | Status | Meaning |
|-------|--------|---------|
| 5 UP | ✅ Perfect | Mesh Coordinator running |
| 4 UP, 1 DOWN | ✅ Good | Mesh Coordinator not running (expected) |
| 3 UP | ⚠️ Warning | One service is down |
| < 3 UP | ❌ Problem | See TROUBLESHOOTING.md |

### Grafana

```bash
curl http://localhost:3000/api/health
```

| Response | Meaning |
|----------|---------|
| `{"database":"ok",...}` | ✅ Working |
| Connection refused | ❌ Not running |
| Database error | ❌ Database issue |

### AlertManager

```bash
curl http://localhost:9093/api/v2/status
```

| Response | Meaning |
|----------|---------|
| JSON with status | ✅ Working |
| Connection refused | ❌ Not running |

### Disk Usage

```bash
du -sh monitoring/prometheus/
```

| Size | Meaning | Action |
|------|---------|--------|
| < 5GB | ✅ Healthy | Normal |
| 5-20GB | ⚠️ Growing | Monitor |
| > 20GB | ❌ Large | Consider cleanup |
| > 90% of disk | ⚠️ Critical | Delete old data |

---

## Alerts to Watch For

### If You See These, Investigate (See ALERT_REFERENCE.md)

**Critical (🔴 Red) - Act immediately**:
- MeshCoordinatorDown
- MeshCoordinatorCriticalErrorRate
- MeshCoordinatorHighMemoryStrict
- MeshCoordinatorVeryHighLatency

**Warning (🟡 Yellow) - Check soon**:
- MeshCoordinatorHighMemory
- MeshCoordinatorHighLatency
- NodeHighMemoryUsage
- NodeHighDiskUsage

**Info (ℹ️ Blue) - Note it**:
- Usually informational
- Typically self-resolving

---

## Green Light / Red Light

### ✅ Green Light (All Good)

```
✅ 5 containers Up
✅ 4-5 targets healthy
✅ Grafana loads
✅ No firing alerts (or only expected ones)
✅ Disk < 50% usage
```

**Action**: Nothing needed, system is healthy

---

### ⚠️ Yellow Light (Watch It)

```
⚠️ One target down
⚠️ Memory usage 70-85%
⚠️ Disk 70-85% usage
⚠️ A few warning alerts
```

**Action**: Monitor closely, investigate if trending worse

---

### 🔴 Red Light (Action Needed)

```
🔴 Multiple containers down
🔴 Most targets unhealthy
🔴 Critical alerts firing
🔴 Disk > 90% usage
🔴 Memory > 85% usage
```

**Action**: See TROUBLESHOOTING.md immediately

---

## Before Your Day

Copy this and run each morning:

```bash
#!/bin/bash
# Morning check
cd monitoring
docker-compose ps
curl -s http://localhost:9090/api/v1/targets | grep '"health":"down"' && echo "⚠️ Unhealthy targets!" || echo "✅ All targets healthy"
curl -s http://localhost:9090/api/v1/alerts | grep '"state":"firing"' && echo "⚠️ Alerts firing!" || echo "✅ No firing alerts"
echo "✅ Morning check complete"
```

---

## When Something Looks Wrong

1. **Take a screenshot** - For later investigation
2. **Note the time** - When did you first notice?
3. **Check the logs** - `docker-compose logs <service>`
4. **Read the alert** - See ALERT_REFERENCE.md
5. **Try restart** - `docker-compose restart <service>`
6. **Document** - Write down what happened

---

## Daily/Weekly Schedule

### Every Morning (30 seconds)
- Run quick check script
- Verify containers are up
- Check for new alerts

### Every Friday (5 minutes)
- Run full health check
- Review alert history
- Check disk usage trend

### Monthly (30 minutes)
- See MAINTENANCE_GUIDE.md
- Full system verification
- Review metrics and performance

---

## Reference

Need more details? See:
- **Alerts**: [ALERT_REFERENCE.md](ALERT_REFERENCE.md)
- **Troubleshooting**: [TROUBLESHOOTING.md](TROUBLESHOOTING.md)
- **Maintenance**: [MAINTENANCE_GUIDE.md](MAINTENANCE_GUIDE.md)
- **Architecture**: [ARCHITECTURE.md](ARCHITECTURE.md)

---

**Last Updated**: March 27, 2026  
**Use**: Save this for your daily routine!
