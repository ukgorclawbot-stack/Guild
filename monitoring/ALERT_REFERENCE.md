# Alert Rules Reference Guide

**Purpose**: Complete guide to every alert rule - what it means, why it fires, and what to do  
**For**: When you see an alert and need to understand it  
**Last Updated**: March 27, 2026

---

## Table of Contents

1. [Quick Lookup](#quick-lookup)
2. [Mesh Coordinator Alerts](#mesh-coordinator-alerts)
3. [Resource Alerts](#resource-alerts)
4. [Error & Performance Alerts](#error--performance-alerts)
5. [Consensus & Data Alerts](#consensus--data-alerts)
6. [Cost Alerts](#cost-alerts)
7. [Alert States Explained](#alert-states-explained)
8. [How to Respond](#how-to-respond)

---

## Quick Lookup

**By Severity**:
- **CRITICAL (Fire immediately, repeat every 5m)**: See [Critical Alerts](#critical-alerts)
- **WARNING (Check soon, repeat every 1h)**: See [Warning Alerts](#warning-alerts)
- **INFO (Informational, repeat daily)**: See [Info Alerts](#info-alerts)

**By Component**:
- **Mesh Coordinator**: [Mesh Coordinator Alerts](#mesh-coordinator-alerts)
- **Node (Host System)**: [Node Resource Alerts](#node-resource-alerts)
- **Containers**: [Container Resource Alerts](#container-resource-alerts)
- **Consensus System**: [Consensus Alerts](#consensus--data-alerts)
- **Errors & Performance**: [Error & Performance Alerts](#error--performance-alerts)
- **Cost**: [Cost Alerts](#cost-alerts)

**By Category**:
- **Availability**: Alerts about services being up/down
- **Performance**: Alerts about speed and latency
- **Resources**: Alerts about CPU, memory, disk
- **Errors**: Alerts about error rates and failures
- **Data**: Alerts about data consistency and completeness

---

## Critical Alerts (🔴 Immediate Action Needed)

These fire when something is severely broken and needs immediate attention.

---

### 🔴 MeshCoordinatorDown

**Severity**: CRITICAL  
**Repeat**: Every 5 minutes  
**Wait Time**: 2 minutes (must be down for 2+ minutes before alert fires)

#### What This Means

The Mesh Coordinator application is not running or not responding to health checks.

**Symptoms You'll See**:
- Mesh Coordinator container is crashed or stopped
- Service is not answering on port 8000
- No metrics available from the coordinator
- All coordinator-dependent operations fail

#### Why It Fires

```promql
up{job="mesh-coordinator"} == 0
```

This checks if Prometheus can successfully scrape metrics from the coordinator. If it can't:
- It means the coordinator isn't responding
- It means the service is down or crashing

#### What To Do

**Quick Fix (5 minutes)**:
```bash
# 1. Check if service is running
docker ps | grep mesh-coordinator

# 2. If not running, start it
docker run mesh-coordinator ...  # Or however you run it

# 3. If running but not responding
docker logs mesh-coordinator | tail -20

# 4. If crashes immediately, check startup logs
docker logs -f mesh-coordinator

# 5. Once running, verify metrics endpoint
curl http://localhost:8000/metrics | head -20
```

**Investigation (15 minutes)**:
```bash
# Check if port is in use by something else
lsof -i :8000

# Check system resources (maybe OOM killed)
docker stats mesh-coordinator

# Check recent system events
docker events --filter='container=mesh-coordinator' --since=5m

# Get detailed logs
journalctl -n 50 -u docker.service
```

**Deep Dive (30 minutes)**:
- Review Mesh Coordinator startup code
- Check dependency services (Redis, database, etc.)
- Review recent code changes
- Check for resource exhaustion (OOM, disk full)
- Review security group / firewall rules

---

### 🔴 MeshCoordinatorHighRestarts

**Severity**: CRITICAL  
**Repeat**: Every 5 minutes  
**Wait Time**: 5 minutes

#### What This Means

The Mesh Coordinator is restarting frequently - likely crashing and restarting in a loop.

**Symptoms You'll See**:
- Service restarts every few minutes
- Metrics disappear and reappear
- Logs show repeated startup sequences
- Connections kept dropping

#### Why It Fires

```promql
rate(process_start_time_seconds{job="mesh-coordinator"}[1h]) > 0.1
```

This checks if the process is restarting more than 0.1 times per second (6+ times per minute).

#### What To Do

**Quick Fix (5 minutes)**:
```bash
# 1. Check the restart loop
docker logs mesh-coordinator | tail -50

# 2. Look for panic, error, or assertion messages
docker logs mesh-coordinator | grep -i "panic\|error\|assertion"

# 3. If crashing on startup, check
#    - Configuration is valid
#    - Dependencies are available
#    - Ports aren't already in use

# 4. Stop the restart loop
docker stop mesh-coordinator
# Wait a minute before restarting to break the loop
sleep 60
docker start mesh-coordinator
```

**Investigation (15 minutes)**:
- Check coordinator logs for the actual error
- Verify dependencies (database, cache, etc.) are running
- Check if configuration is valid
- Review recent code or configuration changes
- Check system resources (disk space, memory)

**Common Causes**:
- Database connection failures → Check database is running
- Configuration parsing errors → Validate config file syntax
- Missing environment variables → Check all required vars are set
- Dependency services down → Check Redis, database, etc.
- Resource exhaustion → Check disk space, especially `/tmp`

---

### 🔴 MeshCoordinatorHighMemoryStrict

**Severity**: CRITICAL  
**Repeat**: Every 5 minutes  
**Wait Time**: 2 minutes (must be at limit for 2+ minutes)

#### What This Means

Mesh Coordinator memory usage is at 85% or higher of its allocated memory.

**Symptoms You'll See**:
- Memory graph near the top
- System becomes unresponsive
- New requests are rejected
- OOM (Out of Memory) killer may activate next

#### Why It Fires

```promql
(process_resident_memory_bytes{job="mesh-coordinator"} / 536870912) * 100 > 85
```

Memory usage > 85% of 512MB (or whatever is allocated).

#### What To Do

**Immediate (3 minutes)**:
```bash
# Stop accepting new work (if possible)
# This prevents OOM killer from crashing the service

# Check what's using memory
docker top mesh-coordinator

# Check for memory leaks
# Memory should be roughly stable, not always increasing

docker stats mesh-coordinator --no-stream
# Watch if % increases continuously
```

**Quick Fix (10 minutes)**:
```bash
# Restart to clear any leaked memory
docker restart mesh-coordinator

# Monitor after restart
docker stats mesh-coordinator

# If memory grows again immediately, there's a leak
```

**Long-term Fix (30+ minutes)**:
- Increase allocated memory in docker-compose.yml
- Or investigate memory leak in coordinator code
- Profile the application to find leak source
- Review recent changes that might cause leak

---

### 🔴 MeshCoordinatorVeryHighLatency

**Severity**: CRITICAL  
**Repeat**: Every 5 minutes  
**Wait Time**: 2 minutes

#### What This Means

Mesh Coordinator is responding to requests but very slowly - 99th percentile latency > 500ms.

**Symptoms You'll See**:
- Clients timeout waiting for responses
- Performance graphs show spike
- Users report "everything is slow"
- May cascade to other services

#### Why It Fires

```promql
histogram_quantile(0.99, rate(mesh_directory_lookup_latency_seconds_bucket[5m])) > 0.5
```

99th percentile latency > 500 milliseconds (0.5 seconds).

#### What To Do

**Quick Diagnosis (5 minutes)**:
```bash
# Is it database latency?
# Check database response times in coordinator logs

# Is it network latency?
# Check network bandwidth: docker stats

# Is it CPU saturation?
# Check CPU usage: docker top mesh-coordinator

# Is it a specific operation?
# Check coordinator logs for slow queries
docker logs mesh-coordinator | grep "latency\|slow"
```

**Quick Fix (15 minutes)**:
```bash
# If database is slow:
# - Restart database
# - Check if database queries need indexes

# If network is congested:
# - Check for large data transfers
# - Reduce batch size if configurable

# If CPU bound:
# - Check if background jobs are running
# - Reduce concurrent requests if possible

# General: restart coordinator
docker restart mesh-coordinator
```

**Long-term (30+ minutes)**:
- Profile coordinator to find bottleneck
- Optimize database queries
- Add caching if applicable
- Consider vertical scaling (more CPU)
- Review recent code changes

---

### 🔴 MeshCoordinatorNoProviders

**Severity**: CRITICAL  
**Repeat**: Every 5 minutes  
**Wait Time**: 5 minutes

#### What This Means

No services are registered in the Mesh Coordinator.

**Symptoms You'll See**:
- Directory is empty
- Service discovery returns nothing
- All services appear unavailable
- Service-to-service communication breaks

#### Why It Fires

```promql
mesh_coordinator_total_entries{job="mesh-coordinator"} == 0
```

Total number of entries (services) registered is zero.

#### What To Do

**Quick Check (5 minutes)**:
```bash
# Is coordinator up?
curl http://localhost:8000/health

# Are any services trying to register?
# Check their logs

docker logs <service> | grep -i register

# Is registration endpoint working?
curl http://localhost:8000/register -X POST

# Check coordinator status
curl http://localhost:8000/status
```

**Quick Fix (15 minutes)**:
```bash
# Restart coordinator to reset
docker restart mesh-coordinator

# Restart services that should register
docker restart <service1> <service2> ...

# Verify services appear
curl http://localhost:8000/services
```

**Investigation (30 minutes)**:
- Check if services are actually running
- Check if services know coordinator URL
- Check network connectivity between services and coordinator
- Review registration timeout settings
- Check coordinator logs for registration errors

---

### 🔴 MeshCoordinatorCriticalErrorRate

**Severity**: CRITICAL  
**Repeat**: Every 5 minutes  
**Wait Time**: 2 minutes

#### What This Means

5% or more of requests to Mesh Coordinator are returning errors.

**Symptoms You'll See**:
- Clients getting errors
- Service discovery failures
- High failure rates in logs
- Cascading failures to dependent services

#### Why It Fires

```promql
(rate(mesh_directory_errors_total[5m]) / rate(mesh_directory_requests_total[5m])) * 100 > 5
```

Error rate > 5% (5+ errors per 100 requests).

#### What To Do

**Immediate (5 minutes)**:
```bash
# Check what errors are occurring
docker logs mesh-coordinator | grep -i error | tail -20

# Check if database/dependencies are responding
curl http://coordinator-db:5432 || echo "DB unreachable"

# Check resource availability
docker stats mesh-coordinator --no-stream

# Restart coordinator
docker restart mesh-coordinator

# Monitor immediately after
docker logs -f mesh-coordinator
```

**Investigation (15 minutes)**:
- Are dependencies available? (DB, cache, other services)
- Are there network connectivity issues?
- Is there a data corruption issue?
- Are there resource constraints?
- Review recent code changes

**Patterns to Look For**:
- All requests fail → Service completely broken
- Intermittent failures → Network or resource issue
- Specific operation fails → Logic error or data issue
- Failures increasing over time → Resource leak or gradual failure

---

## Warning Alerts (🟡 Investigate Soon)

These fire when things are degrading but still working.

---

### 🟡 MeshCoordinatorHighMemory

**Severity**: WARNING  
**Repeat**: Every 1 hour  
**Wait Time**: 5 minutes

#### What This Means

Memory usage is 70-85% (elevated but not critical).

**Symptoms You'll See**:
- Memory graph trending upward
- System performance may start degrading
- Not yet emergency, but getting close

#### Why It Fires

```promql
(process_resident_memory_bytes{job="mesh-coordinator"} / 536870912) * 100 > 70
```

Memory usage > 70% of allocated.

#### What To Do

**This Week**:
- Monitor trending - is it stable or increasing?
- If increasing → Memory leak, needs investigation
- If stable → Normal for this workload

**This Month**:
- Consider increasing memory allocation
- Or investigate memory usage patterns
- Profile the application if uptrend continues

---

### 🟡 MeshCoordinatorHighLatency

**Severity**: WARNING  
**Repeat**: Every 1 hour  
**Wait Time**: 5 minutes

#### What This Means

99th percentile latency is 200-500ms (slower than desired).

**Symptoms You'll See**:
- Response times degrading
- Users may notice slowness
- Approaching critical latency threshold

#### Why It Fires

```promql
histogram_quantile(0.99, rate(mesh_directory_lookup_latency_seconds_bucket[5m])) > 0.2
```

99th percentile latency > 200ms (0.2 seconds).

#### What To Do

**This Week**:
- Investigate root cause
- Profile coordinator to find bottleneck
- Check database query performance
- Review coordinator logs for slow operations

**This Month**:
- Implement optimizations if needed
- Consider caching for frequent lookups
- Optimize database queries

---

### 🟡 MeshCoordinatorErrorRate

**Severity**: WARNING  
**Repeat**: Every 1 hour  
**Wait Time**: 5 minutes

#### What This Means

1-5% of requests are returning errors (elevated but not critical).

**Symptoms You'll See**:
- Some requests failing
- Error logs show intermittent failures
- Clients may be retrying

#### Why It Fires

```promql
(rate(mesh_directory_errors_total[5m]) / rate(mesh_directory_requests_total[5m])) * 100 > 1
```

Error rate > 1% (1+ error per 100 requests).

#### What To Do

**Today**:
- Check what's causing errors
- Verify dependencies are stable
- Check for recent code changes

**This Week**:
- Investigate root cause
- Fix the code issue if it's a bug
- Monitor if errors continue

---

### 🟡 MeshCoordinatorConsensusLag

**Severity**: WARNING  
**Repeat**: Every 1 hour  
**Wait Time**: 5 minutes

#### What This Means

The consensus system has more than 1000 unprocessed events in the event log.

**Symptoms You'll See**:
- Event processing is falling behind
- Directory updates may be delayed
- Consensus accuracy may degrade if not fixed

#### Why It Fires

```promql
mesh_consensus_event_log_lag_events{job="mesh-coordinator"} > 1000
```

Event log lag > 1000 events.

#### What To Do

**Quick Check (5 minutes)**:
```bash
# Check current lag
curl http://localhost:8000/metrics | grep consensus_lag

# Check if event processing is stuck
docker logs mesh-coordinator | grep -i consensus
```

**Fix (30 minutes)**:
- Verify event processor is running
- Check for deadlocks or stalls
- Increase processing concurrency if configurable
- Restart coordinator if stuck

---

### 🟡 MeshCoordinatorEventDeduplicationFailure

**Severity**: WARNING  
**Repeat**: Every 1 hour  
**Wait Time**: 5 minutes

#### What This Means

Many duplicate events are being detected (0.1+ per second).

**Symptoms You'll See**:
- Duplicate events in logs
- Potential data consistency issues
- Event deduplication system busy

#### Why It Fires

```promql
rate(mesh_consensus_duplicate_events_detected_total[5m]) > 0.1
```

Duplicate detection rate > 0.1 per second (6+ per minute).

#### What To Do

**Investigation (15 minutes)**:
- Why are duplicates being generated?
- Are retries configured too aggressively?
- Is there a network issue causing re-sending?
- Is a service in a restart loop?

**Fix**:
- Stabilize the services causing duplicates
- Adjust retry parameters if needed
- Ensure idempotency in event handling

---

### 🟡 MeshCoordinatorCostAnomaly

**Severity**: WARNING  
**Repeat**: Every 1 hour  
**Wait Time**: 10 minutes

#### What This Means

Actual cost is deviating >50% from predicted cost.

**Symptoms You'll See**:
- Cost metrics show significant variance
- Predicted vs actual cost is diverging
- May indicate waste or untracked services

#### Why It Fires

```promql
(abs(mesh_cost_analytics_actual_cost - mesh_cost_analytics_predicted_cost) / 
 mesh_cost_analytics_predicted_cost) * 100 > 50
```

Cost deviation > 50%.

#### What To Do

**Investigation (30 minutes)**:
- Are new services running that weren't predicted?
- Are services using more resources than expected?
- Has traffic pattern changed significantly?
- Review cost model accuracy

**Fix**:
- Adjust predictions to match actual usage
- Identify and optimize expensive services
- Review for wasted resources

---

### 🟡 NodeHighMemoryUsage

**Severity**: WARNING  
**Repeat**: Every 1 hour  
**Wait Time**: 5 minutes

#### What This Means

Host system memory usage is 85%+.

**Symptoms You'll See**:
- Overall system slowness
- Page faults or swapping
- Coordinator performance may degrade

#### Why It Fires

```promql
(1 - (node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)) * 100 > 85
```

Host memory usage > 85%.

#### What To Do

**Quick Fix (5 minutes)**:
```bash
# See what's using memory
free -h          # Overall system
top -b -n 1      # By process

# Stop non-essential services
docker stop <service>

# Reboot if severely stuck
# But stop services gracefully first
```

**Long-term**:
- Add more RAM to host
- Reduce coordinator memory allocation
- Stop unnecessary services
- Optimize application memory use

---

### 🟡 NodeHighDiskUsage

**Severity**: WARNING  
**Repeat**: Every 1 hour  
**Wait Time**: 5 minutes

#### What This Means

Host disk is 85%+ full.

**Symptoms You'll See**:
- Slow disk I/O
- Coordinator may fail to write metrics
- Services may fail to start

#### Why It Fires

```promql
(1 - (node_filesystem_avail_bytes / node_filesystem_size_bytes)) * 100 > 85
```

Disk usage > 85%.

#### What To Do

**Quick Fix (15 minutes)**:
```bash
# See what's using disk
du -sh /*          # Top-level directories
du -sh /var/lib/docker/*  # Docker data

# Remove old logs
rm -rf monitoring/prometheus/data/wal/*  # Old WAL files
docker system prune -a   # Remove unused containers/images

# Check Prometheus retention
du -sh monitoring/prometheus/data/
# If too large, restart Prometheus (triggers cleanup)
docker-compose restart prometheus
```

**Long-term**:
- Add more disk space
- Increase retention cleanup in Prometheus config
- Delete old backups
- Consider moving to larger storage

---

### 🟡 ContainerHighMemory

**Severity**: WARNING  
**Repeat**: Every 1 hour  
**Wait Time**: 5 minutes

#### What This Means

A container is using 85%+ of its memory limit.

**Symptoms You'll See**:
- Container performance degrading
- Specific container is memory constrained
- May be killed by OOM if memory allocation insufficient

#### Why It Fires

```promql
(container_memory_usage_bytes / container_spec_memory_limit_bytes) * 100 > 85
```

Container memory > 85% of its limit.

#### What To Do

- Identify which container (alert includes container name)
- Restart the container to clear memory
- Long-term: increase memory limit or optimize application

---

### 🟡 MeshCoordinatorCleanupFailure

**Severity**: WARNING  
**Repeat**: Every 1 hour  
**Wait Time**: 5 minutes

#### What This Means

TTL-based cleanup (removing expired entries) is failing.

**Symptoms You'll See**:
- Stale entries accumulating
- Storage growing larger than expected
- May eventually cause performance issues

#### Why It Fires

```promql
increase(mesh_coordinator_ttl_cleanup_failures_total[1h]) > 0
```

Any cleanup failures in the past hour.

#### What To Do

**Investigation (15 minutes)**:
- Are there corrupted entries?
- Is database responsive?
- Are there permission issues?
- Check coordinator logs for cleanup errors

**Fix**:
- Restart coordinator
- Manually clean up if needed
- Verify database health

---

## Resource Alerts

### Node Resource Alerts

See [NodeHighMemoryUsage](#-nodehighmemoryusage) and [NodeHighDiskUsage](#-nodehighdiskusage) above.

### Container Resource Alerts

See [ContainerHighMemory](#-containerhighmemory) above.

---

## Error & Performance Alerts

### Mesh Coordinator Errors

See [MeshCoordinatorCriticalErrorRate](#-meshcoordinatorcriticalerrorrate) and [MeshCoordinatorErrorRate](#-meshcoordinatorerrorrate) above.

### Latency Alerts

See [MeshCoordinatorVeryHighLatency](#-meshcoordinatorveryhi

ghlatency) and [MeshCoordinatorHighLatency](#-meshcoordinatorhighlatency) above.

---

## Consensus & Data Alerts

### Data Completeness

See [MeshCoordinatorNoProviders](#-meshcoordinatornoproviders), [MeshCoordinatorConsensusLag](#-meshcoordinatorconsensusla), and [MeshCoordinatorEventDeduplicationFailure](#-meshcoordinatoreventdeduplicationfailure) above.

---

## Cost Alerts

See [MeshCoordinatorCostAnomaly](#-meshcoordinatorcoastanomaly) above.

---

## Alert States Explained

### Alert States

An alert can be in one of three states:

```
PENDING (Gray)
└─ Alert condition is true, but not yet for the full duration
└─ Example: "down for 30 seconds" but requires "down for 2m"
└─ No notification yet

↓ (after "for" duration passes)

FIRING (Red)
└─ Alert condition has been true for full duration
└─ Notification sent
└─ Will repeat at configured interval
└─ Status: "someone should fix this now"

↓ (when alert condition becomes false)

RESOLVED (Green)
└─ Alert condition is no longer true
└─ Service has recovered
└─ Final notification sent with resolution time
└─ Status: "issue has been fixed"
```

### Example Timeline

```
14:00:00 - Service goes down
         → Prometheus detects: up == 0
         → Alert: PENDING (waiting for 2m)

14:01:00 - Still down
         → Alert: PENDING (1m waited, need 1m more)

14:02:00 - Still down, 2m has passed
         → Alert: FIRING
         → Notification sent
         → "Slack: MeshCoordinatorDown"

14:05:00 - Still down (3m since alert fired)
         → Alert: still FIRING
         → Repeat notification
         → "Slack: MeshCoordinatorDown"

14:07:00 - Service recovers (up == 1)
         → Alert condition: up != 0
         → Alert: RESOLVED
         → Notification sent
         → "Slack: [RESOLVED] MeshCoordinatorDown"
```

---

## How to Respond

### Response by Severity

#### 🔴 CRITICAL Alert

**Response Time**: Within 5 minutes  
**When**: During business hours, immediately  
**What**: Page yourself, wake up, or alert oncall

```
1. Page yourself (or wake someone)
2. Read the alert details
3. Assess: Is it actually broken?
4. Quick fix or escalate
5. Monitor recovery
```

#### 🟡 WARNING Alert

**Response Time**: Within 1 hour  
**When**: During business hours  
**What**: Look at it soon, plan to investigate

```
1. Read the alert
2. Assess: Is it trending worse?
3. If stable: check later
4. If increasing: investigate today
5. If severe: escalate to critical
```

#### ℹ️ INFO Alert

**Response Time**: Within 1 day  
**When**: When convenient  
**What**: Nice to know, usually self-resolving

```
1. If you see it, acknowledge it
2. If interesting, review it
3. Usually doesn't require action
```

---

### Investigation Checklist

When you see an alert, follow this process:

```
□ Step 1: Understand the alert
  - Read the alert name
  - Read the description
  - Check the severity

□ Step 2: Is it real?
  - Check the graph
  - Is the problem visible?
  - False positives happen sometimes

□ Step 3: What's the root cause?
  - Check logs for error messages
  - Check dependencies are running
  - Check resource availability

□ Step 4: Take action
  - Quick fix if obvious
  - Or investigate deeper
  - Or escalate if unsure

□ Step 5: Verify resolution
  - Confirm alert clears
  - Monitor for re-occurrence
  - Document what happened
```

---

### Common Responses

**"Service is down"**
```bash
docker ps                          # Is it running?
docker logs <service> | tail -20   # What's the error?
docker restart <service>           # Restart it
```

**"Performance is degraded"**
```bash
docker stats <service>             # Resource usage?
curl http://localhost:8000/metrics | grep -i latency  # Latency metrics?
docker logs <service> | grep -i slow  # Slow operations in logs?
```

**"Resource limit exceeded"**
```bash
docker stats                       # What's using resources?
# Increase limit OR reduce load OR investigate leak
```

---

## Document References

- **Maintenance**: [MAINTENANCE_GUIDE.md](MAINTENANCE_GUIDE.md)
- **Troubleshooting**: [TROUBLESHOOTING.md](TROUBLESHOOTING.md)
- **Architecture**: [ARCHITECTURE.md](ARCHITECTURE.md)

---

**Last Updated**: March 27, 2026  
**Audience**: Solo Maintainer  
**Quick Reference**: Save this page for quick lookup when alerts fire!
