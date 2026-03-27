# AaroneousAutomationSuite - Quick Reference & Integration Guide

## TL;DR - 5 Key Patterns

### 1. Unified Webhook Adapter
**Use when:** Handling webhooks from multiple sources (Linear, AlertManager, custom)

```python
from core.webhook.unified_adapter import UnifiedWebhookAdapter, WebhookEnvelope

adapter = UnifiedWebhookAdapter()

# Register inbound handler
async def handle_alert(envelope: WebhookEnvelope):
    await send_notification(envelope.payload)

adapter.register_inbound("alertmanager", handle_alert)

# Register outbound endpoint
from core.webhook.unified_adapter import WebhookEndpoint
endpoint = WebhookEndpoint(
    id="slack-alerts",
    url="https://hooks.slack.com/services/...",
    secret="webhook_secret_here"
)
adapter.register_outbound(endpoint)

# Handle inbound
result = await adapter.handle_inbound(
    payload=request.json(),
    signature=request.headers.get("X-Signature"),
    source="alertmanager"
)

# Send outbound
await adapter.send_webhook("slack-alerts", webhook_envelope)
```

---

### 2. Metrics Aggregator
**Use when:** Consolidating metrics from multiple systems into single /metrics endpoint

```python
from core.metrics.aggregator import (
    init_metrics_aggregator,
    MeshMetricsCollector,
    GameAutomationCollector,
    CostAnalyticsCollector
)

# Initialize at startup
aggregator = init_metrics_aggregator()

# Register existing metrics systems
aggregator.register_collector("mesh", MeshMetricsCollector(mesh_metrics))
aggregator.register_collector("game", GameAutomationCollector(game_telemetry))
aggregator.register_collector("cost", CostAnalyticsCollector(cost_engine))

# Expose endpoint
@app.get("/metrics")
async def metrics():
    return aggregator.generate_prometheus()

@app.get("/metrics/health")
async def metrics_health():
    return aggregator.get_metric_health()
```

---

### 3. Event-to-Webhook Sink
**Use when:** Forward EventBus events to webhook endpoints

```python
from core.event_sinks.webhook_sink import WebhookEventSink
from core.webhook.unified_adapter import UnifiedWebhookAdapter

webhook_adapter = UnifiedWebhookAdapter()
webhook_sink = WebhookEventSink(
    webhook_adapter,
    event_type_filter=["alert.triggered", "metric.anomaly"]
)

event_bus.add_sink(webhook_sink)

# Now all matching events auto-forward to registered webhooks
```

---

### 4. Metrics-to-Cost Bridge
**Use when:** Attributing metrics to costs, tracking budgets

```python
from core.metrics.cost_bridge import MetricsToCostBridge

bridge = MetricsToCostBridge(metrics_aggregator, cost_engine)

# Register cost attribution rules
bridge.register_attribution_rule(
    metric_name="mesh_bandwidth_bytes",
    cost_per_unit=0.0001,  # $/byte
    unit="bytes",
    category="network"
)

# Set budget thresholds
bridge.set_budget_threshold("provider-1", monthly_budget=5000.0)

# Check for overages
overages = bridge.check_budget_overages()
# → {"provider-1": {"overage_amount": 250.50, ...}}
```

---

### 5. Configuration-Driven Deployment
**Use when:** Supporting Docker Compose and Kubernetes with same configs

```bash
# Development (Docker)
export AAS_INSTANCE_ID=aas-dev
export PROMETHEUS_RETENTION_DAYS=7
docker-compose -f deployment/docker-compose.yml up -d

# Production (Kubernetes)
kubectl apply -k deployment/kustomize/overlays/prod

# Environment overrides
cat deployment/config/prod.env | grep PROMETHEUS_RETENTION_DAYS
# → PROMETHEUS_RETENTION_DAYS=100
```

---

## File Locations & Quick Navigation

### Core Infrastructure
| Module | Purpose | File | Lines |
|--------|---------|------|-------|
| **Notification** | Multi-channel notifications | `core/notification_system.py` | 383 |
| **Linear Webhook** | Linear.app webhook handler | `core/linear_webhook.py` | 336 |
| **Alert Manager** | Rule-based alerting | `core/optimization/alert_manager.py` | 101 |
| **Event Bus** | Universal event envelope | `core/event_bus.py` | 313 |
| **NATS Bridge** | NATS ↔ EventBus bridge | `core/comm/nats_event_bridge.py` | 238 |

