# PRODUCTION DEPLOYMENT GUIDE - Mesh Directory v1.0.0

## Pre-Deployment (Day 1)

### 1. Infrastructure Setup

```bash
# 1.1 Verify cluster access
kubectl cluster-info
kubectl get nodes
# Verify: At least 3 nodes, Kubernetes 1.20+

# 1.2 Create namespace
kubectl create namespace mesh-directory

# 1.3 Create persistent storage (AWS example)
aws ec2 create-volume \
  --availability-zone us-east-1a \
  --size 20 \
  --volume-type gp3 \
  --encrypted

# 1.4 Verify storage is available
kubectl get storageclasses
```

### 2. Pre-Flight Checks

```bash
# 2.1 Verify resource availability
kubectl describe nodes | grep -A 5 "Allocatable"
# Ensure: >2 vCPU, >1Gi memory available

# 2.2 Verify networking
kubectl get svc -A  # Verify CNI working
ping <node-ip>      # Verify node connectivity

# 2.3 Verify monitoring (if Prometheus installed)
kubectl get pod -n prometheus
# If missing, install: helm install prometheus prometheus-community/prometheus
```

### 3. Prepare Application Code

```bash
# 3.1 Copy application files to cluster ConfigMap
kubectl create configmap mesh-app-code \
  --from-literal=READY=1 \
  -n mesh-directory

# 3.2 Or mount code via volume
# In production, mount /app from git/artifact repository
```

---

## Deployment (Day 2)

### Step 1: Deploy Resources

```bash
# 1.1 Apply Kubernetes manifests
kubectl apply -f k8s/production-mesh-coordinator.yaml

# 1.2 Verify deployment
kubectl get all -n mesh-directory
kubectl get pvc -n mesh-directory
kubectl describe pvc mesh-coordinator-pvc -n mesh-directory

# 1.3 Watch rollout
kubectl rollout status statefulset/mesh-coordinator -n mesh-directory
# Expected: 3/3 replicas ready within 60 seconds
```

### Step 2: Verify Cluster Health

```bash
# 2.1 Check pod status
kubectl get pods -n mesh-directory -o wide
# Expected output:
#   mesh-coordinator-0    1/1  Running
#   mesh-coordinator-1    1/1  Running
#   mesh-coordinator-2    1/1  Running

# 2.2 Check logs
kubectl logs -f statefulset/mesh-coordinator -n mesh-directory --all-containers=true --tail=100

# 2.3 Verify probes
kubectl describe pod mesh-coordinator-0 -n mesh-directory | grep -A 5 "Probe"

# 2.4 Test connectivity
kubectl port-forward -n mesh-directory mesh-coordinator-0 50051:50051 &
# From another terminal: nc -zv localhost 50051
```

### Step 3: Verify Data Persistence

```bash
# 3.1 Check PVC mounting
kubectl exec -it mesh-coordinator-0 -n mesh-directory -- ls -lah /var/lib/mesh/

# 3.2 Verify database file created
kubectl exec -it mesh-coordinator-0 -n mesh-directory -- \
  sqlite3 /var/lib/mesh/mesh_directory.db "SELECT name FROM sqlite_master WHERE type='table';"
# Expected: advertisements table present

# 3.3 Test write persistence
kubectl exec -it mesh-coordinator-0 -n mesh-directory -- python -c "
import sys
sys.path.insert(0, '/app')
from core.mesh_directory_coordinator import MeshDirectoryCoordinator
from datetime import datetime, timezone
c = MeshDirectoryCoordinator()
c.ingest_advertisement({
    'capabilityId': 'test-persistence',
    'provider': {'hiveId': 'h1', 'instanceId': 'i1', 'componentId': 'c1'},
    'emittedUtc': datetime.now(timezone.utc).isoformat(),
    'ttlSec': 3600,
    'transports': [],
})
providers = c.get_providers('test-persistence')
print(f'✅ Persistence test: {len(providers)} providers found')
"
```

---

## Post-Deployment (Day 3)

### Step 1: Monitoring Setup

```bash
# 1.1 Deploy Prometheus scrape config
cat <<EOF | kubectl apply -f -
apiVersion: v1
kind: ConfigMap
metadata:
  name: prometheus-mesh-config
  namespace: prometheus
data:
  mesh-coordinator.yml: |
    global:
      scrape_interval: 30s
    scrape_configs:
    - job_name: 'mesh-coordinator'
      kubernetes_sd_configs:
      - role: pod
        namespaces:
          names:
          - mesh-directory
      relabel_configs:
      - source_labels: [__meta_kubernetes_pod_label_app]
        action: keep
        regex: mesh-coordinator
      - source_labels: [__meta_kubernetes_pod_container_port_number]
        action: keep
        regex: "9090"
EOF

# 1.2 Verify metrics collection
kubectl port-forward -n prometheus svc/prometheus 9090:9090 &
# Visit: http://localhost:9090/targets
# Verify: mesh-coordinator endpoints UP
```

