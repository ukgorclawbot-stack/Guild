# Monitoring Stack - Quick Reference Card

## Overview
Phase 2A Mesh-Swarm-Hive Monitoring Stack with Prometheus, AlertManager, and Grafana integration.

---

## Docker Compose Operations

### Start Monitoring Stack
```bash
cd monitoring
docker-compose up -d
```

### Verify All Services
```bash
docker-compose ps
# Expected: 5 services running (prometheus, alertmanager, grafana, node-exporter, cadvisor)
```

### View Logs
```bash
docker-compose logs -f prometheus    # Prometheus logs
docker-compose logs -f alertmanager  # AlertManager logs
docker-compose logs -f grafana       # Grafana logs
```

### Stop Stack
```bash
docker-compose down
```

### Clean Everything (⚠️ Removes data)
```bash
docker-compose down -v
```

---

## Service Access

| Service | URL | Credentials | Port |
|---------|-----|-------------|------|
| **Prometheus** | http://localhost:9090 | None | 9090 |
| **AlertManager** | http://localhost:9093 | None | 9093 |
| **Grafana** | http://localhost:3000 | admin/admin | 3000 |

---

## Kubernetes Deployment (Helm)

### Deploy to Cluster
```bash
helm install monitoring k8s/helm/monitoring/ \
  --namespace observability \
  --create-namespace
```

### Upgrade Deployment
```bash
helm upgrade monitoring k8s/helm/monitoring/ \
  --namespace observability
```

### Check Deployment Status
```bash
kubectl get pods -n observability
kubectl describe pod <pod-name> -n observability
```

### View Helm Release Info
```bash
helm status monitoring -n observability
helm get values monitoring -n observability
```

### Uninstall
```bash
helm uninstall monitoring -n observability
```

---

## Port Forwarding (Access from Local Machine)

### Forward Prometheus
```bash
kubectl port-forward -n observability svc/monitoring-prometheus 9090:9090
# Access: http://localhost:9090
```

### Forward AlertManager
```bash
kubectl port-forward -n observability svc/monitoring-alertmanager 9093:9093
# Access: http://localhost:9093
```

### Forward Grafana
```bash
kubectl port-forward -n observability svc/monitoring-grafana 3000:3000
# Access: http://localhost:3000 (admin/admin)
```

### Forward Web Server (Webhook Endpoint)
```bash
kubectl port-forward -n default svc/web-server 8000:8000
# Access webhook at: http://localhost:8000/webhook/unified
```

---

## Common Monitoring Queries

### Test Webhook Endpoint
```bash
# Send test alert to webhook
curl -X POST http://localhost:8000/webhook/unified \
  -H "Content-Type: application/json" \
  -d '{
    "alerts": [
      {
        "status": "firing",
        "labels": {
          "alertname": "TestAlert",
          "severity": "warning"
        },
        "annotations": {
          "summary": "Test alert from quick reference"
        }
      }
    ]
  }'
```

### Query Prometheus Metrics
```bash
# Get all topology metrics
curl 'http://localhost:9090/api/v1/query?query=mesh_provider_active'

# Get alert state
curl 'http://localhost:9090/api/v1/query?query=ALERTS{severity="critical"}'

# Get error rate
curl 'http://localhost:9090/api/v1/query?query=mesh_provider_error_rate'
```

### Check AlertManager Status
```bash
# View firing alerts
curl http://localhost:9093/api/v1/alerts

# View alert groups
curl http://localhost:9093/api/v1/alertmanager/alerts/groups
```

---

## Health Checks

### Verify Prometheus Scraping
```bash
# Navigate to: http://localhost:9090/targets
# Check: All targets green (state: UP)
```

### Verify AlertManager Configuration
```bash
# Navigate to: http://localhost:9093
# Check: Alerts tab shows no critical errors
# Check: Silence tab can be accessed
```

### Verify Webhook Integration
```bash
# Check AlertManager config routes to webhook
curl http://localhost:9093/api/v1/status | jq '.config.route'

# Test webhook response
curl -X POST http://localhost:8000/webhook/unified \
  -H "Content-Type: application/json" \
  -d '{"alerts": [{"status": "firing", "labels": {"alertname": "TestAlert"}}]}'
# Expected: 200 OK
```

### Verify Metrics Collection
```bash
# Check metric cardinality
curl 'http://localhost:9090/api/v1/label/__name__/values' | jq 'length'
# Expected: 50+ metrics

# Check mesh provider metrics specifically
curl 'http://localhost:9090/api/v1/query?query=mesh_provider_active' | jq '.data.result'
```

---

## Alert Management

