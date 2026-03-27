# AaroneousAutomationSuite - Architecture Analysis & Hybrid Patterns

**Analysis Date:** 2026-03-27  
**Scope:** Webhook Infrastructure, Metrics & Telemetry, Event Bus, Cost Analytics, Deployment  
**Focus:** Reusable patterns, best practices, minimal changes for maximum reuse

---

## EXECUTIVE SUMMARY

The AaroneousAutomationSuite has **5 distinct but unconnected systems** that could benefit from unified patterns:

1. **Notification System** - Channel-based dispatcher (email, webhook, Slack, etc.)
2. **Linear Webhook Handler** - Event-specific HMAC-verified webhook receiver
3. **Alert Manager** - Rule-based alert evaluation & deduplication
4. **Event Bus** - Universal event envelope with NATS bridge
5. **Mesh Cost Analytics** - Provider cost tracking with ML predictions

**Key Finding:** Each system uses different abstraction patterns and naming conventions, creating friction in integration. A **unified webhook adapter interface** and **metric aggregation hub** would enable seamless composition.

---

## 1. WEBHOOK INFRASTRUCTURE ANALYSIS

### 1.1 Current State

#### notification_system.py:229-144 (Webhook Sender)
```python
def _send_webhook(self, notification: Notification) -> bool:
    url = notification.metadata.get("webhook_url")
    if not url:
        logger.warning(f"Webhook notification {notification.id} has no URL")
        return False
    logger.debug(f"Webhook POST to {url}")
    return True
```
**Status:** Stub implementation. No actual HTTP posting.  
**Pattern:** Handler-based dispatch via callback registration.

#### linear_webhook.py:49-336 (Webhook Receiver)
```python
class LinearWebhookHandler:
    - verify_signature(payload, signature): HMAC-SHA256 validation
    - handle_webhook(payload, signature): Event routing + sync triggering
    - Event types: Issue.create, Issue.update, Issue.remove, Comment.create
    - History tracking (last 1000 events)
    - Async handlers per event type
```
**Status:** Production-ready. Full signature verification & event routing.  
**Pattern:** Handler registry with dedicated async handlers.

#### core/web/webhooks.py:6-33 (Universal Webhook Endpoint)
```python
@app.post("/webhook/execute")
async def webhook_execute(request):
    payload = await request.json()
    kind = payload.get("kind", "webhook_event")
    topic = payload.get("topic", "default")
    # Routes to event bus, broadcasts via WebSocket
```
**Status:** Minimal - just receives and broadcasts to event bus.  
**Pattern:** Universal envelope adoption (kind + topic).

#### AlertManager Webhooks (alert_manager.py)
**Status:** No webhook support. Rules-only evaluation.  
**Gap:** No way to send alerts to external systems.

### 1.2 Best Practice Pattern (Industry Standard)

**Webhook Standardization (Stripe/GitHub/Slack model):**

```
┌─────────────────────────────────────────┐
│        Unified Webhook Adapter          │
├─────────────────────────────────────────┤
│  • HMAC-SHA256 signature verification   │
│  • Universal envelope normalization     │
│  • Retry + backoff policy               │
│  • Webhook event history/audit log      │
│  • Multiple endpoint support (in/out)   │
└─────────────────────────────────────────┘
         ↓        ↓        ↓        ↓
    Linear   AlertMgr  Custom   Slack
    Webhook  Webhook  Webhook  Webhook
```

**Key Principles:**
- **Inbound:** Verify signature → normalize envelope → route → reply with 202 Accepted
- **Outbound:** Build event → serialize → POST with retries → track delivery
- **Envelope:** Universal structure (id, timestamp, type, source, payload)

### 1.3 Recommended Hybrid Approach

#### New: `core/webhook/unified_adapter.py` (Non-breaking)

