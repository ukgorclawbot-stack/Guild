# Phase 2A Integration Strategy: Mesh-Swarm-Hive Observability

**Date**: March 27, 2026  
**Scope**: Unified integration layer for visibility, API webhooks, and metrics automation  
**Time Estimate**: 6-8 hours (can be broken into 2-3 sessions)  
**Deployment Target**: Dual-path compatible (Docker Compose + Kubernetes)

---

## Executive Summary

This document outlines a **best-practice hybrid approach** to integrate the Mesh-Swarm-Hive distributed system with the monitoring stack created in Phase 1.5. The strategy focuses on:

1. **Visibility**: Enhanced Grafana dashboards showing mesh topology
2. **API Integration**: Unified webhook handler for AlertManager + Linear + custom events
3. **Metrics Automation**: Bridge between Prometheus metrics and cost analytics

The implementation reuses existing infrastructure (notification_system, mesh_cost_analytics, NATS event bus) while adding minimal new components.

---

## Part 1: Webhook Architecture Analysis

### Existing Infrastructure

#### Current: notification_system.py (183 lines)
```python
# Location: core/notification_system.py
# Supports: Email, Webhook, SMS, Slack, In-app, Log
# Key method: _send_webhook(channel_config, notification)
```

**Strengths**:
- ✅ Multi-channel support
- ✅ Notification level hierarchy (INFO → CRITICAL)
- ✅ Metadata support for context
- ✅ Flexible channel configuration

**Limitations**:
- ❌ Doesn't understand AlertManager format
- ❌ No tenant/routing awareness
- ❌ No event envelope support (NATS integration)

#### Current: LinearWebhookHandler (Location: core/linear_webhook.py)
```python
# Endpoint: /webhook/execute (POST)
# Receives: Linear webhook envelope with kind, topic, message_id, trace_id
# Routes by: topic (task_update, issue_create, etc.)
```

**Strengths**:
- ✅ Proper envelope handling
- ✅ Topic-based routing
- ✅ WebSocket broadcast integration
- ✅ Trace ID / correlation support

**Limitations**:
- ❌ Designed for Linear events only
- ❌ No AlertManager understanding
- ❌ No metric-driven decisions

#### AlertManager Webhook Format (from monitoring/alertmanager.yml)
```yaml
# Current setup:
# - Slack webhook direct integration
# - No custom webhook handler
# - Minimal routing rules

global:
  slack_api_url: $SLACK_WEBHOOK_URL

route:
  receiver: 'mesh-alerts'
  group_by: ['alertname', 'instance']
  group_wait: 10s
  group_interval: 10s
  repeat_interval: 12h

receivers:
- name: 'mesh-alerts'
  slack_configs:
  - channel: '#monitoring'
    title: 'Alert: {{ .GroupLabels.alertname }}'
```

### Best-Practice Pattern: Unified Webhook Adapter

**Industry Standard**: API Gateway pattern with normalized payloads

**Concept**:
```
Input Formats (AlertManager, Linear, Custom)
    ↓
Unified Adapter (normalize to common schema)
    ↓
Routing Engine (by severity, topic, labels)
    ↓
Output Handlers (Slack, Webhook, Email, Metrics)
```

### Recommended Hybrid Approach

**CREATE: core/webhook/unified_adapter.py** (new file)

```python
# Unified Webhook Adapter - bridges all webhook formats
class AlertEnvelope:
    """Normalized alert/event format"""
    kind: str                    # "alert", "event", "notification"
    topic: str                   # "mesh.coordinator.down", "task.update"
    severity: str                # "critical", "warning", "info"
    source: str                  # "alertmanager", "linear", "mesh"
    message: str                 # Human-readable
    labels: Dict[str, str]       # Context data
    trace_id: str                # For correlation
    timestamp: float             # Unix seconds
    
    @staticmethod
    def from_alertmanager(payload: Dict) -> AlertEnvelope:
        """Convert AlertManager webhook to normalized format"""
        # Maps: status → severity, labels → labels, etc.
        
    @staticmethod
    def from_linear(payload: Dict) -> AlertEnvelope:
        """Convert Linear webhook to normalized format"""
        
    @staticmethod
    def from_mesh_event(event: Dict) -> AlertEnvelope:
        """Convert NATS mesh event to normalized format"""


class UnifiedWebhookRouter:
    """Routes normalized webhooks to handlers"""
    
    async def route(envelope: AlertEnvelope):
        # Decision logic:
        # 1. Check severity → routing rules
        # 2. Check topic → handler mapping
        # 3. Check labels → filtering rules
        # 4. Send to: notification_system, metrics, event_bus
```