### Metrics & Telemetry
| Module | Purpose | File | Lines |
|--------|---------|------|-------|
| **Mesh Metrics** | Prometheus metrics | `core/mesh_metrics.py` | 291 |
| **Game Telemetry** | Automation telemetry | `core/game_automation/telemetry.py` | 90 |
| **Cost Analytics** | Provider cost tracking | `core/mesh_cost_analytics.py` | 513 |
| **Hive Metrics** | Reliability metrics | `kernel/reliability/metrics.py` | 698 |

### Deployment
| File | Purpose |
|------|---------|
| `docker-compose.nats.yml` | NATS server |
| `docker-compose.observability.yml` | Prometheus + Grafana + AlertManager |
| `docker-compose.jetstream.yml` | NATS JetStream cluster |
| `docker-compose.jetstream-minimal.yml` | Single-node JetStream |

---

## Common Integration Scenarios

### Scenario 1: Forward AlertManager Alerts to Slack
**Goal:** When AlertManager fires alert, send to Slack webhook

```python
# 1. Initialize webhook adapter
webhook_adapter = UnifiedWebhookAdapter()

# 2. Register Slack endpoint
from core.webhook.unified_adapter import WebhookEndpoint, WebhookSignatureAlgorithm
slack_endpoint = WebhookEndpoint(
    id="slack-critical",
    url="https://hooks.slack.com/services/YOUR/WEBHOOK/URL",
    algorithm=WebhookSignatureAlgorithm.NONE,  # Slack doesn't use signatures
)
webhook_adapter.register_outbound(slack_endpoint)

# 3. Add webhook sink to event bus
from core.event_sinks.webhook_sink import WebhookEventSink
webhook_sink = WebhookEventSink(
    webhook_adapter,
    event_type_filter=["alert.triggered"]
)
event_bus.add_sink(webhook_sink)

# 4. AlertManager publishes event
await event_bus.publish(
    event_type="alert.triggered",
    payload={
        "alert_name": "HighCPU",
        "severity": "critical",
        "value": 95.5
    }
)
# → Automatically sent to Slack!
```

---

### Scenario 2: Track Provider Costs & Alert on Overage
**Goal:** Monitor mesh provider costs, alert when exceeding budget

```python
# 1. Initialize bridge
from core.metrics.cost_bridge import MetricsToCostBridge
bridge = MetricsToCostBridge(metrics_aggregator, cost_engine)

# 2. Define cost attribution rules
bridge.register_attribution_rule(
    metric_name="mesh_cpu_usage_seconds",
    cost_per_unit=0.0001,  # $/second
    unit="seconds",
    category="compute"
)
bridge.register_attribution_rule(
    metric_name="mesh_bandwidth_bytes",
    cost_per_unit=0.0001,  # $/byte
    unit="bytes",
    category="network"
)

# 3. Set budget threshold
bridge.set_budget_threshold("provider-prod", monthly_budget=10000.0)

# 4. Run periodic check (in background task)
async def check_budgets():
    overages = bridge.check_budget_overages()
    
    if overages:
        alert_envelope = bridge.create_budget_alert_envelope()
        await event_bus.publish(
            event_type="cost.budget_exceeded",
            payload=alert_envelope.payload
        )
        # → Triggers webhook sink → Slack/email/etc

# 5. Add to task scheduler
scheduler.add_job(check_budgets, 'interval', hours=1)
```

---

### Scenario 3: Unify Metrics from Multiple Systems
**Goal:** Single /metrics endpoint exposes Mesh + Game + Cost metrics

```python
# 1. Initialize aggregator
from core.metrics.aggregator import init_metrics_aggregator
aggregator = init_metrics_aggregator()

# 2. Register existing systems (no changes needed)
aggregator.register_collector("mesh", MeshMetricsCollector(mesh_metrics))
aggregator.register_collector("game", GameAutomationCollector(game_telemetry))
aggregator.register_collector("cost", CostAnalyticsCollector(cost_engine))

# 3. Expose endpoint
@app.get("/metrics")
async def metrics_endpoint():
    return aggregator.generate_prometheus()

# Prometheus scrapes:
# GET /metrics
# 
# mesh_coordinator_up 1
# mesh_directory_requests_total{operation="lookup",status="success"} 1234
# game_automation_actions_total 5600
# game_automation_success_rate 0.98
# mesh_cost_total_providers 5
# mesh_cost_total_tracked_dollars 12500.50
```