```python
from dataclasses import dataclass
from typing import Dict, Any, Optional, Callable
from enum import Enum
import hmac
import hashlib
from datetime import datetime
import asyncio

class WebhookSignatureAlgorithm(Enum):
    HMAC_SHA256 = "hmac-sha256"
    HMAC_SHA512 = "hmac-sha512"
    NONE = "none"

@dataclass
class WebhookEndpoint:
    """Configurable webhook endpoint."""
    id: str
    name: str
    url: str
    secret: Optional[str] = None
    algorithm: WebhookSignatureAlgorithm = WebhookSignatureAlgorithm.HMAC_SHA256
    enabled: bool = True
    headers: Dict[str, str] = field(default_factory=dict)
    retry_max_attempts: int = 3
    retry_backoff_seconds: float = 1.0

@dataclass
class WebhookEnvelope:
    """Universal webhook payload format."""
    id: str
    type: str  # e.g., "Issue.create", "alert.fired", "metric.threshold"
    source: str  # e.g., "linear", "alertmanager", "mesh"
    topic: str  # routing topic
    timestamp: str  # ISO 8601
    severity: str  # info, warning, error, critical
    payload: Dict[str, Any]

class UnifiedWebhookAdapter:
    """
    Unified webhook handling for inbound + outbound webhooks.
    
    Integrates:
    - LinearWebhookHandler → inbound webhook receiver
    - NotificationSystem → webhook sender
    - AlertManager → alert webhooks
    - EventBus → event-to-webhook bridge
    """
    
    def __init__(self):
        self.inbound_handlers: Dict[str, Callable] = {}
        self.outbound_endpoints: Dict[str, WebhookEndpoint] = {}
        self.delivery_history: List[Dict] = []
    
    def register_inbound(
        self,
        source: str,
        handler: Callable[[WebhookEnvelope], Any]
    ) -> None:
        """Register handler for inbound webhooks from a source."""
        self.inbound_handlers[source] = handler
    
    async def handle_inbound(
        self,
        payload: Dict[str, Any],
        signature: Optional[str] = None,
        source: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Process inbound webhook.
        
        Flow:
        1. Normalize envelope (adopt linear/custom formats)
        2. Verify signature if provided
        3. Deduplicate by (source, id)
        4. Route to registered handler
        5. Return 202 Accepted response
        """
        try:
            # Normalize to universal envelope
            envelope = self._normalize_envelope(payload, source)
            
            # Verify signature
            if signature:
                if not self._verify_signature(payload, signature, source):
                    return {"status": "error", "code": "INVALID_SIGNATURE"}
            
            # Deduplicate
            if self._is_duplicate(envelope):
                return {"status": "duplicate", "id": envelope.id}
            
            # Route to handler
            handler = self.inbound_handlers.get(source or "unknown")
            if handler:
                result = await handler(envelope) if asyncio.iscoroutine(handler(envelope)) else handler(envelope)
                return {"status": "accepted", "id": envelope.id, "result": result}
            
            return {"status": "ignored", "reason": f"No handler for source: {source}"}
            
        except Exception as e:
            logger.error(f"Webhook handling error: {e}")
            return {"status": "error", "code": "INTERNAL_ERROR", "message": str(e)}
    
    async def send_webhook(
        self,
        endpoint_id: str,
        event: WebhookEnvelope
    ) -> Dict[str, Any]:
        """
        Send webhook to outbound endpoint.
        
        Flow:
        1. Get endpoint config
        2. Build signed payload
        3. POST with retries
        4. Track delivery
        5. Return status
        """
        endpoint = self.outbound_endpoints.get(endpoint_id)
        if not endpoint:
            return {"status": "error", "code": "ENDPOINT_NOT_FOUND"}
        
        if not endpoint.enabled:
            return {"status": "skipped", "reason": "Endpoint disabled"}
        
        payload = event.__dict__
        headers = self._build_headers(endpoint, payload)
        
        for attempt in range(1, endpoint.retry_max_attempts + 1):
            try:
                # POST webhook
                async with aiohttp.ClientSession() as session:
                    async with session.post(
                        endpoint.url,
                        json=payload,
                        headers=headers,
                        timeout=30
                    ) as resp:
                        success = resp.status in (200, 202, 204)
                        
                        # Track delivery
                        self.delivery_history.append({
                            "endpoint_id": endpoint_id,
                            "event_id": event.id,
                            "attempt": attempt,
                            "status": resp.status,
                            "timestamp": datetime.now().isoformat()
                        })
                        
                        if success:
                            return {"status": "delivered", "attempt": attempt}
                        
                        if attempt < endpoint.retry_max_attempts:
                            await asyncio.sleep(
                                endpoint.retry_backoff_seconds * (2 ** (attempt - 1))
                            )
                            continue
                        
                        return {
                            "status": "failed",
                            "attempts": endpoint.retry_max_attempts,
                            "last_status": resp.status
                        }
                        
            except Exception as e:
                if attempt < endpoint.retry_max_attempts:
                    await asyncio.sleep(
                        endpoint.retry_backoff_seconds * (2 ** (attempt - 1))
                    )
                    continue
                
                return {"status": "error", "message": str(e), "attempts": attempt}
        
        return {"status": "failed", "reason": "Max retries exceeded"}
    
    def _normalize_envelope(self, payload: Dict, source: Optional[str]) -> WebhookEnvelope:
        """Normalize various webhook formats to universal envelope."""
        
        # Linear format: type, action, data, createdAt, organizationId, webhookId
        if source == "linear" or payload.get("type") and payload.get("action"):
            return WebhookEnvelope(
                id=payload.get("webhookId") or str(uuid.uuid4()),
                type=payload.get("type", "unknown"),
                source="linear",
                topic=payload.get("type", "unknown"),
                timestamp=payload.get("createdAt") or datetime.now().isoformat(),
                severity="info",
                payload=payload.get("data", payload)
            )
        
        # AlertManager format: alerts[], groupLabels, commonLabels, groupKey
        if source == "alertmanager" or "alerts" in payload:
            alerts = payload.get("alerts", [])
            return WebhookEnvelope(
                id=payload.get("groupKey") or str(uuid.uuid4()),
                type="alert.notification",
                source="alertmanager",
                topic="alerts",
                timestamp=datetime.now().isoformat(),
                severity=self._infer_severity(alerts),
                payload=payload
            )
        
        # Universal envelope: id, type, timestamp, payload
        if "id" in payload and "type" in payload:
            return WebhookEnvelope(
                id=payload.get("id"),
                type=payload.get("type"),
                source=source or payload.get("source", "unknown"),
                topic=payload.get("topic", payload.get("type")),
                timestamp=payload.get("timestamp") or datetime.now().isoformat(),
                severity=payload.get("severity", "info"),
                payload=payload.get("payload", payload)
            )
        
        # Fallback
        return WebhookEnvelope(
            id=str(uuid.uuid4()),
            type="unknown",
            source=source or "unknown",
            topic="unknown",
            timestamp=datetime.now().isoformat(),
            severity="info",
            payload=payload
        )
    
    def _verify_signature(
        self,
        payload: Dict,
        signature: str,
        source: Optional[str]
    ) -> bool:
        """Verify webhook signature."""
        
        # Linear: HMAC-SHA256 header
        if source == "linear":
            secret = self.inbound_handlers.get("linear_secret")
            if not secret:
                return True  # Skip if no secret
            
            payload_bytes = json.dumps(payload, sort_keys=True).encode()
            expected = hmac.new(
                secret.encode(),
                payload_bytes,
                hashlib.sha256
            ).hexdigest()
            return hmac.compare_digest(signature, expected)
        
        # Add more signature algorithms as needed
        return True
    
    def _build_headers(
        self,
        endpoint: WebhookEndpoint,
        payload: Dict
    ) -> Dict[str, str]:
        """Build signed headers for outbound webhook."""
        headers = {
            "User-Agent": "AAS-WebhookAdapter/1.0",
            "Content-Type": "application/json",
            **endpoint.headers
        }
        
        if endpoint.secret and endpoint.algorithm != WebhookSignatureAlgorithm.NONE:
            payload_bytes = json.dumps(payload, sort_keys=True).encode()
            
            if endpoint.algorithm == WebhookSignatureAlgorithm.HMAC_SHA256:
                signature = hmac.new(
                    endpoint.secret.encode(),
                    payload_bytes,
                    hashlib.sha256
                ).hexdigest()
                headers["X-Webhook-Signature"] = f"sha256={signature}"
            
            elif endpoint.algorithm == WebhookSignatureAlgorithm.HMAC_SHA512:
                signature = hmac.new(
                    endpoint.secret.encode(),
                    payload_bytes,
                    hashlib.sha512
                ).hexdigest()
                headers["X-Webhook-Signature"] = f"sha512={signature}"
        
        return headers
    
    def _is_duplicate(self, envelope: WebhookEnvelope) -> bool:
        """Check if webhook already processed (by id + source)."""
        # TODO: Implement TTL-based dedup cache
        return False
    
    def _infer_severity(self, alerts: List[Dict]) -> str:
        """Infer severity from AlertManager alerts."""
        for alert in alerts:
            if alert.get("status") == "firing":
                labels = alert.get("labels", {})
                if labels.get("severity") in ("critical", "error"):
                    return labels["severity"]
        return "warning"
    
    def register_outbound(
        self,
        endpoint: WebhookEndpoint
    ) -> None:
        """Register outbound webhook endpoint."""
        self.outbound_endpoints[endpoint.id] = endpoint
    
    def get_delivery_stats(self) -> Dict[str, Any]:
        """Get webhook delivery statistics."""
        total = len(self.delivery_history)
        if not total:
            return {"total_deliveries": 0, "success_rate": 0}
        
        successful = sum(
            1 for h in self.delivery_history
            if 200 <= h["status"] < 300
        )
        
        return {
            "total_deliveries": total,
            "successful": successful,
            "failed": total - successful,
            "success_rate": successful / total if total else 0,
            "by_endpoint": self._group_by_endpoint()
        }
    
    def _group_by_endpoint(self) -> Dict[str, Dict]:
        """Group delivery history by endpoint."""
        grouped = {}
        for record in self.delivery_history:
            endpoint_id = record["endpoint_id"]
            if endpoint_id not in grouped:
                grouped[endpoint_id] = {
                    "total": 0,
                    "successful": 0,
                    "failed": 0
                }
            grouped[endpoint_id]["total"] += 1
            if 200 <= record["status"] < 300:
                grouped[endpoint_id]["successful"] += 1
            else:
                grouped[endpoint_id]["failed"] += 1
        
        return grouped
```