**EXTEND: core/notification_system.py** (modify existing)

```python
# Add methods:
- send_normalized(envelope: AlertEnvelope) → routes to all channels
- send_with_routing(envelope, routing_rules) → conditional routing
- add_envelope_metadata(envelope) → enriches with context
```

**CREATE: core/webhook/handlers.py** (new file)

```python
# Handler implementations:
class SlackHandler:
    async def send(envelope: AlertEnvelope) → post to Slack

class MetricsHandler:
    async def send(envelope: AlertEnvelope) → increment Prometheus counters
    
class EventBusHandler:
    async def send(envelope: AlertEnvelope) → publish to NATS

class LinearForwarder:
    async def send(envelope: AlertEnvelope) → forward to Linear API
```

**ENDPOINT: POST /webhook/unified** (new route)

```python
@app.post("/webhook/unified")
async def unified_webhook(payload: Dict):
    # Auto-detect format
    envelope = detect_and_convert(payload)
    
    # Route based on rules
    await router.route(envelope)
    
    return {"status": "received", "trace_id": envelope.trace_id}
```

### Implementation Strategy

**Phase 2A.1 - Webhook Unification (1 hour)**

```
Step 1: Create AlertEnvelope dataclass + converters
  - core/webhook/unified_adapter.py
  - Implement: from_alertmanager, from_linear, from_mesh_event
  - Add: format detection logic

Step 2: Create UnifiedWebhookRouter
  - core/webhook/router.py
  - Implement: route() with conditional logic
  - Add: rules engine for topic/severity/label matching

Step 3: Create endpoint
  - Modify: core/main.py or api_server.py
  - Add: POST /webhook/unified
  - Wire: router to notification_system

Step 4: Configure AlertManager
  - Modify: monitoring/alertmanager.yml
  - Add: webhook_configs pointing to /webhook/unified
  - Keep: Slack as fallback
```

**Benefits**:
- ✅ Reuses notification_system (no duplication)
- ✅ Compatible with existing LinearWebhookHandler patterns
- ✅ Extensible for future webhook types
- ✅ Trace ID correlation for debugging
- ✅ Decouples input format from output handlers

---

## Part 2: Metrics Aggregation & Mesh Discovery

### Existing Infrastructure

#### Current: mesh_cost_analytics.py (700+ lines)
```python
# Tracks:
- operational_cost: cost per operation
- sla_metrics: success rate, latency SLAs
- resource_utilization: CPU, memory, I/O
- budget_constraints: spending limits

# Methods:
- compute_cost_per_operation()
- check_sla_compliance()
- predict_costs()
```

#### Current: mesh_metrics.py (292 lines)
```python
# Metrics collected:
- mesh_coordinator_up (gauge)
- mesh_coordinator_total_entries (gauge)
- mesh_directory_requests_total (counter)
- mesh_directory_lookup_latency_seconds (histogram)
- ... 10 more metrics

# No connection to cost_analytics yet
```

#### Missing: Mesh Topology Metrics
```
Not currently tracked:
- Providers per capability
- Capability advertising success rate
- Cross-hive consensus lag
- Provider heartbeat failures
- Advertisement refresh failures
- Capability TTL violations
```

### Best-Practice Pattern: Metrics Hub

**Industry Standard**: Metrics aggregation with unified export format

**Concept**:
```
Source 1: MeshCoordinatorMetrics (requests, latency, errors)
Source 2: MeshCostAnalytics (costs, SLA, budget)
Source 3: MeshTopologyMetrics (providers, capabilities, health)
    ↓
Aggregator Hub (normalize + combine)
    ↓
Prometheus (export via /metrics)
Grafana (visualize)
Webhooks (trigger on thresholds)
```

### Recommended Hybrid Approach

**EXTEND: core/mesh_metrics.py** (add ~100 lines)

