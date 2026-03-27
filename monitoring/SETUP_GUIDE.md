# Mesh Directory Monitoring Stack - Local Development Setup

**Version**: 1.0
**Date**: 2026-03-27
**Purpose**: Complete monitoring infrastructure for local testing and staging validation

---

## Quick Start (5 minutes)

```bash
# 1. Clone/download the monitoring stack
cd monitoring/

# 2. (Optional) Set up Slack integration
export SLACK_WEBHOOK_URL="https://hooks.slack.com/services/YOUR/WEBHOOK/URL"

# 3. Start the monitoring stack
docker-compose up -d

# 4. Verify all services are running
docker-compose ps

# 5. Open in browser
# Prometheus: http://localhost:9090
# Grafana: http://localhost:3000 (admin/admin123)
# AlertManager: http://localhost:9093
```

---

## Architecture

```
┌─────────────────────────────────────────────────────┐
│         Mesh Coordinator Application                │
│    (Running locally or in Docker container)         │
│         Metrics on :8000/metrics                    │
└──────────────────────┬──────────────────────────────┘
                       │ scrape
                       ▼
        ┌──────────────────────────────┐
        │      Prometheus (9090)       │
        │  - Collects metrics          │
        │  - Evaluates alert rules     │
        │  - 30-day retention          │
        └──────┬───────────────┬───────┘
               │               │
        alerts │               │ queries
               ▼               ▼
        ┌─────────────┐   ┌──────────────┐
        │AlertManager │   │   Grafana    │
        │  (9093)     │   │   (3000)     │
        │  Routes to: │   │ Dashboards & │
        │  - Slack    │   │ Visualization│
        │  - Console  │   │              │
        └─────────────┘   └──────────────┘

Additional Metrics Collectors:
  - Node Exporter (9100): Host metrics
  - cAdvisor (8080): Container metrics
```

---

## Components

### 1. Prometheus (9090)
- **Role**: Central metrics collection and alerting
- **Data**: Time-series metrics from:
  - Mesh Coordinator (application metrics)
  - Node Exporter (host metrics: CPU, memory, disk)
  - cAdvisor (container metrics)
- **Alert Rules**: 27 production alert rules
- **Storage**: 30 days of data retention
- **Config File**: `prometheus.yml`

### 2. Grafana (3000)
- **Role**: Visualization and dashboarding
- **Default Credentials**: admin / admin123
- **Datasource**: Prometheus
- **Dashboard**: Mesh Coordinator production dashboard (9 panels)
- **Customization**: Add your own panels and dashboards

### 3. AlertManager (9093)
- **Role**: Alert routing and notification
- **Input**: Alert rules triggered by Prometheus
- **Output**: Slack, webhooks, console
- **Features**: 
  - Alert deduplication and grouping
  - Severity-based routing
  - Alert suppression/inhibition
- **Config File**: `alertmanager.yml`

### 4. Node Exporter (9100)
- **Role**: Host/node metrics collection
- **Metrics**: CPU, memory, disk, network, processes
- **Auto-discovery**: Enabled in docker-compose

### 5. cAdvisor (8080)
- **Role**: Container metrics collection
- **Metrics**: Memory, CPU, network, filesystem per container
- **Auto-discovery**: Enabled in docker-compose

---

## Configuration Files

### `prometheus.yml`
Defines:
- Global settings (scrape interval, evaluation interval)
- AlertManager targets
- Alert rule files
- Scrape job configurations:
  - Prometheus self-monitoring
  - AlertManager monitoring
  - Node Exporter
  - cAdvisor
  - Mesh Coordinator (if running)

### `prometheus-rules.yml`
Contains:
- 27 production alert rules
- Recording rules for pre-computed metrics
- Alert conditions and thresholds

### `alertmanager.yml`
Configures:
- Alert routing rules
- Slack integration (requires webhook URL)
- Alert grouping and inhibition
- Severity levels (critical, warning, info)

### Grafana Provisioning
- **datasources/prometheus.yml**: Defines Prometheus as data source
- **dashboards/dashboards.yml**: Enables automatic dashboard provisioning

---

## Setup Instructions

### Prerequisites
```bash
# Docker and Docker Compose installed
docker --version     # Should be 20.10+
docker-compose --version  # Should be 1.29+
```

### 1. Clone/Download Configuration Files
```bash
# Ensure you have the monitoring/ directory with all config files:
# monitoring/
# ├── docker-compose.yml
# ├── prometheus.yml
# ├── prometheus-rules.yml
# ├── alertmanager.yml
# └── grafana-provisioning/
#     ├── datasources/prometheus.yml
#     └── dashboards/dashboards.yml
```

### 2. (Optional) Configure Slack Integration
```bash
# 1. Create Slack Incoming Webhook:
#    https://api.slack.com/messaging/webhooks
#
# 2. Copy the webhook URL
#
# 3. Set environment variable:
export SLACK_WEBHOOK_URL="https://hooks.slack.com/services/YOUR/WEBHOOK/URL"

# 4. Or add to .env file:
echo "SLACK_WEBHOOK_URL=https://hooks.slack.com/services/YOUR/WEBHOOK/URL" > .env
```