#### Integration Strategy (Minimal Changes)

**Step 1: Make LinearWebhookHandler a plugin**
```python
# core/linear_webhook.py (refactored)
from core.webhook.unified_adapter import UnifiedWebhookAdapter, WebhookEnvelope

adapter = UnifiedWebhookAdapter()

async def handle_linear_webhook(envelope: WebhookEnvelope):
    """Handler registered with unified adapter."""
    if envelope.type == "Issue.create":
        await sync_manager.sync_issue(envelope.payload["id"])
    elif envelope.type == "Issue.update":
        await sync_manager.sync_issue(envelope.payload["id"])
    # ... etc

# Register with adapter
adapter.register_inbound("linear", handle_linear_webhook)
```

**Step 2: Enhance NotificationSystem webhook handler**
```python
# core/notification_system.py (enhanced)
async def _send_webhook(self, notification: Notification) -> bool:
    endpoint_id = notification.metadata.get("endpoint_id")
    adapter = self.adapter  # Reference to UnifiedWebhookAdapter
    
    envelope = WebhookEnvelope(
        id=notification.id,
        type="notification.sent",
        source="notification_system",
        topic="notifications",
        timestamp=notification.created_at.isoformat(),
        severity=notification.level.value,
        payload={
            "title": notification.title,
            "message": notification.message,
            "recipient": notification.recipient
        }
    )
    
    result = await adapter.send_webhook(endpoint_id, envelope)
    return result["status"] in ("delivered", "accepted")
```

**Step 3: Connect AlertManager to webhook adapter**
```python
# core/optimization/alert_manager.py (enhanced)
from core.webhook.unified_adapter import UnifiedWebhookAdapter, WebhookEnvelope

class AlertManager(LifecycleStateMixin):
    def __init__(self, adapter: UnifiedWebhookAdapter, dedupe_seconds: int = 60):
        # ... existing init ...
        self.adapter = adapter
    
    async def evaluate_and_notify(self, metrics: Dict[str, float]) -> List[Dict]:
        alerts = self.evaluate(metrics)
        
        for alert in alerts:
            # Build webhook envelope
            envelope = WebhookEnvelope(
                id=str(uuid.uuid4()),
                type="alert.triggered",
                source="alert_manager",
                topic="alerts",
                timestamp=datetime.now().isoformat(),
                severity=alert["severity"],
                payload=alert
            )
            
            # Send to all registered endpoints
            for endpoint_id in self.adapter.outbound_endpoints:
                await self.adapter.send_webhook(endpoint_id, envelope)
        
        return alerts
```

---

## 2. METRICS & TELEMETRY REUSE

### 2.1 Current State - Three Separate Metrics Systems

#### System A: MeshMetrics (prometheus_client)
**Location:** core/mesh_metrics.py:36-291  
**Pattern:** Prometheus-native counter/gauge/histogram  
**Metrics:**
- `mesh_coordinator_up` - service availability
- `mesh_directory_requests_total` - request counts
- `mesh_directory_lookup_latency_seconds` - latency histogram
- `mesh_consensus_duplicate_events_detected_total` - duplicate detection

**Strengths:** Production-ready, integrated with Prometheus  
**Weaknesses:** Mesh-specific, no aggregation, no cross-system correlation

#### System B: GameAutomationTelemetry (In-process counters)
**Location:** core/game_automation/telemetry.py:44-90  
**Pattern:** Simple counter accumulation  
**Metrics:**
- `actions_total`, `actions_failed`
- `observations_total`, `errors_total`
- `sessions_started`, `sessions_completed`

**Strengths:** Lightweight, no external dependency  
**Weaknesses:** In-memory only, no persistence, no Prometheus export

#### System C: HiveReliabilityMetrics (Prometheus + stub fallback)
**Location:** kernel/reliability/metrics.py:1-698  
**Pattern:** Prometheus with graceful fallback  
**Metrics:**
- `durability_outbox_messages_written_total` - DurableOutbox tracking
- `jetstream_stream_count` - JetStream monitoring
- `jetstream_messages_published_total` - Message throughput

**Strengths:** Comprehensive coverage, fallback stubs  
**Weaknesses:** Large file (698 lines), no aggregation across modules

### 2.2 Best Practice Pattern (Prometheus Federation Model)

```
┌────────────────────────────────────────────────────┐
│         Metric Aggregation Hub                     │
│  (Core module that exports to Prometheus)          │
├────────────────────────────────────────────────────┤
│  • Adopts metrics from local systems               │
│  • Normalizes naming (snake_case, prefixes)       │
│  • Implements common cardinality limits            │
│  • Provides /metrics endpoint                      │
│  • Supports custom collectors                      │
└────────────────────────────────────────────────────┘
         ↓        ↓        ↓        ↓        ↓
      Mesh    GameAuto  DurableOut  Cost   Custom
     Metrics  Telemetry   Outbox   Analytics Metrics
```

**Key Principles:**
- **Universal Metric Interface:** All systems expose metrics via common collector
- **Naming Standardization:** `{system}_{component}_{metric}_{unit}`
- **Label Consistency:** `[instance, service, component, severity]`
- **Cardinality Control:** Bounded histograms, bounded label values
- **Passive Export:** Prometheus scrapes /metrics endpoint, not push

### 2.3 Recommended Hybrid Approach

#### New: `core/metrics/aggregator.py` (Non-breaking)