```python
class MeshTopologyMetrics:
    """Track mesh topology and discovery health"""
    
    # New metrics:
    providers_by_capability = Gauge(
        'mesh_providers_by_capability',
        'Number of providers for each capability',
        labelnames=['capability_id']
    )
    
    advertisements_success_rate = Gauge(
        'mesh_advertisements_success_rate',
        'Percentage of successful advertisements',
        labelnames=['hive_id']
    )
    
    consensus_lag_events = Gauge(
        'mesh_consensus_lag_events',
        'Number of unprocessed consensus events',
        labelnames=['coordinator_id']
    )
    
    capability_churn_rate = Counter(
        'mesh_capability_churn_total',
        'Total capability registrations/deregistrations',
        labelnames=['operation']  # 'register', 'deregister', 'expire'
    )
    
    heartbeat_failures_total = Counter(
        'mesh_heartbeat_failures_total',
        'Provider heartbeat failures',
        labelnames=['provider_key', 'failure_reason']
    )
    
    # Methods:
    def update_topology_from_coordinator(coordinator):
        # Extract: providers per capability, capability count
        # Update: all topology metrics
        
    def mark_advertisement_success(hive_id, count):
        # Track: advertisement success rates
        
    def record_consensus_lag(coordinator_id, lag_count):
        # Track: consensus state lag
```

**CREATE: core/metrics/hub.py** (new file)

```python
class MetricsHub:
    """Unified metrics aggregation for all sources"""
    
    def __init__(self):
        self.coordinator_metrics = MeshCoordinatorMetrics()
        self.topology_metrics = MeshTopologyMetrics()
        self.cost_metrics = self._create_cost_metrics()
        self.registry = CollectorRegistry()
        
    def _create_cost_metrics(self):
        """Create Prometheus metrics for cost_analytics"""
        return {
            'cost_per_operation': Gauge(
                'mesh_cost_per_operation_usd',
                'Estimated cost per operation'
            ),
            'sla_compliance': Gauge(
                'mesh_sla_compliance_percent',
                'SLA compliance percentage',
                labelnames=['sla_type']  # latency, availability, error_rate
            ),
            'budget_remaining': Gauge(
                'mesh_budget_remaining_usd',
                'Remaining monthly budget'
            ),
            'projected_overrun': Gauge(
                'mesh_projected_budget_overrun_usd',
                'Projected budget overrun if current trend continues'
            ),
        }
        
    async def update_all_metrics(self, coordinator, cost_analyzer):
        """Refresh all metrics from live sources"""
        # Update topology metrics from coordinator state
        self.topology_metrics.update_topology_from_coordinator(coordinator)
        
        # Update cost metrics from analyzer
        cost_stats = cost_analyzer.get_current_stats()
        self.cost_metrics['cost_per_operation'].set(
            cost_stats['current_cost_per_op']
        )
        self.cost_metrics['sla_compliance'].labels(
            sla_type='latency'
        ).set(cost_stats['latency_sla_compliance'])
        
        # etc.
        
    def generate_prometheus(self):
        """Export all metrics in Prometheus format"""
        # Combine: all collectors into single output
```

**CREATE: core/mesh/topology_detector.py** (new file)

```python
class MeshTopologyDetector:
    """Discovers and tracks mesh topology changes"""
    
    async def scan_coordinator(self, coordinator):
        """Extract topology from coordinator state"""
        return {
            'providers_by_capability': {
                'capability_id': ['provider1', 'provider2'],
                ...
            },
            'healthy_providers': count,
            'total_capabilities': count,
            'capability_churn': {
                'registered_last_minute': count,
                'expired_last_minute': count,
            },
        }
        
    async def track_changes(self, prev_state, current_state):
        """Detect and record topology changes"""
        for capability_id in current_state['providers_by_capability']:
            prev_count = len(prev_state.get('providers_by_capability', {})
                                      .get(capability_id, []))
            curr_count = len(current_state['providers_by_capability']
                                        [capability_id])
            
            if prev_count != curr_count:
                # Record churn
                delta = curr_count - prev_count
                if delta > 0:
                    metrics.capability_churn_rate.labels(
                        operation='register'
                    ).inc(delta)
                else:
                    metrics.capability_churn_rate.labels(
                        operation='deregister'
                    ).inc(-delta)
```

### Implementation Strategy

**Phase 2A.2 - Metrics Aggregation (1.5 hours)**

```
Step 1: Extend MeshCoordinatorMetrics
  - Add: MeshTopologyMetrics class (40 lines)
  - Add: Methods to update topology (30 lines)
  - Update: __init__ to include new metrics (10 lines)

Step 2: Create MetricsHub
  - core/metrics/hub.py (80 lines)
  - Aggregate: all metric sources
  - Implement: update_all_metrics() to sync state
  - Export: combined Prometheus format

Step 3: Create TopologyDetector
  - core/mesh/topology_detector.py (60 lines)
  - Track: provider churn, capability changes
  - Record: changes to metrics

Step 4: Integrate with endpoint
  - Modify: /metrics endpoint in API
  - Call: hub.update_all_metrics()
  - Export: combined output

Step 5: Wire to cost_analytics
  - Modify: cost_analyzer initialization
  - Pass: cost metrics to hub
  - Sync: with metrics collection loop
```

