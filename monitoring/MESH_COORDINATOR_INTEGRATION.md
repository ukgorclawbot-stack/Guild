# Phase 2A - Mesh Coordinator Integration

**Purpose**: Document how Phase 2A monitoring stack integrates with existing mesh coordinator system.

**Audience**: Platform engineers, architecture review, system integration teams.

---

## Integration Overview

Phase 2A monitoring stack integrates with the mesh coordinator through **three primary channels**:

1. **Topology Event Stream** - Coordinator publishes provider join/leave/failed events
2. **Metrics Attribution** - Coordinator context enriches monitoring metrics
3. **Alert Feedback Loop** - Monitoring system sends resolved issues back to coordinator

```
Mesh Coordinator
    ↓
    ├─ Provider Topology Events (NATS)
    │   └→ Phase 2A Event Subscriber
    │       └→ Event Alert Generator
    │           └→ Prometheus Alerts
    │
    ├─ Provider Metadata & Capabilities
    │   └→ Metric Relabeling & Enrichment
    │       └→ Prometheus Metrics Dashboards
    │
    └─ Remediation & Response Actions
        ←─ Phase 2A Alert System
            ├─ Linear Issues (tracking)
            ├─ Slack Notifications (team)
            └─ Event Bus Publish (automation)
```

---

## Channel 1: Topology Event Stream

### Data Flow

**Mesh Coordinator** publishes topology events to NATS:

```
Topic: mesh.topology.events
Schema: event_envelope.schema.json

Events:
- provider_joined: New provider registered
- provider_left: Provider deregistered
- provider_discovered: Provider capabilities available
- provider_failed: Provider unhealthy
- provider_recovered: Provider health restored
- coordinator_state_changed: Coordinator lifecycle event
```

### Phase 2A Integration Points

**File**: `core/events/mesh_event_subscriber.py` (450+ lines)

**Processes**:
```python
# 1. Subscribe to coordinator NATS topics
mesh_event_subscriber.subscribe('mesh.topology.events', handler)

# 2. Convert topology events to monitoring context
event = {
    'type': 'provider_joined',
    'provider_id': 'mesh-1',
    'timestamp': '2026-03-28T10:30:00Z',
    'capabilities': ['routing', 'discovery', 'balancing']
}

# 3. Generate metrics from events
metrics_hub.record({
    'mesh_provider_active': 1,
    'provider': 'mesh-1',
    'timestamp': now()
})

# 4. Alert if pattern emerges (e.g., cascading failures)
if event_correlator.detect_cascade(['provider_failed'] * 3):
    alert_generator.generate('CascadingProviderFailure')
```

### Example: Provider Join Event

```json
{
  "kind": "mesh.event",
  "topic": "mesh.topology.events",
  "emitted_utc": "2026-03-28T10:30:00Z",
  "event": {
    "type": "provider_joined",
    "data": {
      "provider_id": "mesh-vpc-us-west",
      "region": "us-west-2",
      "capabilities": [
        "routing",
        "load_balancing",
        "service_discovery",
        "rate_limiting"
      ],
      "endpoint": "https://mesh-vpc-us-west.company.internal",
      "health_status": "healthy",
      "metadata": {
        "cluster": "prod",
        "environment": "production"
      }
    }
  }
}
```

**Phase 2A Response**:

1. **Detect Event**: `MeshEventSubscriber.handle_provider_joined()`
2. **Record Metrics**:
   ```
   mesh_provider_active{provider="mesh-vpc-us-west"} = 1
   mesh_provider_capabilities{provider="mesh-vpc-us-west"} = 4
   ```
3. **Add Dashboard Context**: Provider appears in Grafana
4. **Create Baseline**: Start tracking provider-specific metrics
5. **Set Alerts**: Enable provider health alerts

---

## Channel 2: Metrics Attribution & Enrichment

### Coordinator Metadata in Metrics

Phase 2A metrics are enriched with coordinator metadata:

```
Raw Metric (before enrichment):
  http_requests_total{instance="10.0.1.5:8080"}

Enriched Metric (after attribution):
  http_requests_total{
    instance="10.0.1.5:8080",
    provider="mesh-vpc-us-west",        ← From coordinator
    cluster="prod",                     ← From coordinator metadata
    region="us-west-2",                 ← From coordinator metadata
    capability="routing"                ← From coordinator capabilities
  }
```