### Step 2: Alerting Setup

```bash
# 2.1 Create AlertManager rules
cat <<EOF | kubectl apply -f -
apiVersion: v1
kind: ConfigMap
metadata:
  name: mesh-coordinator-alerts
  namespace: mesh-directory
data:
  mesh-alerts.yml: |
    groups:
    - name: mesh-coordinator
      interval: 30s
      rules:
      - alert: MeshCoordinatorHighMemory
        expr: container_memory_usage_bytes{pod=~"mesh-coordinator.*"} > 500000000
        for: 5m
        annotations:
          summary: "Mesh Coordinator memory > 500Mi"
      
      - alert: MeshCoordinatorHighLatency
        expr: histogram_quantile(0.99, rate(mesh_query_latency_ms[5m])) > 200
        for: 3m
        annotations:
          summary: "Mesh Coordinator p99 latency > 200ms"
      
      - alert: MeshCoordinatorPodDown
        expr: up{job="mesh-coordinator"} == 0
        for: 1m
        annotations:
          summary: "Mesh Coordinator pod down"
EOF

# 2.2 Configure Alertmanager webhook (Slack/PagerDuty/etc)
# Update AlertManager config to route mesh-coordinator alerts
```

### Step 3: Load Testing

```bash
# 3.1 Deploy load test pod
kubectl run mesh-load-test \
  --image=python:3.13-slim \
  -n mesh-directory \
  -- sleep 3600

# 3.2 Run load test (100 concurrent publishers)
kubectl exec -it mesh-load-test -n mesh-directory -- python -c "
import sys
sys.path.insert(0, '/app')
import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from core.mesh_directory_coordinator import MeshDirectoryCoordinator

coordinator = MeshDirectoryCoordinator()
executor = ThreadPoolExecutor(max_workers=100)

def publish_ad(i):
    coordinator.ingest_advertisement({
        'capabilityId': f'load-test-{i % 10}',
        'provider': {
            'hiveId': 'h1',
            'instanceId': f'i{i}',
            'componentId': 'load',
        },
        'emittedUtc': datetime.now(timezone.utc).isoformat(),
        'ttlSec': 3600,
        'transports': [],
    })
    return i

results = list(executor.map(publish_ad, range(1000)))
print(f'✅ Load test complete: {len(results)} advertisements published')

stats = coordinator.get_stats()
print(f'   Total entries: {stats[\"total_entries\"]}')
print(f'   Unique capabilities: {stats[\"unique_capabilities\"]}')
"

# 3.3 Cleanup
kubectl delete pod mesh-load-test -n mesh-directory
```

---

## Failover Testing (Day 4)

### Test 1: Single Pod Failure

```bash
# 1.1 Kill pod 1
kubectl delete pod mesh-coordinator-1 -n mesh-directory

# 1.2 Verify recovery
kubectl get pods -n mesh-directory -w
# Expected: Pod restarts within <60 seconds

# 1.3 Verify data integrity
kubectl exec -it mesh-coordinator-0 -n mesh-directory -- python -c "
import sys
sys.path.insert(0, '/app')
from core.mesh_directory_coordinator import MeshDirectoryCoordinator
c = MeshDirectoryCoordinator()
stats = c.get_stats()
print(f'✅ Data intact: {stats[\"total_entries\"]} entries present')
"

# 1.4 Verify service availability
kubectl get svc -n mesh-directory
# Service should still be UP with 2 healthy endpoints
```

### Test 2: Network Partition

```bash
# 2.1 Simulate partition (isolate pod 2)
kubectl exec mesh-coordinator-2 -n mesh-directory -- \
  iptables -I OUTPUT 1 -d <pod1-ip> -j DROP

# 2.2 Verify consensus reconciliation
sleep 30

# 2.3 Restore connectivity
kubectl exec mesh-coordinator-2 -n mesh-directory -- \
  iptables -D OUTPUT 1

# 2.4 Verify convergence
kubectl logs mesh-coordinator-2 -n mesh-directory | grep "reconcil"
# Expected: Reconciliation messages
```

### Test 3: Zone Failure