**Benefits**:
- ✅ Reuses existing MeshCoordinatorMetrics
- ✅ Integrates cost_analytics (no new cost system)
- ✅ Adds topology visibility without breaking changes
- ✅ Metrics drive webhook triggers (see Part 3)

---

## Part 3: Event-to-Webhook Bridge (NATS → AlertManager)

### Existing Infrastructure

#### Current: NATS Event Publishing (core/comm/nats_publisher.py)
```python
# Methods:
- try_publish(module_id, event_type, envelope)
- publish(module_id, event_type, envelope)

# Envelope format: (from Library/contracts/events/event_envelope.schema.json)
{
  "kind": "event",
  "topic": "mesh.capability.registered",
  "message_id": "uuid",
  "trace_id": "uuid",
  "emitted_utc": "2026-03-27T17:00:00Z",
  "version": "1",
  "payload": {...}
}
```

#### Missing: Event Subscription & Webhook Generation
```
Currently:
- Events published to NATS
- AlertManager only watches Prometheus metrics
- No connection between NATS events and webhooks
```

### Best-Practice Pattern: Event-Driven Alerting

**Industry Standard**: Event stream processor with rule engine

**Concept**:
```
NATS Event Stream
    ↓
Event Processor (filter, aggregate)
    ↓
Rule Engine (threshold checks, correlation)
    ↓
Webhook Generator (create AlertManager-compatible alerts)
    ↓
AlertManager / Notification System
```

### Recommended Hybrid Approach

**CREATE: core/events/alert_generator.py** (new file)

```python
class EventAlertGenerator:
    """Converts mesh events to alerts for AlertManager"""
    
    # Rule definitions (can be config-driven)
    RULES = {
        'mesh.capability.register_failed': {
            'severity': 'warning',
            'threshold': 3,  # 3+ failures per minute
            'alert_name': 'MeshAdvertisementFailures',
        },
        'mesh.provider.heartbeat_timeout': {
            'severity': 'critical',
            'threshold': 1,
            'alert_name': 'MeshProviderDown',
        },
        'mesh.consensus.lag_high': {
            'severity': 'warning',
            'threshold': 100,  # 100+ unprocessed events
            'alert_name': 'MeshConsensusBehind',
        },
    }
    
    async def process_event(self, event: Dict):
        """Convert event to alert if it matches rules"""
        if event['topic'] not in self.RULES:
            return None
            
        rule = self.RULES[event['topic']]
        
        # Check threshold
        count = await self._get_event_count(
            event['topic'],
            window_seconds=60
        )
        
        if count >= rule['threshold']:
            # Generate alert
            alert = {
                'labels': {
                    'alertname': rule['alert_name'],
                    'severity': rule['severity'],
                    'source': 'mesh_event',
                    'topic': event['topic'],
                },
                'annotations': {
                    'summary': f"{rule['alert_name']}: {count} events",
                    'trace_id': event['trace_id'],
                },
            }
            
            # Send to AlertManager
            await self._send_to_alertmanager(alert)
            return alert
            
    async def subscribe_to_events(self):
        """Subscribe to NATS event stream"""
        # Use: nats_publisher to listen for events
        # Call: process_event() for each
```

**CREATE: core/events/event_correlator.py** (new file)

```python
class EventCorrelator:
    """Correlates events for multi-source alerting"""
    
    def __init__(self, window_seconds=60):
        self.events = collections.deque()  # Recent events
        self.window = window_seconds
        
    def add_event(self, event):
        """Add event and check for correlated alerts"""
        self.events.append(event)
        
        # Check for patterns:
        # - Multiple providers failing simultaneously
        # - Coordinator lag + high error rate
        # - Consensus failures + advertisements failing
        
        alerts = self._detect_patterns()
        return alerts
        
    def _detect_patterns(self):
        """Find correlated issues"""
        alerts = []
        
        # Pattern 1: Cascade failure
        provider_failures = self._count_by_type(
            'mesh.provider.heartbeat_timeout'
        )
        if provider_failures > 3:
            alerts.append({
                'name': 'MeshCascadeFailure',
                'severity': 'critical',
                'count': provider_failures,
            })
            
        # Pattern 2: Consensus + Advertisement correlation
        consensus_lag = self._get_recent('mesh.consensus.lag_high')
        ad_failures = self._get_recent('mesh.capability.register_failed')
        if consensus_lag and ad_failures:
            alerts.append({
                'name': 'MeshLeaderFollowerDivergence',
                'severity': 'critical',
            })
            
        return alerts
```