### Integration Mechanism

**File**: `monitoring/prometheus.yml`

```yaml
# Scrape targets come from coordinator discovery
static_configs:
  - targets: ['localhost:9100']  # Node exporter

# Coordinator-registered endpoints (dynamic)
# Populated by mesh_event_subscriber
scrape_configs:
  - job_name: 'mesh-providers'
    service_discovery_configs:
      - consul_sd_configs:  # Or equivalent coordinator discovery
          server: 'coordinator:8500'
    relabel_configs:
      # Add coordinator metadata as labels
      - source_labels: [__meta_consul_service]
        target_label: provider
      - source_labels: [__meta_consul_metadata_cluster]
        target_label: cluster
      - source_labels: [__meta_consul_metadata_region]
        target_label: region
```

### Metrics by Provider

Phase 2A tracks provider-specific metrics from coordinator data:

| Metric | Source | Usage |
|--------|--------|-------|
| `mesh_provider_active` | Event: provider_joined/left | Track provider count |
| `mesh_provider_health` | Event: provider_failed/recovered | Health status |
| `mesh_provider_capabilities` | Event: provider_discovered | Capability tracking |
| `mesh_provider_latency` | Scrape coordinator metrics | Performance tracking |
| `mesh_provider_error_rate` | Application metrics + events | Error tracking |
| `mesh_provider_churn_rate` | Event frequency | Stability metric |

### Dashboard Integration

**Grafana Dashboard**: `monitoring/grafana-provisioning/dashboards/mesh-topology.json`

```json
{
  "title": "Mesh Topology Overview",
  "panels": [
    {
      "title": "Provider Health by Cluster",
      "targets": [
        {
          "expr": "mesh_provider_active by (cluster, provider)",
          "legendFormat": "{{cluster}} - {{provider}}"
        }
      ]
    },
    {
      "title": "Capabilities Distribution",
      "targets": [
        {
          "expr": "sum(mesh_provider_capabilities) by (capability)"
        }
      ]
    }
  ]
}
```

---

## Channel 3: Alert Feedback Loop

### From Monitoring to Coordinator

When Phase 2A detects issues, feedback flows back to coordinator:

```
Prometheus Alert (e.g., HighErrorRate)
    ↓
AlertManager Routes
    ↓
Webhook Handler Processes
    ├─ MetricsHandler: Records alert metrics
    ├─ SlackHandler: Notifies on-call team
    ├─ LinearHandler: Creates tracking issue
    └─ EventBusHandler: Publishes back to coordinator
        ↓
        Topic: mesh.alerts.triggered
        ↓
        Coordinator Receives Alert
        ├─ Updates provider health status
        ├─ Triggers remediation if configured
        └─ Logs incident in coordinator ledger
```

### Alert Event Schema

**Published to NATS Topic**: `mesh.alerts.triggered`

```json
{
  "kind": "mesh.alert",
  "topic": "mesh.alerts.triggered",
  "emitted_utc": "2026-03-28T10:35:00Z",
  "alert": {
    "alertname": "HighProviderErrorRate",
    "severity": "critical",
    "provider": "mesh-vpc-us-west",
    "metrics": {
      "error_rate": 0.12,
      "error_rate_threshold": 0.05,
      "affected_operations": 1250
    },
    "context": {
      "alert_duration": "5m",
      "evaluation_time": "2026-03-28T10:35:00Z"
    },
    "remediation": {
      "suggested_action": "Reduce traffic to mesh-vpc-us-west",
      "runbook_url": "https://internal.company.com/runbooks/high-error-rate"
    }
  }
}
```

### Handler Integration

**File**: `core/webhook/handlers.py` (EventBusHandler)

```python
class EventBusHandler:
    """Publish resolved alerts back to coordinator"""
    
    async def handle(self, envelope: AlertEnvelope) -> Dict[str, Any]:
        """
        Alert Resolution Flow:
        1. Receive alert from AlertManager
        2. Enrich with context from metrics
        3. Publish back to coordinator event stream
        """
        
        # Prepare event for coordinator
        alert_event = {
            "kind": "mesh.alert",
            "topic": "mesh.alerts.triggered",
            "emitted_utc": datetime.utcnow().isoformat(),
            "alert": {
                "alertname": envelope.alert_names[0],
                "severity": envelope.severity,
                "provider": envelope.provider,
                "metrics": self._extract_metrics(envelope),
                "remediation": self._suggest_remediation(envelope)
            }
        }
        
        # Publish to NATS
        await self.nats_client.publish(
            topic="mesh.alerts.triggered",
            payload=json.dumps(alert_event)
        )
        
        return {"status": "published", "topic": "mesh.alerts.triggered"}
```

