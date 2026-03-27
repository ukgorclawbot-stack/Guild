# Mesh Directory Operations Runbook v1.0

**Document Date**: 2026-03-27
**System**: Mesh Directory Coordinator (Production)
**Audience**: Operations/SRE Teams, On-Call Engineers

---

## Table of Contents

1. [Daily Operations](#daily-operations)
2. [Health Check Procedures](#health-check-procedures)
3. [Incident Response](#incident-response)
4. [Troubleshooting Guide](#troubleshooting-guide)
5. [Escalation Matrix](#escalation-matrix)
6. [Common Issues & Solutions](#common-issues--solutions)
7. [Backup & Disaster Recovery](#backup--disaster-recovery)
8. [Maintenance Windows](#maintenance-windows)

---

## Daily Operations

### Morning Standup (5 minutes)

**Time**: 9:00 AM UTC (or your local start time)
**Owner**: On-call SRE
**Checklist**:

```bash
#!/bin/bash
# Daily ops standup script

echo "=== MESH DIRECTORY DAILY STANDUP ==="
echo "Date: $(date)"

# Check cluster health
echo -e "\n[1/5] Cluster Status:"
kubectl cluster-info
kubectl get nodes | grep -E "Ready|NotReady"

# Check coordinator pods
echo -e "\n[2/5] Coordinator Pod Status:"
kubectl get pods -n mesh-directory -l app=mesh-coordinator -o wide
READY=$(kubectl get pods -n mesh-directory -l app=mesh-coordinator --no-headers | grep "1/1" | wc -l)
echo "Ready replicas: $READY/3"
if [ "$READY" -lt 3 ]; then
  echo "⚠️  WARNING: Not all replicas are ready!"
fi

# Check PVC status
echo -e "\n[3/5] Storage Status:"
kubectl get pvc -n mesh-directory
SPACE=$(kubectl exec -n mesh-directory mesh-coordinator-0 -- df -h /data | tail -1)
echo "Storage usage: $SPACE"

# Check recent errors in logs
echo -e "\n[4/5] Recent Errors (last 10 minutes):"
kubectl logs -n mesh-directory -l app=mesh-coordinator --since=10m --timestamps=true | grep -i error | tail -10 || echo "No errors detected"

# Quick metrics check
echo -e "\n[5/5] Quick Metrics:"
echo "Checking Prometheus for key metrics..."
curl -s http://prometheus:9090/api/v1/query?query=mesh_coordinator_total_entries | jq '.data.result[0].value[1]' || echo "Prometheus unavailable"

echo -e "\n✅ Standup Complete"
```

**Success Criteria**:
- ✅ All 3 replicas running
- ✅ All pods in `Running` state with `1/1` containers ready
- ✅ No error logs in past 10 minutes
- ✅ Storage usage < 80%

**If any check fails**: Follow [Incident Response](#incident-response) section

---

### Hourly Health Checks (Automated)

**Frequency**: Every 1 hour (automated by monitoring system)
**Owner**: Monitoring/Alerting system
**Checks**:

```yaml
# Prometheus alert rules (prometheus-rules.yaml)
groups:
- name: mesh-directory
  interval: 1m
  rules:
  
  # Health check: All replicas running
  - alert: MeshCoordinatorReplicasDown
    expr: count(kube_pod_ready{pod=~"mesh-coordinator-.*"}) < 3
    for: 2m
    annotations:
      summary: "Mesh Coordinator replicas down"
      description: "Only {{ $value }} of 3 replicas ready"
  
  # Memory usage check
  - alert: MeshCoordinatorHighMemory
    expr: container_memory_usage_bytes{pod=~"mesh-coordinator-.*"} / 536870912 > 0.8
    for: 5m
    annotations:
      summary: "Mesh Coordinator memory usage > 80%"
      description: "Current usage: {{ $value | humanize }}%"
  
  # CPU usage check
  - alert: MeshCoordinatorHighCPU
    expr: rate(container_cpu_usage_seconds_total{pod=~"mesh-coordinator-.*"}[5m]) > 0.5
    for: 5m
    annotations:
      summary: "Mesh Coordinator CPU usage > 50%"
  
  # Latency check
  - alert: MeshCoordinatorHighLatency
    expr: histogram_quantile(0.99, mesh_directory_lookup_latency_seconds) > 0.2
    for: 5m
    annotations:
      summary: "Mesh Coordinator p99 latency > 200ms"
      description: "Current p99: {{ $value | humanizeDuration }}"
```

**Alert Actions**:
- **Low Priority** (Yellow): Log in Slack #mesh-alerts, no action yet
- **High Priority** (Red): Page on-call engineer, open incident
- **Critical** (Flashing Red): Immediate escalation to engineering team

---

### Daily Maintenance (Optional, off-peak hours)

**Time**: 2:00 AM UTC (low traffic window)
**Owner**: On-call SRE
**Tasks**:

1. **Log Rotation**
   ```bash
   kubectl exec -n mesh-directory mesh-coordinator-0 -- /bin/bash -c "
     # Archive old logs
     find /var/log/mesh-coordinator -type f -name '*.log' -mtime +7 -exec gzip {} \;
     # Remove very old logs (>30 days)
     find /var/log/mesh-coordinator -type f -name '*.log.gz' -mtime +30 -delete
   "
   ```

2. **Database Integrity Check** (if using SQLite persistence)
   ```bash
   kubectl exec -n mesh-directory mesh-coordinator-0 -- sqlite3 /data/mesh-directory.db "PRAGMA integrity_check;" | head -1
   # Expected output: "ok"
   ```

3. **Metric Export Validation**
   ```bash
   # Check if Prometheus is scraping metrics
   curl -s http://prometheus:9090/api/v1/query?query=mesh_coordinator_total_entries | jq '.status'
   # Expected output: "success"
   ```

**Duration**: ~15 minutes
**Success**: No errors in above checks

---

## Health Check Procedures

### Manual Health Check (Run before escalating)

```bash
#!/bin/bash
# Run this script to perform comprehensive health check

echo "=== MESH DIRECTORY COMPREHENSIVE HEALTH CHECK ==="

# 1. Pod Status Check
echo -e "\n[CHECK 1] Pod Status"
POD_STATUS=$(kubectl get pods -n mesh-directory -l app=mesh-coordinator -o json)
RUNNING=$(echo $POD_STATUS | jq '[.items[] | select(.status.phase=="Running")] | length')
READY=$(echo $POD_STATUS | jq '[.items[] | select(.status.conditions[].type=="Ready" and .status.conditions[].status=="True")] | length')

echo "Running: $RUNNING/3"
echo "Ready: $READY/3"

if [ "$READY" -lt 3 ]; then
  echo "❌ FAILED: Not all pods ready"
  kubectl describe pods -n mesh-directory -l app=mesh-coordinator
  exit 1
fi

# 2. API Endpoint Check
echo -e "\n[CHECK 2] API Endpoint Health"
ENDPOINTS=$(kubectl get endpoints -n mesh-directory mesh-coordinator -o json)
READY_ADDRESSES=$(echo $ENDPOINTS | jq '.subsets[0].addresses | length')
echo "Ready endpoints: $READY_ADDRESSES"

if [ "$READY_ADDRESSES" -lt 1 ]; then
  echo "❌ FAILED: No ready endpoints"
  exit 1
fi

# 3. Connectivity Check
echo -e "\n[CHECK 3] Service Connectivity"
for i in {0..2}; do
  POD="mesh-coordinator-$i"
  echo -n "  $POD: "
  kubectl exec -n mesh-directory $POD -- curl -s http://localhost:8000/health >/dev/null 2>&1 && echo "✅ OK" || echo "❌ FAILED"
done

# 4. Persistence Check (if enabled)
echo -e "\n[CHECK 4] Persistence & Storage"
STORAGE_USAGE=$(kubectl exec -n mesh-directory mesh-coordinator-0 -- df -h /data | tail -1 | awk '{print $5}')
echo "Storage usage: $STORAGE_USAGE"

if [[ $STORAGE_USAGE > 85% ]]; then
  echo "⚠️  WARNING: Storage usage critical!"
  exit 1
fi

# 5. Metrics Export Check
echo -e "\n[CHECK 5] Metrics Collection"
METRICS=$(kubectl exec -n mesh-directory mesh-coordinator-0 -- curl -s http://localhost:8000/metrics | grep mesh_coordinator_total_entries | head -1)
if [ -z "$METRICS" ]; then
  echo "❌ FAILED: No metrics exported"
  exit 1
else
  echo "✅ Metrics available"
  echo "  Sample: $METRICS"
fi

# 6. Network Connectivity Check (multi-pod)
echo -e "\n[CHECK 6] Inter-Pod Communication"
COORDINATOR_0_IP=$(kubectl get pod -n mesh-directory mesh-coordinator-0 -o jsonpath='{.status.podIP}')
for i in {1..2}; do
  POD="mesh-coordinator-$i"
  echo -n "  $POD → coordinator-0: "
  kubectl exec -n mesh-directory $POD -- ping -c 1 $COORDINATOR_0_IP >/dev/null 2>&1 && echo "✅ OK" || echo "❌ FAILED"
done

echo -e "\n✅ HEALTH CHECK COMPLETE"
```

**Run this**:
```bash
chmod +x health_check.sh
./health_check.sh
```

**Expected Output**:
```
=== MESH DIRECTORY COMPREHENSIVE HEALTH CHECK ===

[CHECK 1] Pod Status
Running: 3/3
Ready: 3/3

[CHECK 2] API Endpoint Health
Ready endpoints: 3

[CHECK 3] Service Connectivity
  mesh-coordinator-0: ✅ OK
  mesh-coordinator-1: ✅ OK
  mesh-coordinator-2: ✅ OK

[CHECK 4] Persistence & Storage
Storage usage: 42%

[CHECK 5] Metrics Collection
✅ Metrics available
  Sample: mesh_coordinator_total_entries{instance="mesh-coordinator-0"} 1234

[CHECK 6] Inter-Pod Communication
  mesh-coordinator-1 → coordinator-0: ✅ OK
  mesh-coordinator-2 → coordinator-0: ✅ OK

✅ HEALTH CHECK COMPLETE
```

---

## Incident Response

### Incident Response Decision Tree

```
┌─ ALERT RECEIVED ─┐
│ (From Prometheus/PagerDuty)
└────────┬─────────┘
         │
         ├─ Is coordinator pod down? ──YES─→ [INCIDENT #1: Pod Crash]
         │
         ├─ Is memory usage > 90%? ──YES─→ [INCIDENT #2: Memory Exhaustion]
         │
         ├─ Is latency p99 > 500ms? ──YES─→ [INCIDENT #3: Performance Degradation]
         │
         ├─ Is zone unhealthy > 5min? ──YES─→ [INCIDENT #4: Zone Failure]
         │
         └─ Is cost anomaly detected? ──YES─→ [INCIDENT #5: Cost Anomaly]
```

---

### INCIDENT #1: Pod Crash / Restart Loop

**Severity**: 🔴 CRITICAL
**Detection**: Pod in `CrashLoopBackOff` or `Error` state
**Impact**: Loss of coordinator capacity, potential service degradation

**Immediate Actions (0-5 minutes)**:

```bash
# 1. Identify which pods are down
kubectl get pods -n mesh-directory -l app=mesh-coordinator
# Look for: CrashLoopBackOff, Error, or Pending

# 2. Get detailed status
kubectl describe pod <POD_NAME> -n mesh-directory
# Check: "Last State", "Reason", "Message"

# 3. Check recent logs
kubectl logs -n mesh-directory <POD_NAME> --tail=50 --timestamps=true
# Look for: Exception stack trace, configuration errors

# 4. Verify enough capacity remains
kubectl top nodes  # Check if nodes have memory
kubectl get pvc -n mesh-directory  # Check if storage is full
```

**Root Cause Analysis (5-15 minutes)**:

| Symptom | Likely Cause | Solution |
|---------|--------------|----------|
| `OOMKilled` in logs | Memory leak or insufficient limit | [See: Memory Exhaustion Incident] |
| `Insufficient memory` | Node overloaded | Scale to additional node, check HPA |
| `PVC not available` | Storage failure | Check `kubectl describe pvc` |
| `Application exception` | Code bug or config error | Check logs, verify environment vars |
| `Init container failed` | Permission or storage setup issue | Check init container logs |

**Recovery Actions**:

**Case A: Memory Issue**
```bash
# Restart pod (if memory settles)
kubectl delete pod <POD_NAME> -n mesh-directory
# Wait for new pod to be created
kubectl wait --for=condition=ready pod/<POD_NAME> -n mesh-directory --timeout=60s

# Or if persistent, increase memory limit
kubectl set resources deployment mesh-coordinator \
  --limits=memory=1Gi,cpu=1000m \
  -n mesh-directory
```

**Case B: Storage Issue**
```bash
# Check storage availability
kubectl exec -n mesh-directory mesh-coordinator-0 -- df -h /data

# If full, delete old data (backup first!)
kubectl exec -n mesh-directory mesh-coordinator-0 -- /bin/bash -c "
  # Backup current data
  cp /data/mesh-directory.db /data/mesh-directory.db.backup
  
  # Clear if appropriate (check with team first!)
  # rm /data/mesh-directory.db
"

# Or expand PVC
kubectl patch pvc mesh-coordinator-pvc -n mesh-directory -p '{"spec":{"resources":{"requests":{"storage":"30Gi"}}}}'
```

**Case C: Code/Config Issue**
```bash
# Verify ConfigMap
kubectl get configmap -n mesh-directory mesh-coordinator-config -o yaml

# Check environment variables
kubectl exec -n mesh-directory mesh-coordinator-0 -- env | grep MESH_

# Verify image version
kubectl get deployment -n mesh-directory mesh-coordinator -o yaml | grep image:
```

**Verification (Post-Recovery)**:
```bash
# 1. Verify pod is running
kubectl wait --for=condition=ready pod -l app=mesh-coordinator -n mesh-directory --timeout=120s

# 2. Run health check
./health_check.sh

# 3. Check no errors in recent logs
kubectl logs -n mesh-directory -l app=mesh-coordinator --since=5m | grep -i error

# 4. Verify metrics flowing
curl http://prometheus:9090/api/v1/query?query=mesh_coordinator_total_entries

# Create incident report
cat > incident_pod_crash_$(date +%s).md << EOF
# Incident Report: Pod Crash
Date: $(date)
Severity: CRITICAL
Root Cause: [FILL IN]
Resolution Time: [FILL IN]
Actions Taken:
- [FILL IN]
EOF
```

---

### INCIDENT #2: Memory Exhaustion

**Severity**: 🟠 HIGH
**Detection**: Memory usage > 90% OR pod approaching `OOMKilled`
**Impact**: Potential pod termination, service disruption

**Immediate Actions (0-5 minutes)**:

```bash
# 1. Verify memory usage
kubectl top pods -n mesh-directory -l app=mesh-coordinator

# 2. Check current limits
kubectl get pods -n mesh-directory mesh-coordinator-0 -o yaml | grep -A 5 resources

# 3. Check memory trend
kubectl logs -n mesh-directory mesh-coordinator-0 --since=1h --timestamps=true | grep -i memory

# 4. Check if persistence is enabled (uses disk)
kubectl exec -n mesh-directory mesh-coordinator-0 -- ls -lh /data/
```

**Root Cause Analysis (5-15 minutes)**:

```python
# Connect to coordinator pod and run diagnostics
kubectl exec -n mesh-directory mesh-coordinator-0 -- python3 << 'EOF'
from core.mesh_directory_coordinator import MeshDirectoryCoordinator
import sys

# Get statistics
coordinator = MeshDirectoryCoordinator()
stats = coordinator.get_stats()

print("=== Memory Diagnostic Report ===")
print(f"Total entries: {stats.get('total_entries', 'N/A')}")
print(f"Entries by capability:")
for cap, count in stats.get('entries_by_capability', {}).items():
    print(f"  {cap}: {count}")

print(f"\nExpired entries (not cleaned): [CHECK IF ANY]")

# Explicitly clean expired entries
if hasattr(coordinator, 'clean_expired'):
    cleaned = coordinator.clean_expired()
    print(f"Cleaned {cleaned} expired entries")

# Check if custom cleanup needed
print("\nMemory-intensive operations:")
print("- Check if any long-running consensus operations")
print("- Check if event log is growing unbounded")
EOF
```

**Recovery Actions**:

**Option A: Cleanup & Continue (Recommended)**
```bash
# 1. Force cleanup of expired entries
kubectl exec -n mesh-directory mesh-coordinator-0 -- python3 << 'EOF'
from core.mesh_directory_coordinator import MeshDirectoryCoordinator
coordinator = MeshDirectoryCoordinator()
cleaned = coordinator.clean_expired()
print(f"Cleaned {cleaned} expired entries")
EOF

# 2. Verify memory dropped
kubectl top pods -n mesh-directory mesh-coordinator-0

# 3. Monitor for next 10 minutes
watch -n 5 'kubectl top pods -n mesh-directory mesh-coordinator-0'
```

**Option B: Pod Restart (If cleanup doesn't help)**
```bash
# Graceful restart
kubectl delete pod mesh-coordinator-0 -n mesh-directory --grace-period=30

# Wait for new pod to start
kubectl wait --for=condition=ready pod/mesh-coordinator-0 -n mesh-directory --timeout=120s

# Verify memory usage is lower
kubectl top pods -n mesh-directory mesh-coordinator-0
```

**Option C: Increase Limits (If persistent issue)**
```bash
# Update resource limits
kubectl set resources deployment mesh-coordinator \
  --limits=memory=1Gi,cpu=1000m \
  --requests=memory=512Mi,cpu=500m \
  -n mesh-directory

# Trigger rollout
kubectl rollout restart deployment/mesh-coordinator -n mesh-directory
```

**Long-term Actions**:

```yaml
# Add aggressive TTL cleanup in ConfigMap
apiVersion: v1
kind: ConfigMap
metadata:
  name: mesh-coordinator-config
  namespace: mesh-directory
data:
  MESH_TTL_SEC: "3600"  # 1 hour (reduce if needed)
  MESH_CLEANUP_INTERVAL_SEC: "300"  # Cleanup every 5 minutes
  MESH_MAX_ENTRIES_IN_MEMORY: "10000"  # Limit entries
```

**Verification**:
```bash
# Monitor memory usage over 24 hours
kubectl logs -n mesh-directory -l app=mesh-coordinator \
  --since=24h \
  --timestamps=true | grep "memory\|entries" | tail -50

# Create incident report
cat > incident_memory_$(date +%s).md << EOF
# Incident Report: Memory Exhaustion
Date: $(date)
Severity: HIGH
Peak Memory Usage: [FILL IN]
Root Cause: [FILL IN - likely: expired entries not cleaned, event log growth, etc.]
Resolution: [Cleanup / Restart / Limit increase]
Actions Taken:
- [FILL IN]
EOF
```

---

### INCIDENT #3: Performance Degradation (High Latency)

**Severity**: 🟡 MEDIUM
**Detection**: Latency p99 > 200ms OR p99.9 > 500ms
**Impact**: Slower capability lookups, potential timeouts in calling services

**Immediate Actions (0-5 minutes)**:

```bash
# 1. Confirm latency elevation
kubectl logs -n mesh-directory -l app=mesh-coordinator --since=5m | grep -i latency

# 2. Check if it's load-related
kubectl top pods -n mesh-directory -l app=mesh-coordinator
kubectl top nodes

# 3. Check for network issues
kubectl exec -n mesh-directory mesh-coordinator-0 -- ping -c 5 mesh-coordinator-1.mesh-coordinator.mesh-directory.svc.cluster.local

# 4. Check if any pod is restarting
kubectl get events -n mesh-directory --sort-by='.lastTimestamp' | tail -20
```

**Root Cause Analysis (5-15 minutes)**:

```python
# Get performance metrics from coordinator
kubectl exec -n mesh-directory mesh-coordinator-0 -- python3 << 'EOF'
from core.mesh_directory_coordinator import MeshDirectoryCoordinator
from collections import defaultdict
import time

coordinator = MeshDirectoryCoordinator()
stats = coordinator.get_stats()

print("=== Performance Diagnostic Report ===")
print(f"Total lookup operations: {stats.get('total_lookups', 'N/A')}")
print(f"Average lookup latency: {stats.get('avg_lookup_latency_ms', 'N/A')}ms")
print(f"p99 lookup latency: {stats.get('p99_lookup_latency_ms', 'N/A')}ms")

print(f"\nPotential bottlenecks:")
print(f"- Total entries: {stats.get('total_entries', 'N/A')}")
print(f"- Consensus event log size: {stats.get('event_log_size', 'N/A')}")
print(f"- Active consensus rounds: {stats.get('active_consensus_rounds', 'N/A')}")

# Check which capability has most lookups
print(f"\nTop capabilities by lookup count:")
for cap, count in sorted(stats.get('lookups_by_capability', {}).items(), key=lambda x: x[1], reverse=True)[:10]:
    print(f"  {cap}: {count} lookups")
EOF
```

**Recovery Actions**:

**Case A: High Load (Too many lookups)**
```bash
# 1. Verify requests are legitimate (check logs for unusual patterns)
kubectl logs -n mesh-directory mesh-coordinator-0 --since=10m | grep "GET /capabilities" | wc -l

# 2. If legitimate load:
#    a) Scale up replicas
kubectl scale deployment mesh-coordinator --replicas=5 -n mesh-directory

#    b) Wait for rollout
kubectl rollout status deployment/mesh-coordinator -n mesh-directory

#    c) Verify latency improved
kubectl logs -n mesh-directory -l app=mesh-coordinator --since=5m | grep latency

# 3) If not legitimate, check for DDoS/malicious requests
#    (Escalate to security team if suspected)
```

**Case B: Consensus Overhead (Many replicas disagreeing)**
```bash
# 1. Check consensus status
kubectl exec -n mesh-directory mesh-coordinator-0 -- python3 << 'EOF'
from core.mesh_consensus import MeshConsensus
consensus = MeshConsensus()
status = consensus.get_consensus_status()
print(f"Replicas in consensus: {status.get('replicas_count')}")
print(f"Events pending consensus: {status.get('pending_events')}")
EOF

# 2. If many pending events, wait for consensus to catch up
sleep 30
kubectl logs -n mesh-directory mesh-coordinator-0 --since=30s | grep "consensus"

# 3. If still high, force consensus reconciliation
kubectl exec -n mesh-directory mesh-coordinator-0 -- python3 << 'EOF'
from core.mesh_consensus import MeshConsensus
consensus = MeshConsensus()
# Trigger gossip protocol forcefully
for peer in consensus.get_peer_replicas():
    consensus.initiate_gossip_with(peer)
print("Gossip protocol triggered")
EOF
```

**Case C: Index Not Optimized (Too many entries)**
```bash
# 1. Check entry distribution
kubectl exec -n mesh-directory mesh-coordinator-0 -- python3 << 'EOF'
from core.mesh_directory_coordinator import MeshDirectoryCoordinator
coordinator = MeshDirectoryCoordinator()
stats = coordinator.get_stats()

print("Entries per capability:")
for cap, count in sorted(stats.get('entries_by_capability', {}).items(), key=lambda x: x[1], reverse=True)[:20]:
    print(f"  {cap}: {count}")

# Check if any capability has outlier count
avg = sum(stats.get('entries_by_capability', {}).values()) / len(stats.get('entries_by_capability', {}))
print(f"\nAverage entries per capability: {avg:.0f}")
EOF

# 2. Consider indexing optimization (contact engineering team)
```

**Verification**:
```bash
# Monitor latency trend over 1 hour
for i in {1..12}; do
  echo "=== Check $i ($(date)) ==="
  kubectl logs -n mesh-directory mesh-coordinator-0 --since=5m | grep latency | tail -1
  sleep 300
done

# Create incident report
cat > incident_latency_$(date +%s).md << EOF
# Incident Report: Performance Degradation
Date: $(date)
Severity: MEDIUM
Peak p99 Latency: [FILL IN]
Root Cause: [Load / Consensus / Index - FILL IN]
Resolution Time: [FILL IN]
Actions Taken:
- [FILL IN]
EOF
```

---

### INCIDENT #4: Zone Failure

**Severity**: 🟠 HIGH
**Detection**: All pods in one zone unreachable for > 2 minutes
**Impact**: Loss of 1/3 capacity, potential failover cascades

**Immediate Actions (0-5 minutes)**:

```bash
# 1. Identify failed zone
kubectl get nodes -L topology.kubernetes.io/zone

# 2. Check which pods are affected
kubectl get pods -n mesh-directory -o wide | grep <FAILED_ZONE>

# 3. Verify network connectivity from other zones
for zone in us-east-1a us-east-1b us-east-1c; do
  echo "Zone: $zone"
  kubectl get pods -n mesh-directory -o wide | grep $zone
done

# 4. Check if coordinator can reach replicas in failed zone
kubectl exec -n mesh-directory mesh-coordinator-1 -- \
  curl -s http://mesh-coordinator-0.mesh-coordinator.mesh-directory.svc.cluster.local:8000/health
```

**Root Cause Analysis (5-10 minutes)**:

```bash
# 1. Check if zone is truly down
aws ec2 describe-availability-zones --zone-names <FAILED_ZONE> 2>/dev/null | jq '.AvailabilityZones[0].State'

# 2. Check node status
kubectl describe node <NODE_IN_FAILED_ZONE> | grep -E "Status|Conditions" -A 10

# 3. Check networking
kubectl get networkpolicies -n mesh-directory
kubectl get ingress -n mesh-directory

# 4. Check if it's a temporary network partition (might heal itself)
watch -n 5 'kubectl get pods -n mesh-directory -l app=mesh-coordinator -o wide'
```

**Recovery Actions**:

**Case A: Zone is truly down (Infrastructure issue)**
```bash
# 1. Notify infrastructure team - they need to handle node recovery
echo "Zone $FAILED_ZONE is down - escalate to infrastructure team"

# 2. Meanwhile, verify remaining replicas can handle traffic
kubectl get pods -n mesh-directory -o wide | grep -v <FAILED_ZONE>
# Should see 2+ replicas running in other zones

# 3. Scale up in other zones if needed
kubectl scale deployment mesh-coordinator --replicas=4 -n mesh-directory
# This will create replacement pods in healthy zones
```

**Case B: Temporary network partition (Will heal itself)**
```bash
# 1. Wait up to 5 minutes for network to heal
echo "Waiting for network to heal... (max 5 minutes)"
for i in {1..12}; do
  POD_STATUS=$(kubectl get pods -n mesh-directory mesh-coordinator-0 -o jsonpath='{.status.phase}')
  if [ "$POD_STATUS" = "Running" ]; then
    echo "Pod recovered!"
    break
  fi
  echo "Waiting... ($((i*25))s elapsed)"
  sleep 25
done

# 2. Verify consensus converges after partition heals
kubectl logs -n mesh-directory mesh-coordinator-0 --since=5m | grep consensus
```

**Case C: Pod evicted from failed zone (Kubernetes will restart)**
```bash
# Kubernetes should automatically:
# 1. Mark node as NotReady
# 2. Evict pods from node (after grace period)
# 3. Create replacement pods in other zones

# Monitor status
watch -n 2 'kubectl get pods -n mesh-directory -l app=mesh-coordinator -o wide'

# If pods don't restart, check:
kubectl describe statefulset mesh-coordinator -n mesh-directory
kubectl get events -n mesh-directory --sort-by='.lastTimestamp' | tail -20
```

**Verification**:
```bash
# 1. Verify all remaining pods are healthy
./health_check.sh

# 2. Verify no data loss (check entry count is same)
kubectl exec -n mesh-directory mesh-coordinator-0 -- python3 << 'EOF'
from core.mesh_directory_coordinator import MeshDirectoryCoordinator
coordinator = MeshDirectoryCoordinator()
stats = coordinator.get_stats()
print(f"Total entries after zone failure: {stats.get('total_entries')}")
EOF

# 3. Verify traffic flowing through remaining replicas
kubectl logs -n mesh-directory -l app=mesh-coordinator --since=5m | grep "request" | wc -l

# Create incident report
cat > incident_zone_failure_$(date +%s).md << EOF
# Incident Report: Zone Failure
Date: $(date)
Severity: HIGH
Failed Zone: [FILL IN]
Root Cause: [Infrastructure / Network / Other - FILL IN]
Resolution Time: [FILL IN]
Data Loss: [YES/NO - FILL IN]
Actions Taken:
- [FILL IN]
EOF
```

---

### INCIDENT #5: Cost Anomaly Detection

**Severity**: 🟡 MEDIUM
**Detection**: Cost anomaly alert OR manual review of cost tracking
**Impact**: Potential cost overruns if not addressed

**Immediate Actions (0-5 minutes)**:

```bash
# 1. Verify anomaly is real (not false positive)
kubectl exec -n mesh-directory mesh-coordinator-0 -- python3 << 'EOF'
from core.mesh_cost_analytics import MeshCostAnalytics
from datetime import datetime, timedelta, timezone

engine = MeshCostAnalytics()

# Get anomalies from last hour
end_time = datetime.now(timezone.utc)
start_time = end_time - timedelta(hours=1)

anomalies = engine.detect_cost_anomalies(
    start_time=start_time,
    end_time=end_time,
)

print("=== Cost Anomalies (Last Hour) ===")
for provider_id, anomaly in anomalies.items():
    print(f"\n{provider_id}:")
    print(f"  Actual cost: ${anomaly.get('actual_cost'):.2f}")
    print(f"  Expected cost: ${anomaly.get('expected_cost'):.2f}")
    print(f"  Deviation: {anomaly.get('deviation_pct'):.1f}%")
    print(f"  Severity: {anomaly.get('severity')}")  # Low/Medium/High
EOF

# 2. Check if it's due to increased usage (legitimate)
kubectl logs -n mesh-directory -l app=mesh-coordinator --since=1h | grep "advertisement\|lookup" | wc -l

# 3. Check if it's due to cheaper/expensive provider selection
kubectl exec -n mesh-directory mesh-coordinator-0 -- python3 << 'EOF'
from core.mesh_cost_analytics import MeshCostAnalytics
engine = MeshCostAnalytics()
stats = engine.get_stats()
print("Provider selection by cost range:")
for cost_range, count in stats.get('selections_by_cost_range', {}).items():
    print(f"  {cost_range}: {count} selections")
EOF
```

**Root Cause Analysis (5-15 minutes)**:

| Scenario | Likely Cause | Action |
|----------|--------------|--------|
| One provider suddenly expensive | Price changed / feature used more | Switch to different provider |
| All providers expensive | Increased load, legitimate growth | Accept higher cost or optimize |
| Model says cheap, actually expensive | ML model outdated | Re-train model with recent data |
| Intermittent spikes | Batch jobs, traffic spikes | Investigate traffic patterns |

**Recovery Actions**:

**Case A: Legitimate Cost Increase (Higher load)**
```bash
# 1. Document the increase
kubectl exec -n mesh-directory mesh-coordinator-0 -- python3 << 'EOF'
from core.mesh_directory_coordinator import MeshDirectoryCoordinator
import datetime

coordinator = MeshDirectoryCoordinator()
stats = coordinator.get_stats()

print("=== Load Analysis ===")
print(f"Date: {datetime.datetime.now()}")
print(f"Total lookups: {stats.get('total_lookups')}")
print(f"Total advertisements: {stats.get('total_advertisements')}")
print(f"Unique providers: {stats.get('unique_providers')}")

# Calculate cost per lookup
total_cost = stats.get('total_cost', 0)
cost_per_lookup = total_cost / stats.get('total_lookups', 1)
print(f"Cost per lookup: ${cost_per_lookup:.6f}")
EOF

# 2. Investigate if there's optimization opportunity
#    (Contact data science team to re-train model)

# 3. Update budget projections
cat > cost_analysis_$(date +%Y%m%d).md << EOF
# Cost Analysis Report
Date: $(date)
Peak Hourly Cost: [FILL IN]
Root Cause: [FILL IN - legitimate load growth]
Trend: [FILL IN - increasing/stable/decreasing]
Recommendation: [FILL IN]
EOF
```

**Case B: Provider Price Change (Unexpected)**
```bash
# 1. Identify affected provider
EXPENSIVE_PROVIDER="provider-xyz"

# 2. Check cost history
kubectl exec -n mesh-directory mesh-coordinator-0 -- python3 << EOF
from core.mesh_cost_analytics import MeshCostAnalytics
engine = MeshCostAnalytics()

costs = engine.get_provider_cost_history("$EXPENSIVE_PROVIDER", hours=24)
for timestamp, cost_info in sorted(costs.items()):
    print(f"{timestamp}: \${cost_info['cost']:.4f}/unit")
EOF

# 3. Option: Temporarily stop using this provider
kubectl exec -n mesh-directory mesh-coordinator-0 -- python3 << 'EOF'
# Add to exclusion list (contact engineering team for permanent fix)
# coordinator.exclude_provider("provider-xyz")
print("Provider excluded from recommendations")
EOF

# 4. Wait for model retraining
echo "Waiting for ML model retraining (typically < 1 hour)..."
```

**Case C: ML Model Accuracy Issue (Recommending wrong providers)**
```bash
# 1. Evaluate model accuracy
kubectl exec -n mesh-directory mesh-coordinator-0 -- python3 << 'EOF'
from core.mesh_cost_analytics import MeshCostAnalytics
engine = MeshCostAnalytics()

accuracy = engine.get_model_accuracy()
print(f"Model accuracy: {accuracy.get('accuracy_pct'):.1f}%")
print(f"Predictions evaluated: {accuracy.get('prediction_count')}")
print(f"Mispredictions: {accuracy.get('misprediction_count')}")

# Show which providers are mispredicted
print("\nMost mispredicted providers:")
for provider, count in accuracy.get('mispredictions_by_provider', {}).items():
    print(f"  {provider}: {count} errors")
EOF

# 2. Trigger model retraining
kubectl exec -n mesh-directory mesh-coordinator-0 -- python3 << 'EOF'
from core.mesh_cost_analytics import MeshCostAnalytics
engine = MeshCostAnalytics()

# Force retraining with recent data
engine.retrain_ml_model()
print("Model retraining triggered")
EOF

# 3. Wait for retraining to complete
echo "Retraining in progress... (monitoring for 30 minutes)"
for i in {1..6}; do
  sleep 300
  kubectl logs -n mesh-directory mesh-coordinator-0 --since=5m | grep -i "retraining\|model" || true
done
```

**Verification**:
```bash
# Monitor cost over next 24 hours
for hour in {1..24}; do
  echo "Hour $hour: $(date)"
  kubectl exec -n mesh-directory mesh-coordinator-0 -- python3 << 'EOF'
from core.mesh_cost_analytics import MeshCostAnalytics
engine = MeshCostAnalytics()
stats = engine.get_stats()
print(f"  Current cost: \${stats.get('total_cost'):.2f}")
EOF
  sleep 3600
done

# Create incident report
cat > incident_cost_anomaly_$(date +%s).md << EOF
# Incident Report: Cost Anomaly
Date: $(date)
Severity: MEDIUM
Anomaly Type: [Price change / Load increase / Model error - FILL IN]
Peak Cost Spike: [FILL IN]
Root Cause: [FILL IN]
Resolution Time: [FILL IN]
Actions Taken:
- [FILL IN]
EOF
```

---

## Troubleshooting Guide

### Pod Won't Start

**Symptoms**: Pod stuck in `Pending`, `CrashLoopBackOff`, or `ImagePullBackOff`

```bash
# Step 1: Get detailed status
kubectl describe pod <POD_NAME> -n mesh-directory

# Step 2: Check specific status based on phase:

# If Pending:
kubectl get pvc -n mesh-directory  # Check if PVC available
kubectl get nodes  # Check node capacity (allocatable memory/CPU)

# If CrashLoopBackOff:
kubectl logs <POD_NAME> -n mesh-directory --tail=100 --timestamps=true
# Look for: exception, permission denied, file not found

# If ImagePullBackOff:
kubectl describe pod <POD_NAME> -n mesh-directory | grep -A 5 "Image"
docker pull <IMAGE_URL>  # Verify image is accessible

# Step 3: Fix based on root cause
# [See appropriate incident section above]
```

### Connection Refused Errors

**Symptoms**: "Connection refused" when trying to reach coordinator

```bash
# Step 1: Verify service is accessible
kubectl get svc -n mesh-directory
kubectl get endpoints -n mesh-directory

# Step 2: Check if pod is listening on expected port
kubectl exec -n mesh-directory mesh-coordinator-0 -- netstat -tulpn | grep 8000
# Expected output: Something listening on 0.0.0.0:8000

# Step 3: Test connectivity
# From client pod:
kubectl exec -it <CLIENT_POD> -- curl http://mesh-coordinator.mesh-directory.svc.cluster.local:8000/health

# Step 4: If still failing, check pod logs
kubectl logs -n mesh-directory mesh-coordinator-0 --tail=50 | grep -E "error|failed|exception"
```

### High Memory Growth

**Symptoms**: Memory usage steadily increasing over time

```bash
# Step 1: Monitor memory trend
for i in {1..12}; do
  echo "=== $(date) ==="
  kubectl top pods -n mesh-directory mesh-coordinator-0
  sleep 300  # Every 5 minutes
done

# Step 2: Check for memory leak
kubectl exec -n mesh-directory mesh-coordinator-0 -- python3 << 'EOF'
import sys
import tracemalloc

tracemalloc.start()

from core.mesh_directory_coordinator import MeshDirectoryCoordinator
coordinator = MeshDirectoryCoordinator()

# Run lookups
for i in range(1000):
    coordinator.lookup_providers("test-capability")

current, peak = tracemalloc.get_traced_memory()
print(f"Current memory: {current / 1024 / 1024:.1f} MB")
print(f"Peak memory: {peak / 1024 / 1024:.1f} MB")

# Check object count
import gc
gc.collect()
objects = gc.get_objects()
print(f"Total objects: {len(objects)}")
EOF

# Step 3: Escalate to engineering team if confirmed leak
```

### Storage Issues

**Symptoms**: PVC errors, database corruption

```bash
# Step 1: Check PVC status
kubectl get pvc -n mesh-directory
kubectl describe pvc mesh-coordinator-pvc -n mesh-directory

# Step 2: Check storage usage
kubectl exec -n mesh-directory mesh-coordinator-0 -- df -h /data

# Step 3: If corrupted, restore from backup
kubectl exec -n mesh-directory mesh-coordinator-0 -- sqlite3 /data/mesh-directory.db "PRAGMA integrity_check;" | head -1

# If "corruption detected":
# 1. Backup corrupted file
kubectl exec -n mesh-directory mesh-coordinator-0 -- \
  cp /data/mesh-directory.db /data/mesh-directory.db.corrupted

# 2. Restore from backup if available
kubectl exec -n mesh-directory mesh-coordinator-0 -- \
  cp /data/backups/mesh-directory.db.latest /data/mesh-directory.db

# 3. Restart pod
kubectl delete pod mesh-coordinator-0 -n mesh-directory
```

---

## Escalation Matrix

| Issue | Severity | First Contact | Escalation (if unresolved in 15 min) |
|-------|----------|---------------|-------------------------------------|
| High memory | HIGH | On-call SRE | Backend engineer |
| Pod crash | CRITICAL | On-call SRE | Engineering team lead |
| Zone failure | HIGH | On-call SRE | Infrastructure team |
| High latency | MEDIUM | On-call SRE | Backend engineer |
| Cost anomaly | MEDIUM | Data engineer | ML/Data science team |
| Storage full | HIGH | On-call SRE | Infrastructure/DBA |
| Data corruption | CRITICAL | On-call SRE | Database specialist + backup team |
| Performance issue | MEDIUM | On-call SRE | Performance engineer |

**On-Call Contacts**:
- Primary: [TBD - fill in with actual contact]
- Secondary: [TBD]
- Manager: [TBD]

**Escalation Channels**:
- Slack: #mesh-critical-incidents
- PagerDuty: [URL]
- War Room: [Bridge URL]

---

## Common Issues & Solutions

### Issue: "No providers found for capability"

**Cause**: No providers have advertised this capability
**Solution**:
```bash
# 1. Check if any providers exist
kubectl exec -n mesh-directory mesh-coordinator-0 -- python3 << 'EOF'
from core.mesh_directory_coordinator import MeshDirectoryCoordinator
coordinator = MeshDirectoryCoordinator()
providers = coordinator.lookup_providers("your-capability")
print(f"Providers: {providers}")
EOF

# 2. If empty, ensure providers are advertising
#    (Check provider application logs)

# 3. Check TTL hasn't expired
kubectl exec -n mesh-directory mesh-coordinator-0 -- python3 << 'EOF'
from core.mesh_directory_coordinator import MeshDirectoryCoordinator
from datetime import datetime, timezone
coordinator = MeshDirectoryCoordinator()
stats = coordinator.get_stats()
print(f"Entries: {stats.get('total_entries')}")
# If 0, all entries expired
EOF
```

### Issue: "Consensus timeout"

**Cause**: Multi-coordinator consensus taking too long
**Solution**:
```bash
# 1. Check if other coordinators are reachable
for i in {0..2}; do
  POD="mesh-coordinator-$i"
  echo "Pod $POD status:"
  kubectl exec -n mesh-directory mesh-coordinator-0 -- \
    curl -s http://$POD.mesh-coordinator.mesh-directory.svc.cluster.local:8000/health || echo "UNREACHABLE"
done

# 2. Increase consensus timeout if legitimate slow network
kubectl set env deployment/mesh-coordinator \
  -n mesh-directory \
  CONSENSUS_TIMEOUT_SEC=30

# 3. Check if one replica is slow
kubectl top pods -n mesh-directory -l app=mesh-coordinator
```

### Issue: "Invalid capability ID"

**Cause**: Malformed capability ID in request
**Solution**:
```bash
# Valid capability IDs:
# - Alphanumeric + hyphens/underscores: "my-capability_v1"
# - Max 256 characters
# - No special characters or spaces

# Examples:
# ✅ Valid: "payment-service", "user-mgmt_v2", "auth-oauth2"
# ❌ Invalid: "payment@service", "user mgmt", "!!!service"

# Check request format
curl -X POST http://mesh-coordinator:8000/capabilities \
  -H "Content-Type: application/json" \
  -d '{
    "capabilityId": "valid-id",  # Must match pattern
    "provider": {...}
  }'
```

---

## Backup & Disaster Recovery

### Backup Strategy

**Daily Automatic Backups**:
```bash
# This runs daily at 2 AM UTC
kubectl create cronjob mesh-daily-backup \
  --image=python:3.13 \
  --schedule="0 2 * * *" \
  -n mesh-directory \
  -- /bin/bash -c "
    # Backup database
    cp /data/mesh-directory.db /data/backups/mesh-directory.db.\$(date +%Y%m%d)
    
    # Keep last 7 days
    find /data/backups -name 'mesh-directory.db.*' -mtime +7 -delete
    
    # Backup to S3 (if configured)
    aws s3 cp /data/backups/mesh-directory.db.\$(date +%Y%m%d) \
      s3://mesh-backups/coordinator/
  "
```

### Recovery Procedure

**Step 1: Identify backup point**
```bash
# List available backups
kubectl exec -n mesh-directory mesh-coordinator-0 -- \
  ls -lth /data/backups/ | head -10

# Or check S3
aws s3 ls s3://mesh-backups/coordinator/ --recursive
```

**Step 2: Restore from backup**
```bash
# Stop accepting writes
kubectl scale deployment mesh-coordinator --replicas=0 -n mesh-directory

# Restore database
kubectl exec -n mesh-directory mesh-coordinator-0 -- \
  cp /data/backups/mesh-directory.db.20260327 /data/mesh-directory.db

# Restart
kubectl scale deployment mesh-coordinator --replicas=3 -n mesh-directory

# Verify
./health_check.sh
```

**Step 3: Verify data integrity**
```bash
kubectl exec -n mesh-directory mesh-coordinator-0 -- \
  sqlite3 /data/mesh-directory.db "PRAGMA integrity_check;" | head -1
# Expected: "ok"

# Check entry count matches backup
kubectl exec -n mesh-directory mesh-coordinator-0 -- python3 << 'EOF'
from core.mesh_directory_coordinator import MeshDirectoryCoordinator
coordinator = MeshDirectoryCoordinator()
stats = coordinator.get_stats()
print(f"Restored entries: {stats.get('total_entries')}")
EOF
```

---

## Maintenance Windows

### Planned Maintenance Schedule

**When**: Sundays 6:00-8:00 PM UTC (during low-traffic window)
**Owner**: DevOps team
**Notification**: Sent 48 hours in advance

### Maintenance Tasks

```bash
#!/bin/bash
# maintenance_window.sh

echo "=== MESH DIRECTORY MAINTENANCE WINDOW ==="
echo "Start time: $(date)"

# 1. Backup before any changes
echo "[1/5] Creating backup..."
kubectl exec -n mesh-directory mesh-coordinator-0 -- \
  cp /data/mesh-directory.db /data/backups/pre-maintenance-$(date +%Y%m%d-%H%M%S).db

# 2. Update coordinator image (if needed)
echo "[2/5] Updating image..."
kubectl set image deployment/mesh-coordinator \
  mesh-coordinator=mesh-coordinator:v1.0.1 \
  -n mesh-directory

# 3. Wait for rollout
echo "[3/5] Waiting for rollout..."
kubectl rollout status deployment/mesh-coordinator -n mesh-directory --timeout=5m

# 4. Run health checks
echo "[4/5] Running health checks..."
./health_check.sh

# 5. Cleanup old logs/backups
echo "[5/5] Cleanup..."
kubectl exec -n mesh-directory mesh-coordinator-0 -- /bin/bash -c "
  find /var/log/mesh-coordinator -name '*.log' -mtime +30 -delete
  find /data/backups -mtime +7 -delete
"

echo "End time: $(date)"
echo "✅ MAINTENANCE COMPLETE"
```

**Rollback procedure** (if something goes wrong):
```bash
kubectl rollout undo deployment/mesh-coordinator -n mesh-directory
kubectl rollout status deployment/mesh-coordinator -n mesh-directory --timeout=5m
./health_check.sh
```

---

## Appendix: Quick Reference

### Critical Commands

```bash
# Check pod status
kubectl get pods -n mesh-directory -l app=mesh-coordinator

# Get logs (last 100 lines)
kubectl logs -n mesh-directory mesh-coordinator-0 -f --tail=100

# Check resource usage
kubectl top pods -n mesh-directory -l app=mesh-coordinator

# SSH into pod
kubectl exec -it -n mesh-directory mesh-coordinator-0 -- /bin/bash

# Run health check
./health_check.sh

# Scale replicas
kubectl scale deployment mesh-coordinator --replicas=5 -n mesh-directory

# Restart pod
kubectl delete pod mesh-coordinator-0 -n mesh-directory
```

### Emergency Contacts

```
On-Call SRE: [TBD]
Backend Lead: [TBD]
Infrastructure Team: [TBD]
Data Science Team: [TBD]

Slack: #mesh-alerts, #mesh-critical-incidents
PagerDuty: [URL]
Status Page: [URL]
```

---

**Document Version**: 1.0
**Last Updated**: 2026-03-27
**Next Review**: 2026-04-10
**Status**: Ready for Production Use