```python
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass
from enum import Enum
import time

try:
    from prometheus_client import (
        Counter,
        Gauge,
        Histogram,
        CollectorRegistry,
        generate_latest
    )
    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False

class MetricType(Enum):
    COUNTER = "counter"
    GAUGE = "gauge"
    HISTOGRAM = "histogram"

@dataclass
class MetricDefinition:
    """Describes a metric for aggregation."""
    name: str  # e.g., "mesh_coordinator_up"
    type: MetricType
    help: str
    labels: List[str] = None  # e.g., ["operation", "status"]
    buckets: List[float] = None  # For histograms
    
    def __post_init__(self):
        if self.labels is None:
            self.labels = []

class MetricCollector:
    """Base class for metric sources."""
    
    def get_metrics(self) -> Dict[str, MetricDefinition]:
        """Return map of metric_name -> definition."""
        raise NotImplementedError
    
    def collect(self) -> Dict[str, float]:
        """Collect current metric values."""
        raise NotImplementedError

class MetricsAggregator:
    """
    Unified metrics aggregation hub.
    
    Integrates:
    - MeshCoordinatorMetrics (Prometheus-native)
    - GameAutomationTelemetry (in-memory)
    - HiveReliabilityMetrics (JetStream/Outbox)
    - CostAnalyticsEngine (cost tracking)
    - Custom application metrics
    
    Provides:
    - Unified /metrics endpoint
    - Prometheus-compatible output
    - Metric discovery and health
    """
    
    def __init__(self, registry: Optional[CollectorRegistry] = None):
        if not PROMETHEUS_AVAILABLE:
            raise ImportError("prometheus_client required")
        
        self.registry = registry or CollectorRegistry()
        self.collectors: Dict[str, MetricCollector] = {}
        self.metrics: Dict[str, Any] = {}
        self.metric_definitions: Dict[str, MetricDefinition] = {}
        
        # Track cardinality to prevent explosion
        self._cardinality_limits = {
            "status": 5,  # success, error, partial, timeout, unknown
            "operation": 20,  # Limit distinct operation names
            "error_type": 15,  # Limit distinct error types
        }
    
    def register_collector(
        self,
        name: str,
        collector: MetricCollector
    ) -> None:
        """Register a metric collector."""
        self.collectors[name] = collector
        
        # Index metric definitions
        for metric_name, definition in collector.get_metrics().items():
            self.metric_definitions[metric_name] = definition
        
        logger.info(f"Registered collector: {name}")
    
    def register_prometheus_metric(
        self,
        definition: MetricDefinition
    ) -> Any:
        """Create and register a native Prometheus metric."""
        
        if definition.type == MetricType.COUNTER:
            metric = Counter(
                definition.name,
                definition.help,
                labelnames=definition.labels,
                registry=self.registry
            )
        elif definition.type == MetricType.GAUGE:
            metric = Gauge(
                definition.name,
                definition.help,
                labelnames=definition.labels,
                registry=self.registry
            )
        elif definition.type == MetricType.HISTOGRAM:
            metric = Histogram(
                definition.name,
                definition.help,
                labelnames=definition.labels,
                buckets=definition.buckets or (0.001, 0.01, 0.1, 1.0),
                registry=self.registry
            )
        else:
            raise ValueError(f"Unknown metric type: {definition.type}")
        
        self.metrics[definition.name] = metric
        return metric
    
    def aggregate_from_collectors(self) -> Dict[str, Any]:
        """Collect metrics from all registered collectors."""
        aggregated = {}
        
        for collector_name, collector in self.collectors.items():
            try:
                metrics = collector.collect()
                for metric_name, value in metrics.items():
                    key = f"{collector_name}_{metric_name}"
                    aggregated[key] = {
                        "value": value,
                        "collector": collector_name,
                        "metric": metric_name,
                        "timestamp": time.time()
                    }
            except Exception as e:
                logger.error(f"Failed to collect from {collector_name}: {e}")
        
        return aggregated
    
    def generate_prometheus(self) -> bytes:
        """Generate Prometheus-format metrics output."""
        # Refresh from collectors
        for metrics in self.aggregate_from_collectors().values():
            # Update registered Prometheus metrics
            pass
        
        return generate_latest(self.registry)
    
    def get_metric_health(self) -> Dict[str, Any]:
        """Get health of metric collection."""
        health = {
            "collectors": {},
            "timestamp": time.time(),
            "aggregated_metric_count": len(self.metric_definitions)
        }
        
        for collector_name, collector in self.collectors.items():
            try:
                metrics = collector.collect()
                health["collectors"][collector_name] = {
                    "status": "healthy",
                    "metric_count": len(metrics),
                    "last_update": time.time()
                }
            except Exception as e:
                health["collectors"][collector_name] = {
                    "status": "unhealthy",
                    "error": str(e)
                }
        
        return health

class MeshMetricsCollector(MetricCollector):
    """Adapter for MeshCoordinatorMetrics."""
    
    def __init__(self, mesh_metrics):
        self.mesh_metrics = mesh_metrics
    
    def get_metrics(self) -> Dict[str, MetricDefinition]:
        return {
            "up": MetricDefinition(
                name="mesh_coordinator_up",
                type=MetricType.GAUGE,
                help="Mesh coordinator availability"
            ),
            "requests_total": MetricDefinition(
                name="mesh_directory_requests_total",
                type=MetricType.COUNTER,
                help="Total mesh directory requests",
                labels=["operation", "status"]
            ),
            "errors_total": MetricDefinition(
                name="mesh_directory_errors_total",
                type=MetricType.COUNTER,
                help="Total mesh directory errors",
                labels=["operation", "error_type"]
            )
        }
    
    def collect(self) -> Dict[str, float]:
        """Collect from mesh metrics instance."""
        return {
            "up": float(self.mesh_metrics.up._value.get()),
            "requests_total": self.mesh_metrics.requests_total._value.get(),
            "errors_total": self.mesh_metrics.errors_total._value.get(),
        }

class GameAutomationCollector(MetricCollector):
    """Adapter for GameAutomationTelemetry."""
    
    def __init__(self, telemetry):
        self.telemetry = telemetry
    
    def get_metrics(self) -> Dict[str, MetricDefinition]:
        return {
            "actions_total": MetricDefinition(
                name="game_automation_actions_total",
                type=MetricType.COUNTER,
                help="Total automation actions executed"
            ),
            "actions_failed": MetricDefinition(
                name="game_automation_actions_failed",
                type=MetricType.COUNTER,
                help="Total failed automation actions"
            ),
            "success_rate": MetricDefinition(
                name="game_automation_success_rate",
                type=MetricType.GAUGE,
                help="Automation success rate (0.0-1.0)"
            )
        }
    
    def collect(self) -> Dict[str, float]:
        snapshot = self.telemetry.snapshot()
        return {
            "actions_total": float(snapshot.actions_total),
            "actions_failed": float(snapshot.actions_failed),
            "success_rate": (
                (snapshot.actions_total - snapshot.actions_failed) / snapshot.actions_total
                if snapshot.actions_total > 0 else 0.0
            )
        }

class CostAnalyticsCollector(MetricCollector):
    """Adapter for CostAnalyticsEngine."""
    
    def __init__(self, cost_engine):
        self.cost_engine = cost_engine
    
    def get_metrics(self) -> Dict[str, MetricDefinition]:
        return {
            "total_providers": MetricDefinition(
                name="mesh_cost_total_providers",
                type=MetricType.GAUGE,
                help="Total providers tracked"
            ),
            "total_cost_tracked": MetricDefinition(
                name="mesh_cost_total_tracked_dollars",
                type=MetricType.GAUGE,
                help="Total cost tracked in dollars"
            ),
            "average_health_score": MetricDefinition(
                name="mesh_cost_average_health_score",
                type=MetricType.GAUGE,
                help="Average provider health score"
            ),
            "providers_with_rising_costs": MetricDefinition(
                name="mesh_cost_providers_rising",
                type=MetricType.GAUGE,
                help="Providers with rising cost trends"
            )
        }
    
    def collect(self) -> Dict[str, float]:
        stats = self.cost_engine.get_stats()
        return {
            "total_providers": float(stats["total_providers"]),
            "total_cost_tracked": float(stats["total_cost_tracked"]),
            "average_health_score": float(stats["average_health_score"]),
            "providers_with_rising_costs": float(stats["providers_with_rising_costs"])
        }

# Global aggregator instance
_aggregator_instance: Optional[MetricsAggregator] = None

def init_metrics_aggregator(registry: Optional[CollectorRegistry] = None) -> MetricsAggregator:
    """Initialize global metrics aggregator."""
    global _aggregator_instance
    _aggregator_instance = MetricsAggregator(registry)
    return _aggregator_instance

def get_metrics_aggregator() -> MetricsAggregator:
    """Get global metrics aggregator."""
    global _aggregator_instance
    if _aggregator_instance is None:
        _aggregator_instance = MetricsAggregator()
    return _aggregator_instance
```