```bash
# 3.1 Cordon entire node (simulate zone down)
kubectl cordon <node-name>

# 3.2 Pods will be rescheduled
kubectl get pods -n mesh-directory -o wide

# 3.3 Verify new pods starting up
kubectl describe pvc mesh-coordinator-pvc-<pod-name> -n mesh-directory
# Should attach to new node

# 3.4 Restore node
kubectl uncordon <node-name>
```

---

## Go-Live (Day 5)

### Pre-Go-Live Checklist

```bash
# ✅ All tests passing
kubectl get pods -n mesh-directory
# All 3/3 RUNNING

# ✅ Monitoring active
curl http://prometheus:9090/api/v1/targets | grep "mesh-coordinator"
# All "Up" status

# ✅ Alerting configured
curl http://alertmanager:9093/api/v1/alerts | head
# Should show mesh-coordinator alerting rules

# ✅ Documentation updated
ls docs/operational_runbooks/

# ✅ On-call team trained
# On-call engineer shadowed for 24h+

# ✅ Rollback procedure tested
# Performed rollback from backup (Day 4)
```

### Go-Live Procedure

```bash
# 1. Pre-go-live hold
echo "⚠️  HOLD: Ready to go live?"
echo "   - Monitoring: UP"
echo "   - Alerting: CONFIGURED"
echo "   - Team: TRAINED"
echo "   - Rollback: TESTED"
read -p "Press ENTER to continue..."

# 2. Enable traffic
kubectl patch service mesh-coordinator-lb -n mesh-directory -p '{"spec":{"type":"LoadBalancer"}}'

# 3. Health check
for i in {1..10}; do
  curl -s http://mesh-coordinator-lb:8000/health || echo "Waiting..."
  sleep 5
done

# 4. Start business hours monitoring
# War room open, on-call team at desks, monitoring active

echo "✅ GO-LIVE COMPLETE"
echo "   Service: mesh-coordinator-lb"
echo "   Namespace: mesh-directory"
echo "   Replicas: 3/3"
echo "   Status: PRODUCTION"
```

---

## Daily Operations

### Morning Standup Checks (5 minutes)

```bash
#!/bin/bash
# daily_standup.sh

echo "=== MESH COORDINATOR - DAILY STANDUP ==="
echo ""

echo "1. Pod Status"
kubectl get pods -n mesh-directory -o wide
echo ""

echo "2. Recent Errors"
kubectl logs -n mesh-directory -l app=mesh-coordinator --tail=50 | grep -i "error" | head -10
echo ""

echo "3. Resource Usage"
kubectl top pods -n mesh-directory
echo ""

echo "4. PVC Status"
kubectl get pvc -n mesh-directory
echo ""

echo "5. Last Successful Backup"
ls -la /backups/mesh-coordinator/latest
echo ""

echo "=== END STANDUP ==="
```

### Hourly Health Checks (automated)

```bash
#!/bin/bash
# health_check.sh - Run via CronJob every hour

NAMESPACE="mesh-directory"
THRESHOLD_MEMORY=400  # Mi
THRESHOLD_LATENCY=200 # ms

# Check memory
MEMORY=$(kubectl top pods -n $NAMESPACE -l app=mesh-coordinator --no-headers | awk '{sum+=$2} END {print sum}')
if [ $MEMORY -gt $THRESHOLD_MEMORY ]; then
  echo "ALERT: Memory usage $MEMORY Mi exceeds threshold"
  # Trigger alert
fi

# Check pod count
POD_COUNT=$(kubectl get pods -n $NAMESPACE -l app=mesh-coordinator --field-selector=status.phase=Running --no-headers | wc -l)
if [ $POD_COUNT -lt 2 ]; then
  echo "ALERT: Only $POD_COUNT pods running (expected 3)"
  # Trigger alert
fi

# Check latency (from Prometheus)
LATENCY=$(curl -s 'http://prometheus:9090/api/v1/query?query=histogram_quantile(0.99,mesh_query_latency_ms)' | jq -r '.data.result[0].value[1]')
if [ $(echo "$LATENCY > $THRESHOLD_LATENCY" | bc) -eq 1 ]; then
  echo "ALERT: p99 latency $LATENCY ms exceeds threshold"
  # Trigger alert
fi

echo "✅ Health check complete: $(date)"
```

### Weekly Maintenance

