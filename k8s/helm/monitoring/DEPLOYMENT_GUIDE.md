# Mesh Monitoring Helm Chart Deployment Guide

## Overview

This guide covers deploying the Mesh Monitoring stack (Phase 2A) to Kubernetes using Helm. The chart provides production-ready monitoring, alerting, and observability for the Mesh-Swarm-Hive distributed system.

## Prerequisites

### Required Tools
- Kubernetes 1.20+
- Helm 3.0+
- kubectl configured with cluster access
- Sufficient cluster resources (3+ nodes recommended for HA)

### Required Permissions
- ClusterRole and ClusterRoleBinding for RBAC
- PersistentVolume provisioning (if using persistent storage)
- ConfigMap and Secret management

### External Dependencies
- Prometheus cluster (for metrics scraping)
- AlertManager cluster (for alert routing)
- NATS event bus (optional, for event publishing)
- Slack webhook (optional, for notifications)
- Linear API token (optional, for issue tracking)

## Quick Start

### 1. Basic Installation

```bash
# Add Helm repository (if using a Helm chart repository)
helm repo add mesh-monitoring https://your-repo.com/charts
helm repo update

# Install with default values
helm install mesh-monitoring ./k8s/helm/monitoring \
  --namespace mesh-monitoring \
  --create-namespace

# Or use explicit namespace
kubectl create namespace mesh-monitoring
helm install mesh-monitoring ./k8s/helm/monitoring \
  -n mesh-monitoring
```

### 2. Verify Installation

```bash
# Check deployment status
helm status mesh-monitoring -n mesh-monitoring

# List all resources
kubectl get all -n mesh-monitoring

# Check pod status
kubectl get pods -n mesh-monitoring
kubectl logs -n mesh-monitoring -l app=mesh-monitoring --tail=50
```

### 3. Access the Monitoring Stack

```bash
# Port-forward to Grafana (default credentials: admin/admin)
kubectl port-forward -n mesh-monitoring \
  svc/mesh-monitoring 3000:3000

# Port-forward to Prometheus metrics endpoint
kubectl port-forward -n mesh-monitoring \
  svc/mesh-monitoring 8000:8000

# Port-forward to metrics port
kubectl port-forward -n mesh-monitoring \
  svc/mesh-monitoring 9090:9090
```

## Configuration

### 1. Values Override

Create a custom `values.yaml` file:

```yaml
# values-prod.yaml
replicaCount: 5

resources:
  requests:
    cpu: 500m
    memory: 512Mi
  limits:
    cpu: 1000m
    memory: 1Gi

autoscaling:
  enabled: true
  minReplicas: 5
  maxReplicas: 20
  targetCPUUtilizationPercentage: 60

environment:
  SLACK_WEBHOOK_URL: "https://hooks.slack.com/..."
  LINEAR_API_TOKEN: "your-linear-token"
  LINEAR_PROJECT_ID: "your-project-id"
  NATS_URL: "nats://nats-cluster:4222"
```

Deploy with custom values:

```bash
helm install mesh-monitoring ./k8s/helm/monitoring \
  -n mesh-monitoring \
  -f values-prod.yaml
```

### 2. Alert Rules Configuration

Edit `values.yaml` to customize alert thresholds:

```yaml
alertRules:
  - name: HighErrorRate
    threshold: 5.0
    duration: 60
    severity: WARNING
  
  - name: HighChurn
    threshold: 2.0
    duration: 120
    severity: WARNING
  
  - name: CoordinatorDown
    duration: 0
    severity: CRITICAL
```

### 3. Event Rules Configuration

```yaml
eventRules:
  - name: provider_join
    action: "track"
  - name: provider_leave
    action: "track"
  - name: capability_discovered
    action: "track"
```

### 4. Environment Variables

```yaml
environment:
  # Slack Integration
  SLACK_WEBHOOK_URL: "https://hooks.slack.com/..."
  
  # Linear Integration
  LINEAR_API_TOKEN: "your-api-token"
  LINEAR_PROJECT_ID: "your-project-id"
  
  # NATS Event Bus
  NATS_URL: "nats://nats-cluster:4222"
  
  # Logging
  LOG_LEVEL: "INFO"
  
  # Metrics
  METRICS_PORT: "9090"
```