### Silence an Alert (Web UI)
1. Navigate to http://localhost:9093
2. Click "New Silence" button
3. Set Matcher: `alertname = <AlertName>`
4. Set Duration: 1h (or desired duration)
5. Click "Create"

### Silence via API
```bash
curl -X POST http://localhost:9093/api/v1/silences \
  -H "Content-Type: application/json" \
  -d '{
    "matchers": [
      {
        "name": "alertname",
        "value": "HighErrorRate",
        "isRegex": false
      }
    ],
    "duration": "1h",
    "createdBy": "ops-user",
    "comment": "Investigating issue"
  }'
```

### View Active Silences
```bash
curl http://localhost:9093/api/v1/silences
```

---

## Common Issues & Quick Fixes

### Prometheus Not Scraping Targets
```bash
# Check prometheus.yml is valid
cd monitoring && docker-compose logs prometheus | grep -i "error\|config"

# Verify targets are reachable
curl http://localhost:9090/metrics  # Should return Prometheus metrics
```

### AlertManager Not Receiving Alerts
```bash
# Check AlertManager config
docker-compose logs alertmanager | grep -i "config\|error"

# Verify Prometheus is firing alerts
curl 'http://localhost:9090/api/v1/query?query=ALERTS'
```

### Webhook Not Receiving Alerts
```bash
# Verify webhook endpoint is accessible
curl -v http://localhost:8000/webhook/unified

# Check if /webhook/unified is in auth exemptions
grep "webhook/unified" core/security/auth.py

# Check AlertManager webhook config
curl http://localhost:9093/api/v1/status | jq '.config'
```

### High Memory Usage
```bash
# Check container memory
docker stats

# Reduce metric retention if needed
# Edit monitoring/prometheus.yml, change: --storage.tsdb.retention.time=15d
# Restart: docker-compose restart prometheus
```

---

## Useful kubectl Commands

### Pod Management
```bash
kubectl get pods -n observability -o wide         # List all monitoring pods
kubectl logs -n observability <pod-name>          # View pod logs
kubectl exec -it <pod-name> -n observability sh   # Shell into pod
kubectl delete pod <pod-name> -n observability    # Force restart pod
```

### Resource Scaling
```bash
kubectl scale deployment monitoring -n observability --replicas=5  # Scale replicas
kubectl top pods -n observability                 # View resource usage
kubectl describe hpa -n observability             # View autoscaler status
```

### Configuration
```bash
kubectl get configmap -n observability            # List ConfigMaps
kubectl edit configmap monitoring-config -n observability  # Edit config
kubectl rollout restart deployment/monitoring -n observability  # Restart deployment
```

---

## Testing & Validation

### Run All Tests
```bash
pytest tests/test_webhook_handlers.py tests/test_metrics_hub.py tests/test_event_alerting.py -v
```

### Run End-to-End Alert Tests
```bash
python monitoring/test_e2e_alerts.py
```

### Helm Chart Validation
```bash
helm lint k8s/helm/monitoring/
helm template monitoring k8s/helm/monitoring/ --validate
```

---

## Performance Baselines

| Metric | Target | Warning |
|--------|--------|---------|
| **Prometheus Memory** | < 2GB | > 3GB |
| **Prometheus CPU** | < 500m | > 1000m |
| **Scrape Duration** | < 5s | > 15s |
| **Metrics Cardinality** | < 10k | > 50k |
| **Alert Eval Latency** | < 100ms | > 500ms |
| **Webhook Response** | < 200ms | > 1000ms |

---

## Documentation References

- **Full Architecture**: See `monitoring/ARCHITECTURE.md`
- **Deployment Guide**: See `k8s/helm/monitoring/DEPLOYMENT_GUIDE.md`
- **Alert Rules**: See `monitoring/ALERT_REFERENCE.md`
- **Troubleshooting**: See `monitoring/TROUBLESHOOTING.md`
- **End-to-End Testing**: See `monitoring/E2E_TESTING_GUIDE.md`

---

## Quick Checklist (New Operator)

- [ ] All 5 services running (`docker-compose ps`)
- [ ] Prometheus targets healthy (http://localhost:9090/targets)
- [ ] AlertManager receiving alerts (http://localhost:9093)
- [ ] Grafana dashboards loaded (http://localhost:3000)
- [ ] Webhook endpoint accessible (curl test above)
- [ ] Test alert created and processed
- [ ] Log levels reviewed for issues
- [ ] Performance baselines checked

---

*For detailed troubleshooting, see TROUBLESHOOTING.md. For production deployment, see DEPLOYMENT_GUIDE.md.*