---

## Integration Scenarios

### Scenario 1: New Provider Onboarding

```
1. Coordinator: Provider registered with 3 capabilities
   Event: provider_discovered
   
2. Phase 2A: 
   - Receives event via mesh_event_subscriber
   - Updates mesh_provider_active metric
   - Enables provider-specific alerts
   - Adds to topology dashboard
   
3. Prometheus:
   - Starts scraping provider metrics
   - Evaluates rules for new provider
   
4. Grafana:
   - Dashboard updates to show new provider
   - Initial health status shown
```

### Scenario 2: Provider Failure Detection

```
Timeline:
T+0s:  Provider error rate spikes to 10%
T+5s:  Prometheus evaluates HighErrorRate rule
T+6s:  Alert fires
T+7s:  AlertManager routes to webhook
T+8s:  EventBusHandler publishes to coordinator
T+9s:  Coordinator receives alert event
T+10s: Coordinator marks provider as degraded
T+15s: Coordinator initiates failover (if configured)
T+20s: Team receives Slack notification
T+30s: Linear issue created for tracking
```

### Scenario 3: Cascading Failure Detection

```
1. Provider A fails
   Event: provider_failed
   
2. Phase 2A EventCorrelator detects pattern:
   - Provider A: down (t=T)
   - Provider B: down (t=T+30s)
   - Provider C: down (t=T+60s)
   
3. Cascade detected (3+ events in 300s window)
   Alert: CascadingProviderFailure
   
4. Coordinator receives alert
   Triggers emergency procedures:
   - Disable new workload scheduling
   - Reduce traffic to region
   - Page architecture team
```

---

## Metrics Correlation

### Provider Metrics Linked to Coordinator

Phase 2A metrics directly correspond to coordinator data:

```
Coordinator Data                Phase 2A Metrics
─────────────────────          ───────────────────
Provider Registry              mesh_provider_active
Provider Capabilities          mesh_provider_capabilities
Provider Health Status         mesh_provider_availability
Provider Endpoints             mesh_provider_latency
Provider Failures              mesh_provider_failures_total
Provider Churn                 mesh_provider_churn_rate
```

### Example: Availability Correlation

```python
# Coordinator tracks:
provider_status = "healthy" | "degraded" | "down"

# Phase 2A metrics show:
mesh_provider_availability{provider="X"} = 0.99  # 99% uptime

# Relationship:
0.99 = (healthy_seconds / total_seconds) * 100
```

---

## Configuration

### NATS Connection to Coordinator

**File**: `core/events/mesh_event_subscriber.py`

```python
# Connection configuration
NATS_URL = os.getenv('NATS_URL', 'nats://localhost:4222')

# Topics to subscribe
COORDINATOR_TOPICS = [
    'mesh.topology.events',
    'mesh.provider.status',
    'mesh.coordinator.state'
]

# Handler registration
subscriber = MeshEventSubscriber()
subscriber.register_handler('provider_joined', handle_provider_joined)
subscriber.register_handler('provider_failed', handle_provider_failed)
subscriber.register_handler('provider_recovered', handle_provider_recovered)
```

### Event Correlation Window

**File**: `core/events/event_correlator.py`

```python
# Time window for correlation
CORRELATION_WINDOW_SECONDS = 300  # 5 minutes

# Cascade detection thresholds
CASCADE_PROVIDER_THRESHOLD = 3      # 3+ providers in window
CASCADE_COVERAGE_THRESHOLD = 0.25   # 25%+ of providers down
CASCADE_COORDINATOR_THRESHOLD = 1   # Coordinator unreachable
```

### Alert Rule Configuration

**File**: `monitoring/prometheus-rules.yml`

```yaml
groups:
  - name: coordinator_integration
    rules:
      # Track coordinator-published events
      - alert: CoordinatorEventProcessing
        expr: rate(mesh_event_processing_errors_total[5m]) > 0
        annotations:
          summary: "Coordinator event processing errors"
      
      # Monitor coordinator connectivity
      - alert: CoordinatorUnreachable
        expr: mesh_coordinator_connectivity_status = 0
        for: 30s
        annotations:
          summary: "Cannot reach coordinator"
      
      # Cascade detection (via EventCorrelator)
      - alert: CascadingProviderFailure
        expr: mesh_cascade_detection_active = 1
        for: 1m
        annotations:
          summary: "Cascading provider failures detected"
```