### 3. Start the Stack
```bash
cd monitoring/

# Option A: Start in background
docker-compose up -d

# Option B: Start in foreground (for debugging)
docker-compose up

# Option C: Start with environment file
docker-compose --env-file .env up -d
```

### 4. Verify Services
```bash
# Check all containers are running
docker-compose ps

# Expected output:
# NAME              STATUS
# mesh-prometheus   Up 2 minutes
# mesh-grafana      Up 2 minutes
# mesh-alertmanager Up 2 minutes
# mesh-node-exporter Up 2 minutes
# mesh-cadvisor     Up 2 minutes

# Check Prometheus is scraping
curl http://localhost:9090/api/v1/query?query=up

# Check AlertManager is running
curl http://localhost:9093/-/healthy
```

### 5. Access the UIs
Open in your browser:
- **Prometheus**: http://localhost:9090
  - Status → Targets: Verify all scrape targets
  - Status → Rules: View 27 alert rules
  - Alerts: View active/pending alerts
  - Graph: Query metrics

- **Grafana**: http://localhost:3000
  - Login: admin / admin123
  - Dashboards → Mesh Directory → Coordinator Dashboard
  - Create custom dashboards

- **AlertManager**: http://localhost:9093
  - View current alerts grouped by severity
  - View suppression rules

---

## Connecting Mesh Coordinator

### Option A: Running Mesh Coordinator in Docker
```bash
# In the Mesh Coordinator container:
docker run -p 8000:8000 mesh-coordinator:latest

# Prometheus will auto-discover via host.docker.internal:8000
```

### Option B: Running Mesh Coordinator Locally
```bash
# 1. Update prometheus.yml to point to your local IP:
# In docker-compose.yml, update mesh-coordinator scrape config:

- job_name: 'mesh-coordinator'
  static_configs:
    - targets: ['host.docker.internal:8000']  # For Docker Desktop / Podman
    # OR
    - targets: ['172.17.0.1:8000']  # For Linux Docker
    # OR
    - targets: ['YOUR_IP:8000']  # For explicit IP

# 2. Reload Prometheus config:
curl -X POST http://localhost:9090/-/reload

# 3. Check Status → Targets in Prometheus web UI
```

### Option C: For Kubernetes (Minikube)
```bash
# 1. Update prometheus.yml:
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

# 2. Restart Prometheus to pick up new config
docker-compose restart prometheus
```

---

## Alert Rules Overview

### Availability Alerts
- `MeshCoordinatorReplicasDown`: < 3 replicas healthy
- `MeshCoordinatorPodCrashing`: Pod restart loop detected

### Resource Alerts
- `MeshCoordinatorHighMemory`: Memory > 85%
- `MeshCoordinatorHighMemoryStrict`: Memory > 95% (critical)
- `MeshCoordinatorHighCPU`: CPU > 75%
- `MeshCoordinatorStorageCritical`: Storage > 85%

### Performance Alerts
- `MeshCoordinatorHighLatency`: p99 latency > 200ms
- `MeshCoordinatorVeryHighLatency`: p99 latency > 500ms

### Topology Alerts
- `MeshCoordinatorZoneUnhealthy`: No healthy coordinators in zone
- `MeshCoordinatorSingleZoneFailure`: Coordinators in < 2 zones

### Consensus Alerts
- `MeshCoordinatorConsensusLag`: Event log lag > 1000 events
- `MeshCoordinatorEventDeduplicationFailure`: High duplicate rate

### Data Quality Alerts
- `MeshCoordinatorNoProviders`: No entries in coordinator
- `MeshCoordinatorErrorRate`: Error rate > 1%
- `MeshCoordinatorCriticalErrorRate`: Error rate > 5%

### Cost Alerts
- `MeshCoordinatorCostAnomaly`: Cost deviates > 50% from prediction

### Cleanup Alerts
- `MeshCoordinatorCleanupFailure`: TTL cleanup failures

---

## Common Tasks

### View Metrics in Prometheus
```bash
# 1. Open http://localhost:9090
# 2. Click "Graph" tab
# 3. Enter metric name, e.g.:
#    - mesh_directory_requests_total
#    - mesh_coordinator_total_entries
#    - mesh_directory_lookup_latency_seconds
#    - container_memory_usage_bytes
# 4. Click "Execute" and view the graph
```

### Create Custom Dashboard in Grafana
```bash
# 1. Open http://localhost:3000
# 2. Click "Create" → "Dashboard"
# 3. Click "Add Panel"
# 4. Select "Prometheus" datasource
# 5. Enter metric and click "Run Query"
# 6. Customize visualization (Stat, Graph, Gauge, etc.)
# 7. Save dashboard
```