#### Integration Steps (Minimal)

**Step 1: Initialize aggregator at startup**
```python
# main.py or app initialization
from core.metrics.aggregator import init_metrics_aggregator
from core.mesh_metrics import get_metrics as get_mesh_metrics
from core.game_automation.telemetry import GameAutomationTelemetry
from core.mesh_cost_analytics import CostAnalyticsEngine

# Initialize metrics systems
mesh_metrics = get_mesh_metrics()
game_telemetry = GameAutomationTelemetry()
cost_engine = CostAnalyticsEngine()

# Set up aggregator
aggregator = init_metrics_aggregator()
aggregator.register_collector("mesh", MeshMetricsCollector(mesh_metrics))
aggregator.register_collector("game_automation", GameAutomationCollector(game_telemetry))
aggregator.register_collector("cost_analytics", CostAnalyticsCollector(cost_engine))

# Expose /metrics endpoint
@app.get("/metrics")
async def metrics_endpoint():
    return aggregator.generate_prometheus()
```

**Step 2: Add metrics health endpoint**
```python
@app.get("/metrics/health")
async def metrics_health():
    aggregator = get_metrics_aggregator()
    return aggregator.get_metric_health()
```

---

## 3. EVENT BUS INTEGRATION

### 3.1 Current State

#### Core Event Bus Architecture (event_bus.py:138-313)
```
EventEnvelope {
    schema_name, schema_version, kind, topic, message_id
    event_type, emitted_utc, trace_id, correlation_id, severity
    source: EventSource { service, component, instance_id, plugin }
    payload: Dict
}
```

**Pattern:** Universal envelope with dual naming (camelCase + snake_case)  
**Sinks:** WebSocket (broadcast), NATS (publish)  
**Subscribers:** In-process handlers + event type routing

#### NATS Event Bridge (nats_event_bridge.py:18-238)
```
NATS aas.events subject → Deduplicate → Re-emit to EventBus
  ↓ (source_component="nats-events-bridge" to prevent loops)
  Prevents self-publication via NatsEventSink filtering
```

**Features:**
- TTL-based deduplication (300s default)
- Cardinality-bounded cache (8192 entries)
- Inbound payload normalization
- Self-loop prevention

### 3.2 Opportunity: Event-to-Webhook Bridge

**Current Gap:** Events published to EventBus don't automatically fan out to webhooks.

**Missing Pattern:**
```
Mesh Events → EventBus → [Subscribers] → (AlertManager → Webhook)
  ✓ Works                 ✓ Works        ✗ Manual integration needed
```

### 3.3 Recommended Hybrid Approach

#### New: `core/event_sinks/webhook_sink.py` (Non-breaking)

```python
from core.event_bus import EventSink, EventEnvelope
from core.webhook.unified_adapter import UnifiedWebhookAdapter, WebhookEnvelope
import asyncio

class WebhookEventSink(EventSink):
    """
    Forwards EventBus events to registered webhook endpoints.
    
    Bridges:
    - EventBus → Webhooks (outbound)
    - Enables event-driven webhook delivery
    - Supports filtering by event type/topic
    """
    
    def __init__(
        self,
        webhook_adapter: UnifiedWebhookAdapter,
        event_type_filter: Optional[List[str]] = None
    ):
        self.webhook_adapter = webhook_adapter
        self.event_type_filter = event_type_filter or ["*"]  # All events
        self.published_count = 0
        self.failed_count = 0
    
    async def publish(self, envelope: EventEnvelope) -> None:
        """Forward event to webhook endpoints."""
        
        # Check filter
        if not self._should_publish(envelope):
            return
        
        # Convert EventEnvelope to WebhookEnvelope
        webhook_envelope = WebhookEnvelope(
            id=envelope.message_id,
            type=envelope.event_type,
            source=envelope.source.service,
            topic=envelope.topic,
            timestamp=envelope.emitted_utc,
            severity=envelope.severity,
            payload=envelope.payload
        )
        
        # Send to all registered endpoints
        for endpoint_id in self.webhook_adapter.outbound_endpoints:
            try:
                result = await self.webhook_adapter.send_webhook(
                    endpoint_id,
                    webhook_envelope
                )
                if result["status"] == "delivered":
                    self.published_count += 1
                else:
                    self.failed_count += 1
            except Exception as e:
                logger.error(f"Failed to send webhook for {envelope.event_type}: {e}")
                self.failed_count += 1
    
    def _should_publish(self, envelope: EventEnvelope) -> bool:
        """Check if event matches filter."""
        if "*" in self.event_type_filter:
            return True
        return envelope.event_type in self.event_type_filter
    
    def get_stats(self) -> Dict[str, int]:
        return {
            "published": self.published_count,
            "failed": self.failed_count,
            "total": self.published_count + self.failed_count
        }

# Usage example
webhook_adapter = UnifiedWebhookAdapter()
webhook_sink = WebhookEventSink(
    webhook_adapter,
    event_type_filter=["alert.triggered", "metric.anomaly"]
)
event_bus.add_sink(webhook_sink)
```

