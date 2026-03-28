# End-to-End Alert Testing Guide

## Overview

This guide walks through testing the complete alert delivery pipeline:
1. Prometheus scrapes metrics
2. AlertManager detects alert conditions
3. AlertManager routes to webhook
4. Webhook handler processes and routes alerts
5. Handlers update metrics and trigger notifications

## Prerequisites

- Docker Compose stack running (Prometheus, AlertManager, Grafana, etc.)
- Web server running on port 8000
- Python 3.8+ with httpx library

## Quick Test

```bash
cd monitoring
python test_e2e_alerts.py

# Expected output:
# [1/6] Testing Prometheus connectivity... ✓
# [2/6] Testing AlertManager connectivity... ✓
# [3/6] Testing webhook endpoint... ✓
# [4/6] Sending test alerts... ✓✓✓
# [5/6] Verifying metrics were updated... ✓
# [6/6] Testing handler processing... ✓
# 
# ✓ All tests passed! Monitoring stack is operational.
```

## Manual Testing

### 1. Test Prometheus Connection

```bash
curl -s http://localhost:9090/-/healthy
# Expected: "Prometheus Server is Healthy."
```

### 2. Test AlertManager Connection

```bash
curl -s http://localhost:9093/-/healthy
# Expected: "OK"
```

### 3. Test Webhook Endpoint

```bash
curl -X POST http://localhost:8000/webhook/unified \
  -H "Content-Type: application/json" \
  -d '{
    "alerts": [{
      "status": "firing",
      "labels": {
        "severity": "warning",
        "alertname": "TestAlert"
      },
      "annotations": {
        "summary": "Test alert"
      },
      "startsAt": "2026-03-27T23:00:00Z",
      "endsAt": "0001-01-01T00:00:00Z"
    }],
    "groupLabels": {"alertname": "TestAlert"},
    "commonLabels": {"severity": "warning"},
    "commonAnnotations": {"summary": "Test alert"},
    "externalURL": "http://localhost:9093",
    "version": "4",
    "status": "firing"
  }'

# Expected: 200 OK with handler response
```

### 4. Send Test Alert via AlertManager API

```bash
# Send raw alert to AlertManager webhook
curl -X POST http://localhost:9093/api/v2/alerts \
  -H "Content-Type: application/json" \
  -d '[{
    "labels": {
      "severity": "warning",
      "alertname": "TestAlert"
    },
    "annotations": {
      "summary": "Test alert from AlertManager API"
    }
  }]'
```

### 5. Check Alert Status in AlertManager

```bash
# View all active alerts
curl -s http://localhost:9093/api/v2/alerts | python -m json.tool | head -50

# Filter by label
curl -s 'http://localhost:9093/api/v2/alerts?filter=severity=warning' \
  | python -m json.tool
```

### 6. Verify Metrics Endpoint

```bash
curl -s http://localhost:8000/metrics | head -50

# Look for these key metrics:
# - mesh_topology_provider_count
# - mesh_topology_provider_churn_rate
# - mesh_topology_health_score
```

### 7. Check Grafana Dashboards

Access http://localhost:3000 (admin/admin123):

1. Navigate to **Mesh Monitoring** folder
2. Open **Mesh Topology** dashboard
3. Verify metrics are displayed:
   - Provider count
   - Churn rate
   - Health score
   - Availability %

4. Open **Mesh Costs** dashboard
5. Verify cost metrics:
   - Cost per operation
   - SLA compliance
   - Budget utilization

## Test Scenarios

### Scenario 1: High Error Rate Alert

**Goal**: Trigger error rate alert and verify webhook delivery

```bash
# Send high error rate alert
curl -X POST http://localhost:8000/webhook/unified \
  -H "Content-Type: application/json" \
  -d '{
    "alerts": [{
      "status": "firing",
      "labels": {
        "severity": "warning",
        "alertname": "HighErrorRate"
      },
      "annotations": {
        "summary": "Error rate exceeds 5%",
        "description": "Current error rate: 6.5%"
      },
      "startsAt": "2026-03-27T23:00:00Z",
      "endsAt": "0001-01-01T00:00:00Z"
    }],
    "groupLabels": {"alertname": "HighErrorRate"},
    "commonLabels": {"severity": "warning"},
    "commonAnnotations": {
      "summary": "Error rate exceeds 5%",
      "description": "Current error rate: 6.5%"
    },
    "externalURL": "http://localhost:9093",
    "version": "4",
    "status": "firing"
  }'

# Verify in Grafana:
# - Check Mesh Topology dashboard for error rate metric
# - Look for alert notification in Slack (if configured)
```

### Scenario 2: Coordinator Down Alert

**Goal**: Trigger critical alert and verify handler processing

```bash
# Send coordinator down alert
curl -X POST http://localhost:8000/webhook/unified \
  -H "Content-Type: application/json" \
  -d '{
    "alerts": [{
      "status": "firing",
      "labels": {
        "severity": "critical",
        "alertname": "CoordinatorDown",
        "instance": "coordinator-1"
      },
      "annotations": {
        "summary": "Mesh coordinator is down",
        "description": "Coordinator instance coordinator-1 has stopped responding"
      },
      "startsAt": "2026-03-27T23:00:00Z",
      "endsAt": "0001-01-01T00:00:00Z"
    }],
    "groupLabels": {"alertname": "CoordinatorDown"},
    "commonLabels": {"severity": "critical"},
    "commonAnnotations": {
      "summary": "Mesh coordinator is down",
      "description": "Critical issue requiring immediate attention"
    },
    "externalURL": "http://localhost:9093",
    "version": "4",
    "status": "firing"
  }'

# Expected behavior:
# - Immediate webhook delivery (no grouping delay)
# - Linear issue created (if configured)
# - Slack notification sent (if configured)
# - Metrics updated to reflect coordinator status
```