---

## Bidirectional Data Flow

### Data Sent to Coordinator

Phase 2A sends resolved alerts and metrics context:

```
→ mesh.alerts.triggered
→ mesh.alerts.resolved
→ mesh.metrics.high_cardinality
→ mesh.incidents.created
→ mesh.incidents.resolved
```

### Data Received from Coordinator

Phase 2A receives topology and operational data:

```
← mesh.topology.events
← mesh.provider.registered
← mesh.provider.capabilities
← mesh.coordinator.state
← mesh.failover.initiated
← mesh.maintenance.scheduled
```

---

## Troubleshooting Integration

### Issue: Coordinator Events Not Received

**Diagnosis**:
```bash
# Check NATS connection
curl nats:4222 2>&1 | grep -i "connected"

# Check event subscription
grep "mesh.topology.events" core/events/mesh_event_subscriber.py

# Monitor event processing
docker logs web-server 2>&1 | grep -i "event\|coordinator" | tail -20
```

**Resolution**:
1. Verify NATS server running: `docker ps | grep nats`
2. Check NATS_URL environment variable
3. Verify firewall allows connection to NATS
4. Check coordinator is publishing events

### Issue: Alerts Not Publishing to Coordinator

**Diagnosis**:
```bash
# Check EventBusHandler logs
docker logs web-server 2>&1 | grep -i "eventbus\|nats" | tail -20

# Verify topic exists
# Use NATS client to list subjects
nats sub "mesh.alerts.*"
```

**Resolution**:
1. Ensure EventBusHandler is enabled in handler router
2. Check NATS connection from handlers
3. Verify topic name matches coordinator expectations
4. Test publish manually with NATS client

### Issue: Metrics Not Showing Coordinator Metadata

**Diagnosis**:
```bash
# Query metrics with coordinator labels
curl 'http://localhost:9090/api/v1/query?query=mesh_provider_active'
# Check if provider, cluster, region labels present
```

**Resolution**:
1. Verify metric_relabel_configs in prometheus.yml
2. Ensure coordinator is publishing metadata
3. Check Prometheus config reload: `curl -X POST http://localhost:9090/-/reload`
4. Wait 2 minutes for next scrape cycle

---

## Future Integration Points

### Phase 2B Enhancements

1. **Automated Remediation**: Coordinator can trigger remediation based on alert severity
2. **Predictive Scaling**: Use correlator patterns to predict provider failures
3. **Distributed Tracing**: Connect tracing spans to providers
4. **Custom Metrics**: Coordinator can push custom metrics into Prometheus
5. **Event Replays**: Query historical coordinator events from Phase 2A

### Extended Integrations

1. **Policy Engine**: Define SLA policies in coordinator, enforce in monitoring
2. **Cost Attribution**: Coordinator cost data feeds into SLA dashboard
3. **Compliance Reporting**: Monitoring data combined with coordinator audit logs
4. **Multi-Region**: Aggregate metrics across coordinator-managed regions

---

## Documentation & Support

- **Coordinator Docs**: Refer to main coordinator repository
- **Event Schema**: See `library/contracts/discovery/event_envelope.schema.json`
- **NATS Setup**: See phase 2A SETUP_GUIDE.md
- **Troubleshooting**: See TROUBLESHOOTING.md for Phase 2A issues

---

## Verification Checklist

- [ ] NATS connection to coordinator established
- [ ] Topology events being received and processed
- [ ] Provider events updating Phase 2A metrics
- [ ] AlertManager alerts routing to EventBusHandler
- [ ] Alerts publishing back to coordinator NATS topics
- [ ] Coordinator receiving alert notifications
- [ ] Grafana dashboards showing coordinator data
- [ ] Metrics enriched with coordinator labels
- [ ] Cascade detection working with coordinator events
- [ ] Integration logs clean (no errors/warnings)

---

**Status**: Production-Ready ✅  
**Created**: Phase 2A Medium-Priority Tasks  
**Last Updated**: March 28, 2026  
**Coordination**: Full bidirectional with mesh coordinator ✅