---

## 4. COST ANALYTICS INTEGRATION

### 4.1 Current State

#### CostAnalyticsEngine (mesh_cost_analytics.py)
```python
class CostAnalyticsEngine:
    - track_cost(metric: CostMetric)
    - track_sla(sla: SLAMetric)
    - get_cost_efficiency(provider_key) → float [0.0-1.0]
    - get_value_score(provider_key) → float [0.0-1.0]  # health * 0.6 + efficiency * 0.4
    - detect_cost_anomalies(provider_key, threshold_std_devs)
    - generate_optimization_recommendations()
    
class MachineLearningPredictor:
    - predict_best_provider(providers, optimization_target)
    - predict_cost_trend(provider_key, periods)
    - recommend_provider_for_requirements()
```

**Pattern:** Metric collection → aggregation → scoring → prediction  
**Data Flow:** CostMetric + SLAMetric → Analysis → Recommendations

### 4.2 Best Practice: Metrics → Cost Model (Bidirectional)

**Standard Pattern:**
```
Prometheus Metrics → Cost Attribution → Budget Tracking → Alerts
         ↓                 ↓                   ↓              ↓
    mesh_bandwidth    $/GB * bytes      budget_remaining  overage_alert
    mesh_cpu_usage    $/core * usage    cost_forecast     threshold_exceeded
    mesh_storage      $/GB * storage    trend_analysis    projection_warning
```

### 4.3 Recommended Hybrid Approach

#### New: `core/metrics/cost_bridge.py` (Non-breaking)

```python
from typing import Dict, Any, Optional, List
from dataclasses import dataclass
from datetime import datetime, timedelta
from core.mesh_cost_analytics import CostMetric, SLAMetric
from core.metrics.aggregator import MetricsAggregator

@dataclass
class CostAttributionRule:
    """Maps metrics to costs."""
    metric_name: str  # e.g., "mesh_bandwidth_bytes"
    cost_per_unit: float  # e.g., 0.0001 $/byte
    unit: str  # e.g., "bytes", "core_hours", "gb_days"
    category: str  # e.g., "compute", "network", "storage"

class MetricsToCostBridge:
    """
    Bidirectional bridge between metrics and cost analytics.
    
    Functions:
    1. Attribution: Map metric values to costs
    2. Cost-driven metrics: Create synthetic metrics from cost tracking
    3. Budget alerts: Trigger alerts when costs exceed thresholds
    4. Forecasting: Feed cost trends to alerting
    """
    
    def __init__(self, metrics_aggregator: MetricsAggregator, cost_engine):
        self.metrics_aggregator = metrics_aggregator
        self.cost_engine = cost_engine
        self.attribution_rules: Dict[str, CostAttributionRule] = {}
        self.cost_baselines: Dict[str, float] = {}
        self.budget_alerts: List[str] = []
    
    def register_attribution_rule(
        self,
        metric_name: str,
        cost_per_unit: float,
        unit: str,
        category: str
    ) -> None:
        """Register rule for attributing metrics to costs."""
        self.attribution_rules[metric_name] = CostAttributionRule(
            metric_name=metric_name,
            cost_per_unit=cost_per_unit,
            unit=unit,
            category=category
        )
        logger.info(f"Registered cost attribution for {metric_name}")
    
    def attribute_metrics_to_costs(self) -> Dict[str, Dict[str, float]]:
        """
        Convert metric values to costs using attribution rules.
        
        Returns:
            {
                "provider-1": {
                    "compute": 125.50,
                    "network": 45.20,
                    "storage": 12.10,
                    "total": 182.80
                }
            }
        """
        attributed_costs = {}
        
        # Collect aggregated metrics
        metrics = self.metrics_aggregator.aggregate_from_collectors()
        
        for metric_name, metric_data in metrics.items():
            rule = self.attribution_rules.get(metric_name)
            if not rule:
                continue
            
            # Extract provider from metric (assume label or component name)
            provider_key = self._extract_provider(metric_name)
            if not provider_key:
                continue
            
            # Calculate cost
            value = metric_data["value"]
            cost = value * rule.cost_per_unit
            
            # Accumulate by category
            if provider_key not in attributed_costs:
                attributed_costs[provider_key] = {}
            
            category_costs = attributed_costs[provider_key]
            category_costs.setdefault(rule.category, 0.0)
            category_costs[rule.category] += cost
            
            # Update total
            total = sum(category_costs.values())
            category_costs["total"] = total
        
        # Feed to cost engine
        for provider_key, costs in attributed_costs.items():
            cost_metric = CostMetric(
                provider_key=provider_key,
                cost_per_unit=costs["total"],
                timestamp=datetime.now().timestamp(),
                metric_type="attributed"
            )
            self.cost_engine.track_cost(cost_metric)
        
        return attributed_costs
    
    def set_budget_threshold(self, provider_key: str, monthly_budget: float) -> None:
        """Set monthly budget threshold for provider."""
        self.cost_baselines[provider_key] = monthly_budget
    
    def check_budget_overages(self) -> Dict[str, Dict[str, float]]:
        """Check for cost overages vs budgets."""
        overages = {}
        
        for provider_key, budget in self.cost_baselines.items():
            analysis = self.cost_engine.analyses.get(provider_key)
            if not analysis:
                continue
            
            # Project monthly cost
            daily_avg = analysis.avg_cost
            monthly_forecast = daily_avg * 30
            
            if monthly_forecast > budget:
                overage = monthly_forecast - budget
                overage_pct = (overage / budget) * 100
                
                overages[provider_key] = {
                    "budget": budget,
                    "forecast": monthly_forecast,
                    "overage_amount": overage,
                    "overage_percent": overage_pct,
                    "projected_date": self._project_overage_date(
                        daily_avg,
                        budget
                    )
                }
                
                # Generate alert
                alert_msg = (
                    f"Provider {provider_key} forecast to exceed budget "
                    f"by ${overage:.2f} ({overage_pct:.1f}%) in "
                    f"{self._project_overage_date(daily_avg, budget)} days"
                )
                self.budget_alerts.append(alert_msg)
        
        return overages
    
    def _extract_provider(self, metric_name: str) -> Optional[str]:
        """Extract provider key from metric name (heuristic)."""
        # Assume format: {system}_{provider}_{metric}
        # e.g., "mesh_provider_1_cpu_usage"
        parts = metric_name.split("_")
        if len(parts) >= 3:
            return parts[1]  # Heuristic extraction
        return None
    
    def _project_overage_date(
        self,
        daily_cost: float,
        monthly_budget: float
    ) -> float:
        """Project days until budget exhausted."""
        if daily_cost <= 0:
            return float('inf')
        return monthly_budget / daily_cost
    
    def get_cost_forecast_metrics(self) -> Dict[str, Any]:
        """Generate metrics for cost forecasting."""
        metrics = {}
        
        for provider_key, analysis in self.cost_engine.analyses.items():
            metrics[f"cost_forecast_7d_{provider_key}"] = (
                analysis.get_forecast_cost(periods_ahead=7)
            )
            metrics[f"cost_forecast_30d_{provider_key}"] = (
                analysis.get_forecast_cost(periods_ahead=30)
            )
            metrics[f"cost_trend_{provider_key}"] = analysis.cost_trend
        
        return metrics
    
    def create_budget_alert_envelope(self) -> Optional[EventEnvelope]:
        """Create event envelope for budget alerts."""
        if not self.budget_alerts:
            return None
        
        from core.event_bus import EventEnvelope, EventSource
        
        return EventEnvelope(
            schema_name="EventEnvelope",
            schema_version="1.0.0",
            kind="alert",
            topic="cost_alerts",
            message_id=str(uuid.uuid4()),
            event_type="cost.budget_exceeded",
            emitted_utc=datetime.now().isoformat(),
            trace_id=str(uuid.uuid4()),
            correlation_id=None,
            severity="warning",
            source=EventSource(
                service="aas-hub",
                component="cost_bridge",
                instance_id=None,
                plugin="cost_analytics"
            ),
            payload={
                "alerts": self.budget_alerts,
                "overages": self.check_budget_overages()
            }
        )
```