### Test Alert Firing
```bash
# 1. In Prometheus, manually trigger an alert:
#    Go to Alerts tab and check alert status

# 2. Or send test data to trigger alert:
#    (Requires mesh-coordinator running with metrics)

# 3. Check AlertManager at http://localhost:9093
#    (Alert should appear in 15-30 seconds)

# 4. Check Slack if webhook configured
```

### Check Alert History
```bash
# In Prometheus web UI:
# 1. Go to Status → History
# 2. View all rule evaluation history
# 3. Check for any failed evaluations
```

### Debug Scrape Issues
```bash
# In Prometheus web UI:
# 1. Go to Status → Targets
# 2. Look for red targets (scrape failures)
# 3. Click on target to see error messages
# 4. Check prometheus.yml configuration
# 5. Restart prometheus:
docker-compose restart prometheus
```

---

## Troubleshooting

### Prometheus can't scrape Mesh Coordinator
```bash
# Error: Connection refused

# Solution 1: Check if coordinator is running
curl http://localhost:8000/metrics

# Solution 2: Verify network connectivity
docker-compose exec prometheus curl http://host.docker.internal:8000/metrics

# Solution 3: Update prometheus.yml with correct target
# Check the target URL and reload config:
curl -X POST http://localhost:9090/-/reload
```

### Grafana can't connect to Prometheus
```bash
# Error: Datasource not working

# Solution 1: Check Prometheus is running
curl http://localhost:9090/-/healthy

# Solution 2: Verify datasource URL in Grafana
# Go to Configuration → Datasources → Prometheus
# Check URL is http://prometheus:9090

# Solution 3: Check Docker network
docker-compose logs prometheus
```

### AlertManager not sending to Slack
```bash
# Error: No Slack notifications

# Solution 1: Verify webhook URL is set
echo $SLACK_WEBHOOK_URL

# Solution 2: Check AlertManager logs
docker-compose logs alertmanager

# Solution 3: Verify alert is actually firing
# Go to http://localhost:9093 to see active alerts

# Solution 4: Test webhook manually
curl -X POST \
  -H 'Content-Type: application/json' \
  -d '{"text":"Test"}' \
  $SLACK_WEBHOOK_URL
```

### High memory usage
```bash
# Prometheus using too much memory

# Solution 1: Reduce retention period
# Edit prometheus.yml:
# command:
#   - '--storage.tsdb.retention.time=7d'  # Change from 30d to 7d

# Solution 2: Restart Prometheus
docker-compose restart prometheus

# Solution 3: Monitor memory
docker stats mesh-prometheus
```

### Disk space full
```bash
# Error: Prometheus can't write data

# Solution 1: Check disk space
docker exec mesh-prometheus df -h

# Solution 2: Clean up old data
docker-compose down
docker volume prune  # WARNING: deletes data!
docker-compose up -d
```

---

## Production Deployment (Kubernetes)

To deploy this stack to Kubernetes (e.g., for staging):

```bash
# 1. Create namespace
kubectl create namespace monitoring

# 2. Deploy using existing Kubernetes manifests:
kubectl apply -f k8s/monitoring-prometheus-config.yaml
kubectl apply -f k8s/grafana-dashboard.yaml

# 3. Or deploy using Helm:
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm install prometheus prometheus-community/kube-prometheus-stack -n monitoring

# 4. Access via port-forward:
kubectl port-forward -n monitoring svc/prometheus 9090:9090
kubectl port-forward -n monitoring svc/grafana 3000:80

# 5. Open browser:
# http://localhost:9090 (Prometheus)
# http://localhost:3000 (Grafana, admin/admin123)
```

---

## Maintenance

### Daily Tasks
```bash
# Check all containers are running
docker-compose ps

# View recent logs
docker-compose logs --tail=50

# Monitor resource usage
docker stats
```

### Weekly Tasks
```bash
# Check disk usage
docker exec mesh-prometheus du -sh /prometheus

# Backup configuration
tar -czf prometheus-backup-$(date +%Y%m%d).tar.gz \
  prometheus.yml prometheus-rules.yml alertmanager.yml
```

### Monthly Tasks
```bash
# Prune unused Docker resources
docker system prune -a

# Review alert rules and adjust thresholds if needed
# Edit prometheus-rules.yml and test new rules

# Update container images
docker-compose pull
docker-compose up -d
```

---

## Stopping the Stack

```bash
# Stop all containers (data preserved)
docker-compose down

# Stop and remove all volumes (WARNING: deletes data)
docker-compose down -v

# Restart specific service
docker-compose restart prometheus
```

---

## Next Steps

1. **Deploy Mesh Coordinator**: Get coordinator running with metrics export
2. **Validate Dashboards**: Verify all panels showing real metrics
3. **Test Alerts**: Trigger a test alert to verify Slack integration
4. **Staging Deployment**: Deploy to Kubernetes staging cluster
5. **Team Training**: Walk operations team through monitoring dashboards

---

**Document Version**: 1.0
**Last Updated**: 2026-03-27
**Maintainer**: Platform/DevOps Team