**EXTEND: core/notification_system.py** (add ~30 lines)

```python
# Add method:
async def send_alert_to_alertmanager(alert_dict):
    """Send alert directly to AlertManager API"""
    response = await httpx.post(
        f"{self.alertmanager_url}/api/v1/alerts",
        json=[alert_dict]
    )
    return response.status_code == 200
```

### Implementation Strategy

**Phase 2A.3 - Event-to-Webhook Bridge (1 hour)**

```
Step 1: Create EventAlertGenerator
  - core/events/alert_generator.py (60 lines)
  - Define: rule mappings
  - Implement: process_event()

Step 2: Create EventCorrelator
  - core/events/event_correlator.py (40 lines)
  - Implement: pattern detection (simple version)

Step 3: Create NATS subscriber
  - core/events/mesh_event_subscriber.py (50 lines)
  - Subscribe to: NATS mesh events
  - Route to: AlertGenerator + Correlator

Step 4: Wire to AlertManager
  - Modify: notification_system.py
  - Add: send_alert_to_alertmanager()
  - Update: alertmanager config with event source

Step 5: Configuration
  - Create: config/event_to_alert_rules.yaml
  - Define: thresholds, rule mappings
  - Allow: runtime reload
```

**Benefits**:
- ✅ Reuses NATS event infrastructure
- ✅ Integrates with AlertManager API
- ✅ Enables complex alerting (correlation, patterns)
- ✅ No external dependencies needed

---

## Part 4: Grafana Dashboards for Mesh Topology

### Current State
```
Existing dashboards (monitoring/grafana-provisioning/):
- Basic coordinator metrics (9 panels)
- No mesh topology visualization
- No cost tracking
- No cross-hive consensus view
```

### Recommended Additions

**CREATE: monitoring/grafana-provisioning/dashboards/mesh-topology.json**

```json
{
  "title": "Mesh Topology & Discovery",
  "panels": [
    {
      "title": "Providers by Capability",
      "type": "graph",
      "targets": [
        {
          "expr": "mesh_providers_by_capability"
        }
      ]
    },
    {
      "title": "Advertisement Success Rate",
      "type": "gauge",
      "targets": [{"expr": "mesh_advertisements_success_rate"}]
    },
    {
      "title": "Capability Churn (Last Hour)",
      "type": "stat",
      "targets": [
        {"expr": "rate(mesh_capability_churn_total[1h])"}
      ]
    },
    {
      "title": "Consensus Lag Events",
      "type": "heatmap",
      "targets": [{"expr": "mesh_consensus_lag_events"}]
    },
    {
      "title": "Provider Health Distribution",
      "type": "piechart",
      "targets": [
        {"expr": "count(mesh_coordinator_up == 1)"},
        {"expr": "count(mesh_coordinator_up == 0)"}
      ]
    },
    {
      "title": "Heartbeat Failure Trends",
      "type": "graph",
      "targets": [
        {"expr": "rate(mesh_heartbeat_failures_total[5m])"}
      ]
    }
  ]
}
```

---

## Part 5: Deployment Configuration (Docker Compose + K8s)

### Docker Compose Setup

**MODIFY: monitoring/docker-compose.yml**

```yaml
services:
  # ... existing services ...
  
  # Add: API server with webhook integration
  mesh-api:
    image: python:3.11-slim
    volumes:
      - ./core:/app/core
      - ./monitoring:/app/monitoring
    ports:
      - "8001:8001"
    environment:
      - NATS_URL=nats://nats:4222
      - ALERTMANAGER_URL=http://alertmanager:9093
      - SLACK_WEBHOOK_URL=${SLACK_WEBHOOK_URL}
    command: python -m core.api_server
    depends_on:
      - prometheus
      - alertmanager
```

### Kubernetes-Ready Patterns

**CREATE: k8s/helm/monitoring/values.yaml**