---

## 5. DEPLOYMENT PATTERNS

### 5.1 Current State: Docker Compose

#### Observability Stack (docker-compose.observability.yml)
```yaml
Services:
  prometheus (9090)       - Metrics collection
  grafana (3000)          - Visualization
  alertmanager (9093)     - Alert routing
  nats-exporter (7777)    - NATS metrics export
```

**Pattern:** Compose file per concern (observability, NATS, JetStream)  
**Usage:** `docker-compose -f docker-compose.jetstream.yml -f docker-compose.observability.yml up`

#### Limitation: Hard-coded container names
- No multi-instance deployment
- No environment-specific config
- No K8s manifests

### 5.2 Best Practice: Configuration-Driven Deployment

```
Environment Variables
        ↓
Template Engine (Helm/Kustomize)
        ↓
┌─ Docker Compose (dev/test)
├─ Kubernetes (staging/prod)
└─ Single-node Docker (local)
```

### 5.3 Recommended Hybrid Approach

#### New: `deployment/config/base.env` (Non-breaking)

```bash
# Shared configuration
AAS_INSTANCE_ID=aas-prod-1
AAS_SERVICE_NAME=aas-hub
AAS_NATS_URL=nats://nats-server:4222
AAS_NATS_SUBJECT=aas.events
AAS_EVENTS_NATS_DEDUPE_TTL=300
AAS_EVENTS_NATS_DEDUPE_MAX=8192

# Prometheus
PROMETHEUS_RETENTION_DAYS=100
PROMETHEUS_SCRAPE_INTERVAL=15s

# Grafana
GRAFANA_ADMIN_USER=admin
GRAFANA_ADMIN_PASSWORD=${GRAFANA_PASSWORD}

# AlertManager
ALERTMANAGER_WEBHOOK_URL=http://alertmanager:9093

# Application
LOG_LEVEL=info
WORKERS=4
```

#### New: `deployment/kustomize/base/kustomization.yaml` (K8s native)

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization

resources:
  - prometheus-deployment.yaml
  - grafana-deployment.yaml
  - alertmanager-deployment.yaml
  - nats-deployment.yaml

configMapGenerator:
  - name: aas-config
    envs:
      - ../../config/base.env

patchesStrategicMerge:
  - prometheus-patch.yaml
  - grafana-patch.yaml
```

#### New: `deployment/docker-compose.yml` (Universal template)

```yaml
version: '3.8'

services:
  # Application
  aas-hub:
    image: ${REGISTRY}/aas-hub:${VERSION:-latest}
    container_name: ${AAS_INSTANCE_ID:-aas-hub}
    ports:
      - "8080:8080"
    environment:
      - AAS_INSTANCE_ID=${AAS_INSTANCE_ID}
      - AAS_NATS_URL=${AAS_NATS_URL}
      - PROMETHEUS_METRICS_PORT=9090
    depends_on:
      - nats
      - prometheus

  # Observability
  prometheus:
    image: prom/prometheus:${PROMETHEUS_VERSION:-latest}
    container_name: prometheus
    ports:
      - "9090:9090"
    environment:
      - PROMETHEUS_RETENTION_DAYS=${PROMETHEUS_RETENTION_DAYS:-100}
    volumes:
      - ./monitoring/prometheus/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    command:
      - '--config.file=/etc/prometheus/prometheus.yml'
      - '--storage.tsdb.path=/prometheus'
      - '--storage.tsdb.retention.time=${PROMETHEUS_RETENTION_DAYS:-100}d'

  grafana:
    image: grafana/grafana:${GRAFANA_VERSION:-latest}
    container_name: grafana
    ports:
      - "3000:3000"
    environment:
      - GF_SECURITY_ADMIN_USER=${GRAFANA_ADMIN_USER}
      - GF_SECURITY_ADMIN_PASSWORD=${GRAFANA_ADMIN_PASSWORD}
    depends_on:
      - prometheus
    volumes:
      - grafana-data:/var/lib/grafana

  alertmanager:
    image: prom/alertmanager:${ALERTMANAGER_VERSION:-latest}
    container_name: alertmanager
    ports:
      - "9093:9093"
    volumes:
      - ./monitoring/alertmanager/alertmanager.yml:/etc/alertmanager/alertmanager.yml:ro
      - alertmanager-data:/alertmanager

  # Messaging
  nats:
    image: nats:${NATS_VERSION:-2.10}
    container_name: ${AAS_NATS_HOST:-nats-server}
    ports:
      - "4222:4222"
      - "8222:8222"
    environment:
      - NATS_AUTH_TOKEN=${NATS_AUTH_TOKEN}
    volumes:
      - ./nats/nats.conf:/etc/nats/nats.conf:ro
      - nats-data:/data
    command: ["-c", "/etc/nats/nats.conf"]

