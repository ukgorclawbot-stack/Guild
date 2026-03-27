# Troubleshooting Guide

**Purpose**: Solve common problems with the monitoring stack  
**For**: When something isn't working  
**Last Updated**: March 27, 2026

---

## Table of Contents

1. [Containers Won't Start](#containers-wont-start)
2. [Metrics Not Flowing](#metrics-not-flowing)
3. [Alerts Not Firing](#alerts-not-firing)
4. [Grafana Issues](#grafana-issues)
5. [Performance Problems](#performance-problems)
6. [Data/Storage Issues](#datastorage-issues)

---

## Containers Won't Start

### Symptom: "Restarting" or "Exited"

```bash
$ docker-compose ps
NAME                 STATUS              PORTS
mesh-prometheus      Exited (1)          
```

### Diagnosis

```bash
# 1. Check logs
docker-compose logs prometheus | tail -50

# 2. Look for the error message
```

### Common Solutions

| Error | Solution |
|-------|----------|
| `port already in use` | `lsof -i :9090` then `kill -9 <PID>` |
| `no such file` | Verify config files exist: `ls monitoring/*.yml` |
| `permission denied` | Fix volume permissions: `chmod 755 monitoring/prometheus/` |
| `OOMkilled` | Increase memory limit in docker-compose.yml |
| `cannot connect to Docker` | Verify Docker is running: `docker ps` |

---

## Metrics Not Flowing

### Symptom: No metrics in Prometheus or empty graphs in Grafana

### Quick Diagnosis

```bash
# Step 1: Check Prometheus targets
curl -s http://localhost:9090/api/v1/targets | grep -o '"health":"[^"]*"'

# Expected output: health: "up" (at least 4 times)
# If seeing "down": target service isn't running or not responding
```

### Solutions

**If mesh-coordinator target is down**:
```bash
# Coordinator needs to be running to provide metrics
docker start mesh-coordinator  # Or however you run it
curl http://localhost:8000/metrics  # Verify endpoint works
```

**If other targets are down**:
```bash
# Check that service is running
docker ps | grep <service-name>

# Check it's answering on the right port
curl http://localhost:<port>/metrics
```

**If Prometheus can't scrape**:
```bash
# Check Prometheus logs
docker-compose logs prometheus | grep -i scrape

# Restart Prometheus
docker-compose restart prometheus
```

---

## Alerts Not Firing

### Symptom: Alert rule exists but never fires even when condition is true

### Quick Diagnosis

```bash
# Step 1: Check alert rule is loaded
curl -s http://localhost:9090/api/v1/rules | grep -c '"name"'
# Should return > 0

# Step 2: Check specific alert
curl -s http://localhost:9090/api/v1/rules | grep 'MeshCoordinatorDown'
# Should return the alert configuration

# Step 3: Check if rule is evaluating
curl -s http://localhost:9090/api/v1/alerts | grep MeshCoordinatorDown
# Should show state: firing or inactive
```

### Solutions

**Alert rule not loaded**:
```bash
# Check prometheus-rules.yml syntax
# YAML is sensitive to indentation

# Reload without restarting
curl -X POST http://localhost:9090/-/reload

# Or restart
docker-compose restart prometheus
```

**Alert rule is loaded but not firing**:
```bash
# Test the alert expression manually
# Go to http://localhost:9090/graph

# Paste the PromQL expression, e.g.:
# up{job="mesh-coordinator"} == 0

# If it shows 0 results, condition isn't met (correct)
# If it shows > 0, alert should fire (check duration)
```

**AlertManager not receiving alerts**:
```bash
# Check AlertManager is running
docker-compose ps alertmanager

# Check it's responding
curl http://localhost:9093/api/v2/status

# Check Prometheus is sending to AlertManager
docker-compose logs prometheus | grep -i alertmanager
```

---

## Grafana Issues

### Can't Connect to Grafana

```bash
# Check it's running
docker-compose ps grafana
# If "Down": docker-compose restart grafana

# Check port
curl http://localhost:3000/api/health
# Should return JSON with database: ok

# Check logs
docker-compose logs grafana | tail -50
```

### Can't Log In

Default credentials: `admin` / `admin`

If that doesn't work:
```bash
# Check Grafana logs for errors
docker-compose logs grafana

# Reset admin password
docker exec mesh-grafana grafana-cli admin reset-admin-password newpassword

# Restart Grafana
docker-compose restart grafana
```

### No Data in Graphs

```bash
# Verify datasource is configured
# http://localhost:3000 → gear icon → Data Sources → Prometheus

# Click "Test" button - should say "Data source is working"

# If not working:
# 1. Check Prometheus is running: http://localhost:9090/api/v1/status
# 2. Check metrics exist: curl http://localhost:9090/api/v1/query?query=up
# 3. Restart Grafana: docker-compose restart grafana
```

### Dashboard Not Loading

```bash
# Check if dashboard is provisioned
# See: http://localhost:3000 → Dashboards

# If missing, check provisioning config
# monitoring/grafana-provisioning/dashboards/dashboards.yml

# Restart Grafana
docker-compose restart grafana
```

---

## Performance Problems

### Prometheus Slow to Respond

```bash
# Check resource usage
docker stats mesh-prometheus --no-stream

# If high memory (> 90%): restart to clear
docker-compose restart prometheus

# If consistently high: increase memory in docker-compose.yml

# Check number of metrics
curl -s http://localhost:9090/api/v1/query?query='count(*)' | grep -o '"value":"[^"]*"'
# > 1 million metrics = very high, consider cleanup
```

### Queries Take Too Long

```bash
# Check Prometheus logs for slow queries
docker-compose logs prometheus | grep -i slow

# Simplify queries (use shorter time ranges)
# Or use pre-calculated recording rules instead of computing on-the-fly

# Restart Prometheus
docker-compose restart prometheus
```

### System Overall Slow

```bash
# Check all container resources
docker stats

# If coordinator is using > 80% of allocated:
# Increase memory in docker-compose.yml
# Or restart to clear memory: docker-compose restart mesh-coordinator

# If host system is slow:
# Check disk space: df -h
# Check memory: free -h
# Check CPU: top
```

---

## Data/Storage Issues

### Disk Full

```bash
# Check usage
du -sh monitoring/prometheus/

# Delete old WAL files
rm -rf monitoring/prometheus/data/wal/*

# Restart Prometheus (triggers cleanup)
docker-compose restart prometheus

# If still full, clean up Docker
docker system prune -a
```

### Metrics Disappearing

```bash
# Check if Prometheus is running
docker-compose ps prometheus

# Check retention settings in prometheus.yml
# global:
#   retention:
#     size: '50GB'      # Size limit
#     retention: 30d    # Time limit

# If hitting retention limit, old data gets deleted

# To keep more data:
# Increase size or retention in prometheus.yml
# Restart Prometheus to apply changes
```

### Corrupted Data

```bash
# If data seems corrupt (queries return strange results):

# Restart to rescan
docker-compose down
docker-compose up -d

# If problem persists:
# Delete corrupted data and start fresh
rm -rf monitoring/prometheus/data/*
docker-compose down
docker-compose up -d

# Metrics will start collecting fresh
```

---

## Network/Connectivity

### Can't Reach Services from Browser

```bash
# Test connectivity
curl http://localhost:9090    # Prometheus
curl http://localhost:3000    # Grafana
curl http://localhost:9093    # AlertManager

# If "Connection refused":
# 1. Service not running: docker-compose ps
# 2. Port already in use: lsof -i :9090
# 3. Docker networking issue: docker-compose logs

# Restart the service
docker-compose restart prometheus
```

### Services Can't Communicate (Within Docker)

```bash
# Test Docker-to-Docker communication
docker exec mesh-prometheus curl http://mesh-prometheus:9090/status
# Should work

# If fails:
# 1. Check docker network: docker network ls
# 2. Verify services on same network: docker network inspect monitoring_default
# 3. Restart services: docker-compose restart

# Verify in compose file:
# All services should reference each other by service name
# prometheus should reference alertmanager:9093 (not localhost)
```

---

## Quick Fixes (Try These First)

```bash
# Most problems go away with:
1. docker-compose down
2. docker-compose up -d
3. sleep 30
4. Check again

# For persistent issues:
1. Check logs: docker-compose logs <service>
2. Check disk space: df -h
3. Check resource usage: docker stats
4. Verify connectivity: curl http://localhost:PORT
5. Check config files for syntax errors: cat monitoring/*.yml
```

---

## Where to Find Help

| Problem | Look Here |
|---------|-----------|
| What does this alert mean? | [ALERT_REFERENCE.md](ALERT_REFERENCE.md) |
| How do I maintain this? | [MAINTENANCE_GUIDE.md](MAINTENANCE_GUIDE.md) |
| How does this work? | [ARCHITECTURE.md](ARCHITECTURE.md) |
| How do I use it? | [QUICK_HEALTH_CHECK.md](QUICK_HEALTH_CHECK.md) |
| Container logs | `docker-compose logs <service>` |
| Prometheus metrics | http://localhost:9090 |
| Grafana dashboards | http://localhost:3000 |

---

**Last Updated**: March 27, 2026  
**For**: Quick problem-solving during emergencies