## Scaling and High Availability

### 1. Horizontal Pod Autoscaling

The chart includes HPA by default, scaling from 3 to 10 replicas based on CPU/memory:

```bash
# Check HPA status
kubectl get hpa -n mesh-monitoring

# Adjust HPA settings
helm upgrade mesh-monitoring ./k8s/helm/monitoring \
  -n mesh-monitoring \
  --set autoscaling.maxReplicas=20 \
  --set autoscaling.minReplicas=5
```

### 2. Pod Disruption Budget

The chart includes a PDB ensuring at least 2 pods remain available:

```bash
# Verify PDB
kubectl get pdb -n mesh-monitoring

# Check PDB disruptions allowed
kubectl get pdb -n mesh-monitoring -o wide
```

### 3. Node Affinity and Topology

For multi-zone deployments, add to `values.yaml`:

```yaml
affinity:
  podAntiAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 100
        podAffinityTerm:
          labelSelector:
            matchExpressions:
              - key: app
                operator: In
                values:
                  - mesh-monitoring
          topologyKey: kubernetes.io/hostname
```

## Persistent Storage

### 1. ConfigMap-based Configuration

All configuration is stored in ConfigMaps:

```bash
# View current configuration
kubectl get configmap -n mesh-monitoring mesh-monitoring-config -o yaml

# Edit configuration
kubectl edit configmap -n mesh-monitoring mesh-monitoring-config

# Verify changes
kubectl rollout restart deployment/mesh-monitoring -n mesh-monitoring
```

### 2. Secrets Management

For sensitive data (API tokens, webhooks), use Kubernetes Secrets:

```bash
# Create secret
kubectl create secret generic mesh-monitoring-secrets \
  --from-literal=slack-webhook-url="https://..." \
  --from-literal=linear-api-token="..." \
  -n mesh-monitoring

# Reference in values.yaml
existingSecret: "mesh-monitoring-secrets"
```

## Monitoring and Observability

### 1. Check Service Health

```bash
# Test readiness
kubectl exec -it deployment/mesh-monitoring -n mesh-monitoring -- \
  curl localhost:8000/ready

# Test liveness
kubectl exec -it deployment/mesh-monitoring -n mesh-monitoring -- \
  curl localhost:8000/health
```

### 2. View Metrics

```bash
# Port-forward to metrics endpoint
kubectl port-forward -n mesh-monitoring svc/mesh-monitoring 9090:9090

# Access Prometheus metrics
curl http://localhost:9090/metrics
```

### 3. Stream Logs

```bash
# View logs from all pods
kubectl logs -n mesh-monitoring -l app=mesh-monitoring -f

# View logs from specific pod
kubectl logs -n mesh-monitoring mesh-monitoring-0 -f

# View logs since last restart
kubectl logs -n mesh-monitoring mesh-monitoring-0 --previous
```

## Upgrading

### 1. Chart Upgrade

```bash
# Helm upgrade (rolling deployment)
helm upgrade mesh-monitoring ./k8s/helm/monitoring \
  -n mesh-monitoring

# With custom values
helm upgrade mesh-monitoring ./k8s/helm/monitoring \
  -n mesh-monitoring \
  -f values-prod.yaml

# Preview changes (dry-run)
helm upgrade mesh-monitoring ./k8s/helm/monitoring \
  -n mesh-monitoring \
  --dry-run --debug
```

### 2. Rollback

```bash
# List previous releases
helm history mesh-monitoring -n mesh-monitoring

# Rollback to previous version
helm rollback mesh-monitoring -n mesh-monitoring
```

### 3. In-place Configuration Updates

```bash
# Update ConfigMap directly (without pod restart)
kubectl patch configmap mesh-monitoring-config \
  -n mesh-monitoring \
  -p '{"data":{"alert-rules":"..."}}'

# Restart pods to pick up changes
kubectl rollout restart deployment/mesh-monitoring -n mesh-monitoring
```

## Troubleshooting

### 1. Pod Startup Issues