volumes:
  prometheus-data:
  grafana-data:
  alertmanager-data:
  nats-data:
```

#### New: `deployment/kubernetes/prometheus-deployment.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: prometheus
  labels:
    app: prometheus
spec:
  replicas: ${PROMETHEUS_REPLICAS:-1}
  selector:
    matchLabels:
      app: prometheus
  template:
    metadata:
      labels:
        app: prometheus
    spec:
      containers:
      - name: prometheus
        image: prom/prometheus:${PROMETHEUS_VERSION}
        ports:
        - containerPort: 9090
        env:
        - name: PROMETHEUS_RETENTION_DAYS
          valueFrom:
            configMapKeyRef:
              name: aas-config
              key: PROMETHEUS_RETENTION_DAYS
        resources:
          requests:
            memory: "512Mi"
            cpu: "250m"
          limits:
            memory: "2Gi"
            cpu: "1000m"
        volumeMounts:
        - name: config
          mountPath: /etc/prometheus
        - name: data
          mountPath: /prometheus
      volumes:
      - name: config
        configMap:
          name: prometheus-config
      - name: data
        persistentVolumeClaim:
          claimName: prometheus-pvc
---
apiVersion: v1
kind: Service
metadata:
  name: prometheus
spec:
  selector:
    app: prometheus
  ports:
  - port: 9090
    targetPort: 9090
  type: ClusterIP
```

#### Deployment Instructions

**Development (Docker Compose):**
```bash
# Single machine with all services
docker-compose -f deployment/docker-compose.yml up -d

# Or with overrides
export AAS_INSTANCE_ID=aas-dev-local
export PROMETHEUS_RETENTION_DAYS=7
docker-compose -f deployment/docker-compose.yml up -d
```

**Production (Kubernetes):**
```bash
# Deploy with Kustomize
kubectl apply -k deployment/kustomize/base

# Or with environment overlay
kubectl apply -k deployment/kustomize/overlays/prod
```

**CI/CD (GitHub Actions):**
```yaml
name: Deploy AAS

on:
  push:
    branches: [main]

env:
  REGISTRY: ghcr.io/aarogaming
  VERSION: ${{ github.sha }}

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      
      - name: Build Docker image
        run: docker build -t ${{ env.REGISTRY }}/aas-hub:${{ env.VERSION }} .
      
      - name: Deploy to K8s
        run: |
          kubectl set image deployment/aas-hub \
            aas-hub=${{ env.REGISTRY }}/aas-hub:${{ env.VERSION }}
```

---

## IMPLEMENTATION ROADMAP

### Phase 1: Webhook Unification (Week 1-2)
1. Create `core/webhook/unified_adapter.py`
2. Refactor LinearWebhookHandler to use adapter
3. Add webhook sender to NotificationSystem
4. Add webhook endpoint registration API
5. Tests: signature verification, retry logic, deduplication

### Phase 2: Metrics Aggregation (Week 3-4)
1. Create `core/metrics/aggregator.py`
2. Implement collectors for Mesh, Game, Cost systems
3. Add `/metrics` endpoint
4. Add `/metrics/health` diagnostic endpoint
5. Tests: collector registration, metric export, cardinality limits

### Phase 3: Event-to-Webhook Bridge (Week 4)
1. Create `core/event_sinks/webhook_sink.py`
2. Integrate with EventBus
3. Add event filtering support
4. Tests: event routing, filtered delivery

### Phase 4: Cost-Metrics Bridge (Week 5)
1. Create `core/metrics/cost_bridge.py`
2. Implement attribution rules
3. Add budget alerts
4. Feed cost forecasts to AlertManager
5. Tests: metric attribution, budget overage detection

### Phase 5: Deployment Consolidation (Week 5-6)
1. Create environment-driven compose file
2. Add Kubernetes manifests
3. Create Kustomize overlays for dev/staging/prod
4. Add CI/CD pipeline
5. Tests: multi-instance deployment, config propagation

---

## PATTERNS REFERENCE

### Adapter Pattern (Unified Webhook)
```
Source → [Adapter] → Universal Interface → Sinks
Linear     ↓         WebhookEnvelope     Webhook
Alert      ↓         {id, type, ...}     AlertMgr
Custom     ↓                             Slack
```

**Benefits:**
- Multiple sources → single handler
- Consistent naming & structure
- Easy to extend

### Collector Pattern (Metrics Aggregation)
```
System A → [Collector A] ←
System B → [Collector B] ├→ [Aggregator] → /metrics endpoint
System C → [Collector C] ↓
```

**Benefits:**
- Decoupled metrics export
- No modification to source systems
- Unified Prometheus interface

### Event Sink Pattern (Event Routing)
```
EventBus → Subscribers
        ↓
        → WebSocket Sink
        → NATS Sink
        → Webhook Sink (new)
        → Custom Sink
```

**Benefits:**
- Pluggable output destinations
- Async, non-blocking fanout
- Stats/monitoring per sink

---

## VALIDATION CHECKLIST

### Code Changes
- [ ] No modifications to existing interfaces (backward compatible)
- [ ] All new code in separate modules (`core/webhook/`, `core/metrics/`, etc.)
- [ ] Proper logging & observability
- [ ] Type hints on all functions
- [ ] Error handling & retry logic

### Testing
- [ ] Unit tests for each adapter
- [ ] Integration tests for cross-system flows
- [ ] Load tests for webhook delivery (100+ events/sec)
- [ ] Metric cardinality bounds (< 1000 active metrics)
- [ ] Event deduplication correctness

### Documentation
- [ ] Updated README with new modules
- [ ] Architecture diagrams (ASCII or images)
- [ ] API reference for new interfaces
- [ ] Deployment guide (Docker, K8s)
- [ ] Configuration examples

---

## CONCLUSION

The recommended hybrid approach:

1. **Unifies webhooks** via adapter pattern → single interface for Linear, AlertManager, custom
2. **Aggregates metrics** via collector pattern → single `/metrics` endpoint from multiple systems
3. **Bridges events to webhooks** → event-driven webhook delivery
4. **Connects cost to metrics** → bidirectional cost attribution & budgeting
5. **Supports both Docker & K8s** → configuration-driven deployment

**Key Benefits:**
- **Minimal changes:** Each new module is independent, non-breaking
- **Maximum reuse:** Adapters compose existing systems
- **Industry standard:** Prometheus, Kubernetes, event-driven patterns
- **Scalable:** Supports 10x growth in metrics/events/webhooks

**Next Steps:**
1. Review and approve patterns
2. Create feature branches for each phase
3. Implement Phase 1 (Webhook Unification) first
4. Gather feedback before Phase 2+