```bash
# 1. Backup database
kubectl exec mesh-coordinator-0 -n mesh-directory -- \
  sqlite3 /var/lib/mesh/mesh_directory.db ".backup /backups/mesh-coordinator-$(date +%Y%m%d).db"

# 2. Cleanup expired entries
kubectl exec mesh-coordinator-0 -n mesh-directory -- python -c "
import sys
sys.path.insert(0, '/app')
from core.mesh_directory_coordinator import MeshDirectoryCoordinator
c = MeshDirectoryCoordinator()
expired = c.clean_expired()
print(f'✅ Cleaned {expired} expired entries')
"

# 3. Review logs for anomalies
kubectl logs -n mesh-directory -l app=mesh-coordinator --tail=10000 | \
  grep -i "error\|warning\|anomaly" | sort | uniq -c | sort -rn

# 4. Verify backup integrity
sqlite3 /backups/mesh-coordinator-latest.db "SELECT COUNT(*) FROM advertisements;" 

echo "✅ Weekly maintenance complete"
```

---

## Incident Response

### Issue: High Memory Usage

```bash
# 1. Identify problem pod
kubectl top pods -n mesh-directory -l app=mesh-coordinator | sort -k3 -rn

# 2. Check for memory leak
kubectl logs <pod-name> -n mesh-directory | grep -i "allocat\|memory"

# 3. Trigger cleanup
kubectl exec <pod-name> -n mesh-directory -- python -c "
import sys
sys.path.insert(0, '/app')
from core.mesh_directory_coordinator import MeshDirectoryCoordinator
c = MeshDirectoryCoordinator()
expired = c.clean_expired()
print(f'Cleaned: {expired}')
"

# 4. Monitor recovery
kubectl top pods <pod-name> -n mesh-directory -w

# 5. If not resolved: Restart pod
kubectl delete pod <pod-name> -n mesh-directory
# New pod will start automatically
```

### Issue: High Latency

```bash
# 1. Check network
kubectl exec mesh-coordinator-0 -n mesh-directory -- \
  ping mesh-coordinator-1.mesh-coordinator.mesh-directory.svc.cluster.local

# 2. Check resource contention
kubectl top nodes
# Look for nodes with >80% CPU/Memory

# 3. Check query patterns
kubectl logs mesh-coordinator-0 -n mesh-directory | grep "query"

# 4. Scale out if needed
kubectl patch statefulset mesh-coordinator -n mesh-directory -p '{"spec":{"replicas":5}}'

# 5. Monitor latency recovery
watch -n 5 'curl -s http://prometheus:9090/api/v1/query?query=histogram_quantile\(0.99,mesh_query_latency_ms\) | jq'
```

### Issue: Pod Not Starting

```bash
# 1. Check pod status
kubectl describe pod mesh-coordinator-0 -n mesh-directory

# 2. Check events
kubectl get events -n mesh-directory --sort-by='.lastTimestamp'

# 3. Check init container logs
kubectl logs mesh-coordinator-0 -n mesh-directory -c init-permissions

# 4. Check volume mounting
kubectl get pvc -n mesh-directory
kubectl get pv

# 5. Check storage class
kubectl describe storageclass mesh-coordinator-storage

# 6. If PVC stuck: Delete and recreate
kubectl delete pvc mesh-coordinator-pvc -n mesh-directory
# StatefulSet will recreate automatically
```

---

## Rollback Procedure

```bash
# 1. Pause deployments
kubectl patch statefulset mesh-coordinator -n mesh-directory -p '{"spec":{"replicas":0}}'

# 2. Restore from backup
BACKUP_DATE=$(ls /backups/mesh-coordinator-*.db | tail -1)
kubectl exec -it mesh-coordinator-0 -n mesh-directory -- \
  sqlite3 /var/lib/mesh/mesh_directory.db < $BACKUP_DATE

# 3. Verify restore
kubectl exec mesh-coordinator-0 -n mesh-directory -- \
  sqlite3 /var/lib/mesh/mesh_directory.db "SELECT COUNT(*) FROM advertisements;"

# 4. Resume deployment
kubectl patch statefulset mesh-coordinator -n mesh-directory -p '{"spec":{"replicas":3}}'

# 5. Wait for rollout
kubectl rollout status statefulset/mesh-coordinator -n mesh-directory

echo "✅ Rollback complete"
```

---

## Support Contacts

**On-Call Rotation**: [Link to calendar]
**War Room**: [Slack channel / Zoom link]
**Escalation**: [Phone tree]
**Documentation**: `docs/PHASE_4_5_OPERATIONAL_GUIDE.md`

---

## Sign-Off

- [ ] Deployment completed and verified
- [ ] All tests passing in production
- [ ] Monitoring and alerting active
- [ ] On-call team trained
- [ ] Runbooks reviewed and published

**Deployed By**: _____________________ Date: _____________
**Verified By**: _____________________ Date: _____________