```bash
# Check pod events
kubectl describe pod -n mesh-monitoring mesh-monitoring-0

# Check logs for errors
kubectl logs -n mesh-monitoring mesh-monitoring-0 --tail=100

# Check resource availability
kubectl top nodes
kubectl top pods -n mesh-monitoring
```

### 2. Webhook Connectivity Issues

If alerts aren't reaching the webhook:

```bash
# Check AlertManager routing
kubectl get configmap -n mesh-monitoring mesh-monitoring-config \
  -o jsonpath='{.data.alertmanager\.yml}'

# Test webhook endpoint
kubectl exec -it deployment/mesh-monitoring -n mesh-monitoring -- \
  curl -X POST http://localhost:8000/webhook/unified \
  -H "Content-Type: application/json" \
  -d '{"test":"data"}'
```

### 3. Metrics Not Appearing

```bash
# Check metrics endpoint
kubectl port-forward -n mesh-monitoring svc/mesh-monitoring 9090:9090
curl http://localhost:9090/metrics

# Verify Prometheus scrape configuration
kubectl get configmap -n mesh-monitoring prometheus-config -o yaml
```

### 4. High Memory/CPU Usage

```bash
# Check resource usage
kubectl top pods -n mesh-monitoring

# Adjust resource limits
helm upgrade mesh-monitoring ./k8s/helm/monitoring \
  -n mesh-monitoring \
  --set resources.limits.memory=2Gi
```

## Production Recommendations

### 1. Security

- ✅ Non-root user (UID 1000)
- ✅ Read-only root filesystem
- ✅ Dropped all Linux capabilities
- ✅ NetworkPolicy (configure separately)
- ✅ Pod Security Policy (configure separately)

### 2. Backup Strategy

```bash
# Backup ConfigMaps
kubectl get configmap -n mesh-monitoring -o yaml > backup-configmaps.yaml

# Backup Helm release
helm get values mesh-monitoring -n mesh-monitoring > backup-values.yaml
```

### 3. Monitoring the Monitors

Set up external monitoring for the monitoring stack:

```bash
# Alert if mesh-monitoring deployment is down
- alert: MeshMonitoringDown
  expr: up{job="mesh-monitoring"} == 0
  for: 5m
  severity: critical
```

### 4. Log Aggregation

Forward logs to ELK/Splunk (configure via sidecar or DaemonSet):

```yaml
logging:
  enabled: true
  provider: "splunk" # or "elasticsearch"
  endpoint: "https://splunk.example.com"
  token: "your-token"
```

## Uninstall

```bash
# Remove Helm release
helm uninstall mesh-monitoring -n mesh-monitoring

# Delete namespace (optional)
kubectl delete namespace mesh-monitoring

# Verify removal
kubectl get all -n mesh-monitoring
```

## Support and Troubleshooting

For detailed troubleshooting steps, see:
- `TROUBLESHOOTING.md` in the monitoring directory
- Kubernetes event logs: `kubectl describe pod -n mesh-monitoring <pod-name>`
- Application logs: `kubectl logs -n mesh-monitoring <pod-name>`

## Chart Structure

```
k8s/helm/monitoring/
├── Chart.yaml                 # Chart metadata
├── values.yaml                # Default configuration (70+ settings)
├── templates/
│   ├── _helpers.tpl          # Template helper functions
│   ├── deployment.yaml       # Pod deployment with probes
│   ├── service.yaml          # ClusterIP service
│   ├── configmap.yaml        # Alert rules, event rules, network config
│   ├── hpa.yaml              # Horizontal Pod Autoscaler (3-10 replicas)
│   ├── pdb.yaml              # Pod Disruption Budget (min 2 available)
│   ├── serviceaccount.yaml   # RBAC ServiceAccount
│   ├── NOTES.txt             # Post-install instructions
│   └── DEPLOYMENT_GUIDE.md   # This file
```

## Version History

- **v1.0.0**: Initial release with Phase 2A monitoring stack
  - Mesh topology monitoring
  - Mesh cost analytics
  - Event-to-alert bridge
  - Grafana dashboards
  - Kubernetes-native deployment

---

**Last Updated**: 2026-03-27
**Chart Version**: 1.0.0
**App Version**: 1.0.0