```yaml
# Configuration works for both Docker Compose and K8s
coordinator:
  replicas: 1
  image: mesh-coordinator:latest
  metrics:
    enabled: true
    port: 8000
    
api:
  replicas: 2  # More than 1 in K8s
  image: mesh-api:latest
  webhooks:
    alertmanager: /webhook/unified
    enabled: true
    
prometheus:
  retention: 30d  # Configurable per environment
  scrapeInterval: 15s
  
alertmanager:
  replicas: 3  # HA in K8s
  config: {{ .Values.alertmanagerConfig }}
```

**CREATE: k8s/helm/monitoring/templates/mesh-api-deployment.yaml**

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: mesh-api
spec:
  replicas: {{ .Values.api.replicas }}
  selector:
    matchLabels:
      app: mesh-api
  template:
    metadata:
      labels:
        app: mesh-api
    spec:
      containers:
      - name: mesh-api
        image: {{ .Values.api.image }}
        ports:
        - containerPort: 8001
        env:
        - name: NATS_URL
          value: nats://nats:4222
        - name: ALERTMANAGER_URL
          value: http://alertmanager:9093
        livenessProbe:
          httpGet:
            path: /health
            port: 8001
          initialDelaySeconds: 10
          periodSeconds: 10
```

---

## Implementation Roadmap

### Phase 2A Execution Plan

**Session 1 (2 hours): Webhook Unification + API Setup**
```
1. Create core/webhook/unified_adapter.py (45 min)
2. Create core/webhook/router.py (30 min)
3. Create core/webhook/handlers.py (30 min)
4. Add POST /webhook/unified endpoint (15 min)
```

**Session 2 (2 hours): Metrics & Topology**
```
1. Extend core/mesh_metrics.py (45 min)
2. Create core/metrics/hub.py (45 min)
3. Create core/mesh/topology_detector.py (30 min)
```

**Session 3 (2 hours): Events & Alerts**
```
1. Create core/events/alert_generator.py (45 min)
2. Create core/events/event_correlator.py (30 min)
3. Create NATS subscriber (30 min)
4. Integration testing (15 min)
```

**Session 4 (1-2 hours): Dashboards & Deployment**
```
1. Create Grafana mesh-topology dashboard (45 min)
2. Create K8s Helm templates (45 min)
3. Configuration & documentation (30 min)
```

**Total: 6-8 hours across 3-4 sessions**

---

## Next Steps

### Option 1: Implement Immediately
If you're ready to start, I can begin with **Session 1 (Webhook Unification)**:
- Create the files with production-ready code
- Set up integration tests
- Create a PR

### Option 2: Clarify Requirements
Before implementing, you might want to:
- Review the architecture diagrams
- Decide on specific rule thresholds
- Determine K8s deployment environment (Minikube vs cloud)

### Option 3: Start Smaller
Focus on just one part first:
- **Just webhooks** (2 hours) - immediate alerting improvements
- **Just metrics** (2 hours) - visibility improvements
- **Just topology dashboard** (1 hour) - quick win

---

## Validation & Testing

### Integration Tests (to write with implementation)
```python
# Test 1: AlertManager webhook → Unified adapter
def test_alertmanager_to_unified():
    payload = {...}  # Real AlertManager alert
    envelope = AlertEnvelope.from_alertmanager(payload)
    assert envelope.severity == 'critical'
    
# Test 2: Event → Alert conversion
def test_event_to_alert():
    event = {...}  # Mesh event
    alert = EventAlertGenerator.process_event(event)
    assert alert is not None
    
# Test 3: Metrics aggregation
def test_metrics_hub():
    hub = MetricsHub()
    await hub.update_all_metrics(coordinator, cost_analyzer)
    metrics = hub.generate_prometheus()
    assert 'mesh_cost_per_operation_usd' in metrics
```

---

## Success Criteria

✅ **Webhook Unification**: AlertManager alerts reach Slack within 60s  
✅ **Metrics Aggregation**: All topology metrics present in Prometheus  
✅ **Event Bridge**: NATS events trigger AlertManager alerts  
✅ **Dashboards**: Mesh topology visible in Grafana  
✅ **Deployment**: Configuration works for both Docker Compose and K8s  

---

## Questions Before Proceeding

I'm ready to implement. Do you want me to:

1. **Start with Session 1** (Webhook Unification) - Create the code files?
2. **Create a PR/Branch** first for code review before implementation?
3. **Adjust any of the patterns** - different approach to webhooks, metrics, etc?
4. **Focus on a specific part** first (webhooks, metrics, or topology)?

Let me know and I'll begin!