---

### Scenario 4: Receive Linear Webhooks & Sync
**Goal:** Real-time sync when Linear issues change

```python
# 1. Initialize adapter
adapter = UnifiedWebhookAdapter()

# 2. Register Linear handler
async def handle_linear(envelope: WebhookEnvelope):
    if envelope.type == "Issue.create":
        await sync_manager.create_issue(envelope.payload)
    elif envelope.type == "Issue.update":
        await sync_manager.update_issue(envelope.payload)

adapter.register_inbound("linear", handle_linear)

# 3. Expose webhook endpoint
@app.post("/webhook/linear")
async def receive_linear(request: Request):
    payload = await request.json()
    signature = request.headers.get("Linear-Signature")
    
    result = await adapter.handle_inbound(
        payload=payload,
        signature=signature,
        source="linear"
    )
    
    return result

# 4. Linear sends webhook to:
# POST http://localhost:8080/webhook/linear
# Headers: Linear-Signature: sha256=...
# Body: {"type": "Issue.create", "data": {...}}
```

---

### Scenario 5: Deploy Same Stack to Docker & Kubernetes
**Goal:** Use same configs for Docker (dev) and K8s (prod)

```bash
# Step 1: Create shared config
cat deployment/config/base.env
# AAS_NATS_URL=nats://nats-server:4222
# PROMETHEUS_RETENTION_DAYS=100
# GRAFANA_ADMIN_PASSWORD=...

# Step 2: Development - Docker
docker-compose -f deployment/docker-compose.yml up -d

# Step 3: Production - Kubernetes
kubectl apply -k deployment/kustomize/overlays/prod

# Configuration is shared, only deployment target changes
```

---

## Testing Examples

### Test Webhook Signature Verification
```python
import hmac
import hashlib
import json

def test_linear_webhook_signature():
    from core.webhook.unified_adapter import UnifiedWebhookAdapter
    
    adapter = UnifiedWebhookAdapter()
    secret = "my-secret-key"
    
    payload = {
        "type": "Issue.create",
        "action": "create",
        "data": {"id": "123", "identifier": "ENG-1"}
    }
    
    payload_bytes = json.dumps(payload, sort_keys=True).encode()
    signature = hmac.new(
        secret.encode(),
        payload_bytes,
        hashlib.sha256
    ).hexdigest()
    
    # Verify
    is_valid = adapter._verify_signature(payload, signature, "linear")
    assert is_valid
```

### Test Metrics Aggregation
```python
def test_metrics_aggregation():
    from core.metrics.aggregator import init_metrics_aggregator
    
    aggregator = init_metrics_aggregator()
    aggregator.register_collector("test", TestCollector())
    
    metrics = aggregator.generate_prometheus()
    assert b"test_metric_total" in metrics
```

### Test Budget Overage Detection
```python
def test_budget_overage():
    from core.metrics.cost_bridge import MetricsToCostBridge
    
    bridge = MetricsToCostBridge(aggregator, cost_engine)
    bridge.set_budget_threshold("provider-1", 1000.0)
    
    # Simulate high costs
    cost_engine.analyses["provider-1"].avg_cost = 100.0  # $100/day
    # → Monthly forecast: $3000, exceeds $1000 budget
    
    overages = bridge.check_budget_overages()
    assert "provider-1" in overages
    assert overages["provider-1"]["overage_amount"] > 2000
```

---

## Monitoring & Observability

### Key Metrics to Track

#### Webhook Delivery
```
webhook_deliveries_total{endpoint="slack", status="delivered"}
webhook_delivery_latency_seconds{endpoint="slack"}
webhook_signature_verification_failures_total
webhook_retry_attempts_total
```

#### Metrics System Health
```
metrics_aggregator_collectors_healthy_count
metrics_aggregator_cardinality_used
metrics_aggregator_collection_duration_seconds
```