### Scenario 3: Provider Churn Alert

**Goal**: Test cascading failure detection

```bash
# Send provider churn alert
curl -X POST http://localhost:8000/webhook/unified \
  -H "Content-Type: application/json" \
  -d '{
    "alerts": [{
      "status": "firing",
      "labels": {
        "severity": "warning",
        "alertname": "HighChurn",
        "provider": "provider-group-a"
      },
      "annotations": {
        "summary": "High provider churn detected",
        "description": "Provider group A showing 3.2 joins/leaves per minute"
      },
      "startsAt": "2026-03-27T23:00:00Z",
      "endsAt": "0001-01-01T00:00:00Z"
    }],
    "groupLabels": {"alertname": "HighChurn"},
    "commonLabels": {"severity": "warning"},
    "commonAnnotations": {
      "summary": "High provider churn detected",
      "description": "Possible cascading failure pattern"
    },
    "externalURL": "http://localhost:9093",
    "version": "4",
    "status": "firing"
  }'

# Check for correlated alerts:
# - Look for subsequent error rate alerts
# - Monitor SLA compliance metric
# - Check Grafana for cascading patterns
```

## Validating Handler Responses

### Response Format

All webhook calls should return:

```json
{
  "success": true,
  "trace_id": "12345-uuid-67890",
  "source": "alertmanager",
  "topic": "alerts",
  "severity": "warning",
  "handlers": {
    "metrics": {
      "success": true,
      "message": "Metrics updated",
      "duration_ms": 15.5
    },
    "slack": {
      "success": true,
      "message": "Posted to Slack",
      "duration_ms": 245.3
    },
    "linear": {
      "success": false,
      "message": "Linear not configured",
      "duration_ms": 0
    },
    "event_bus": {
      "success": true,
      "message": "Published to NATS",
      "duration_ms": 102.1
    }
  }
}
```

### Check Handler Status

```bash
# Extract handler results
curl -s -X POST http://localhost:8000/webhook/unified \
  -H "Content-Type: application/json" \
  -d '{"test": "data"}' | python -m json.tool | grep -A 2 "handlers"
```

## Debugging

### Enable Verbose Logging

```bash
# Run test with verbose output
python test_e2e_alerts.py --verbose

# Check web server logs
docker-compose logs -f web_server

# Check AlertManager logs
docker-compose logs -f alertmanager

# Check Prometheus logs
docker-compose logs -f prometheus
```

### Monitor Metrics in Real-Time

```bash
# Watch metrics update
watch -n 1 'curl -s http://localhost:8000/metrics | grep mesh_topology'
```

### Check AlertManager State

```bash
# View current alert state
curl -s http://localhost:9093/api/v2/alerts | python -m json.tool

# View receiver configuration
curl -s http://localhost:9093/api/v2/receivers | python -m json.tool

# View active alert groups
curl -s http://localhost:9093/api/v2/alerts/groups | python -m json.tool
```

## Troubleshooting

### Webhook Not Receiving Alerts

**Problem**: AlertManager is not sending alerts to webhook

**Solutions**:
1. Verify AlertManager webhook config points to correct URL
2. Check AlertManager logs: `docker-compose logs alertmanager`
3. Verify webhook endpoint is reachable from AlertManager container
4. Test connectivity: `docker-compose exec alertmanager curl http://host.docker.internal:8000/webhook/unified`

### Handler Failures

**Problem**: Handlers returning success=false

**Solutions**:
1. Check handler-specific logs in web server
2. Verify environment variables are set:
   - `SLACK_WEBHOOK_URL` for Slack handler
   - `LINEAR_API_TOKEN` and `LINEAR_PROJECT_ID` for Linear handler
   - `NATS_URL` for event bus handler
3. Test handler connectivity independently

### Metrics Not Updating

**Problem**: Metrics endpoint shows old data

**Solutions**:
1. Verify webhook is being called (check logs)
2. Ensure metrics handler is enabled
3. Check metrics endpoint response: `curl http://localhost:8000/metrics`
4. Force metrics update by sending test alert

## Performance Metrics

Expected performance baselines:

| Component | Response Time | Notes |
|-----------|--|------|
| Webhook endpoint | < 500ms | Including handler execution |
| Metrics handler | < 50ms | Prometheus registry update |
| Slack handler | 200-500ms | Depends on network |
| Linear handler | 500-2000ms | API rate limiting possible |
| Event bus handler | 100-300ms | NATS publish |

## Next Steps

Once end-to-end testing is complete:

1. ✓ Configure Slack webhook URL
2. ✓ Configure Linear API credentials
3. ✓ Deploy to Kubernetes (see DEPLOYMENT_GUIDE.md)
4. ✓ Set up log aggregation
5. ✓ Configure external monitoring

---

**Last Updated**: 2026-03-27
**Test Script**: `monitoring/test_e2e_alerts.py`