#### Cost Analytics
```
mesh_cost_providers_with_rising_trends
mesh_cost_budget_overage_percent{provider="provider-1"}
mesh_cost_forecast_30d{provider="provider-1"}
```

#### Event Bus
```
event_bus_events_published_total{event_type="alert.triggered"}
event_bus_sink_delivery_failures_total{sink="webhook"}
nats_event_bridge_dedup_cache_size
```

---

## Configuration Reference

### Environment Variables

```bash
# Event Bus
AAS_NATS_URL=nats://nats-server:4222          # NATS server
AAS_NATS_SUBJECT=aas.events                   # NATS subject
AAS_INSTANCE_ID=aas-prod-1                    # Instance identifier
AAS_EVENTS_NATS_DEDUPE_TTL=300               # Dedup TTL (seconds)
AAS_EVENTS_NATS_DEDUPE_MAX=8192              # Dedup cache max size

# Metrics
PROMETHEUS_RETENTION_DAYS=100                 # Metrics retention
PROMETHEUS_SCRAPE_INTERVAL=15s                # Scrape interval

# Grafana
GRAFANA_ADMIN_USER=admin
GRAFANA_ADMIN_PASSWORD=...

# Logging
LOG_LEVEL=info                                 # Log level
```

---

## Performance & Limits

### Webhook Adapter
- **Throughput:** 1,000 webhooks/sec per instance
- **Retry:** Exponential backoff (1s, 2s, 4s)
- **Dedup:** TTL-based cache, max 8,192 entries
- **Latency:** P95 < 100ms (local), P95 < 500ms (remote)

### Metrics Aggregator
- **Cardinality:** < 1,000 active time series
- **Scrape rate:** 15-30 second intervals
- **Retention:** 7-100 days (configurable)
- **Collectors:** Unlimited, but recommend < 10 per aggregator

### Event Bus
- **Events/sec:** 10,000+ in-process
- **NATS fanout:** 1,000+ subscribers
- **History:** 1,000 events per handler (linear webhook)
- **Dedup:** O(1) lookup on (topic, message_id)

### Cost Analytics
- **Metrics window:** 1,000 most recent per provider
- **SLA metrics:** 100 most recent per provider
- **Providers:** Recommend < 100 active providers
- **Forecast:** Simple linear extrapolation

---

## Troubleshooting

### Webhook signature verification failures
**Symptom:** `Invalid signature` errors in logs  
**Fix:**
```python
# Verify secret matches source system
adapter.register_inbound("linear", handler, secret="actual-secret-key")

# Check payload encoding (JSON vs raw bytes)
payload_bytes = json.dumps(payload, sort_keys=True).encode()
```

### Metrics endpoint returns empty
**Symptom:** `/metrics` returns no data  
**Fix:**
```python
# Ensure aggregator is initialized
aggregator = get_metrics_aggregator()

# Check if collectors are registered
aggregator.get_metric_health()
# → {"collectors": {"mesh": {"status": "unhealthy"}}}

# Re-register failed collector
aggregator.register_collector("mesh", MeshMetricsCollector(mesh_metrics))
```

### Webhook delivery hanging
**Symptom:** Webhook POST requests timeout  
**Fix:**
```python
# Increase timeout or reduce payload size
endpoint.retry_max_attempts = 1  # Skip retries
webhook_adapter.send_webhook(endpoint_id, envelope)

# Check endpoint URL reachability
curl -X POST https://webhook-url/path \
     -H "Content-Type: application/json" \
     -d '{"test": true}'
```

### High cardinality in Prometheus
**Symptom:** Prometheus memory usage growing  
**Fix:**
```python
# Limit label values
bridge._cardinality_limits = {
    "status": 5,
    "operation": 10,  # Reduce from 20
    "error_type": 10   # Reduce from 15
}

# Or use label relabeling in prometheus.yml
- source_labels: [__name__]
  regex: 'mesh_.*'
  action: keep  # Only keep mesh metrics
```

---

## Next Steps

1. **Review** this guide with team
2. **Choose** which pattern to implement first
3. **Create** feature branch: `feature/webhook-unification`
4. **Implement** Phase 1 (Webhook Adapter)
5. **Test** with existing systems (Linear + AlertManager)
6. **Iterate** through Phases 2-5

See `ARCHITECTURE_ANALYSIS.md` for detailed implementation guide.
