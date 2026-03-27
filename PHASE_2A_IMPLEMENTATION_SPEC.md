# Phase 2A Implementation Specification

**Based on Your Decisions**  
**Date**: March 27, 2026  
**Status**: Ready for Implementation  

---

## Confirmed Architecture

### 1. Webhook Layer: Hybrid Approach
```
core/webhook/ (NEW MODULE)
├── unified_adapter.py     - AlertEnvelope + format conversion
├── router.py              - UnifiedWebhookRouter with rules
└── handlers.py            - SlackHandler, MetricsHandler, EventBusHandler

core/notification_system.py (EXTENDED)
├── New methods: send_normalized(), send_with_routing()
├── Integrates: webhook handlers from core/webhook/
└── Maintains: backward compatibility with existing channels
```

**Pattern**: Input format agnostic → normalized envelope → routing engine → handlers

### 2. Metrics Layer: Hub Pattern
```
core/mesh_metrics.py (EXTENDED)
├── MeshTopologyMetrics (40 lines added)
└── New metrics: providers_by_capability, ad_success_rate, consensus_lag

core/metrics/ (NEW MODULE)
└── hub.py - MetricsHub class aggregates all sources

core/mesh/ (EXTENDED)
└── topology_detector.py - Tracks topology changes, emits churn metrics
```

**Pattern**: Multiple sources → Hub → unified Prometheus export

### 3. Event Alerting: Event-Driven
```
core/events/ (NEW MODULE)
├── alert_generator.py     - Converts events to AlertManager alerts
├── event_correlator.py    - Multi-event pattern detection
└── mesh_event_subscriber.py - NATS listener

core/notification_system.py (EXTENDED)
└── send_alert_to_alertmanager() - Direct AlertManager API
```

**Pattern**: NATS events → rules engine → threshold checks → AlertManager

### 4. Configuration: Fully Configurable
```
config/ (NEW DIRECTORY)
├── event_rules.yaml       - Topics + alert name mappings
├── alert_thresholds.yaml  - Failure counts, lag limits
└── webhook_routes.yaml    - Routing rules for alerts
```

**Key Thresholds**:
- Advertisement failures: 3+ per minute → warning
- Heartbeat timeouts: 1+ → critical
- Consensus lag: 100+ events → warning
- Provider churn: 5+ changes per minute → info

### 5. Dashboards: Interlinked
```
monitoring/grafana-provisioning/dashboards/
├── coordinator.json       - Existing (unchanged)
├── mesh-topology.json     - NEW (providers, capabilities, churn)
└── mesh-costs.json        - NEW (cost/op, SLA compliance, budget)

Links:
- coordinator → mesh-topology (drill down on providers)
- mesh-topology → mesh-costs (cost impact analysis)
- mesh-costs → coordinator (performance correlation)
```

### 6. Kubernetes: Full Helm Charts
```
k8s/helm/monitoring/
├── Chart.yaml
├── values.yaml            - Configuration for Docker Compose + K8s
└── templates/
    ├── mesh-api-deployment.yaml
    ├── mesh-api-service.yaml
    ├── mesh-api-configmap.yaml    - Config files
    └── mesh-api-hpa.yaml          - HPA for scaling

Can deploy:
- Docker Compose: use values.yaml defaults
- Minikube: helm install -f values-minikube.yaml
- Cloud: helm install -f values-prod.yaml
```

### 7. Cost Analytics: Bi-directional Sync
```
Prometheus exports cost metrics:
- mesh_cost_per_operation_usd
- mesh_sla_compliance_percent
- mesh_budget_remaining_usd
- mesh_projected_budget_overrun_usd

Cost Analytics reads Prometheus metrics:
- Error rates → cost impact
- Latency → cost multiplier
- Resource usage → billing calculation

Feedback loop:
- High cost → alert triggered
- Alert → routing decision
- Routing → workload change
- Workload → cost change (monitored)
```

---

## Implementation Sequence (TDD Approach)

### Phase 2A.1: Webhook Unification (2-2.5 hours)

**Tests First**:
```python
tests/test_unified_webhook.py (120 lines)
├── test_alertmanager_to_envelope()
├── test_linear_to_envelope()
├── test_mesh_event_to_envelope()
├── test_router_by_severity()
├── test_router_by_topic()
└── test_webhook_endpoint()
```

**Implementation**:
```python
core/webhook/unified_adapter.py (100 lines)
├── AlertEnvelope dataclass + validators
└── from_alertmanager(), from_linear(), from_mesh_event()

core/webhook/router.py (80 lines)
├── UnifiedWebhookRouter class
├── route() method with rules
└── Pattern matching engine

core/webhook/handlers.py (120 lines)
├── SlackHandler.send()
├── MetricsHandler.send()
├── EventBusHandler.send()
└── LinearForwarder.send()

core/notification_system.py (+30 lines)
├── send_normalized(envelope)
└── send_with_routing(envelope, rules)
```

### Phase 2A.2: Metrics Aggregation (2 hours)

**Tests First**:
```python
tests/test_metrics_hub.py (100 lines)
├── test_topology_metrics_creation()
├── test_topology_update()
├── test_metrics_aggregation()
├── test_cost_metrics_export()
└── test_prometheus_format()
```

**Implementation**:
```python
core/mesh_metrics.py (+40 lines)
├── MeshTopologyMetrics class
├── New gauge/counter definitions
└── update_topology_from_coordinator()

core/metrics/hub.py (120 lines)
├── MetricsHub aggregator
├── update_all_metrics()
└── generate_prometheus()

core/mesh/topology_detector.py (80 lines)
├── MeshTopologyDetector class
├── scan_coordinator()
└── track_changes()
```

### Phase 2A.3: Event-to-Alert Bridge (2 hours)

**Tests First**:
```python
tests/test_event_alerting.py (120 lines)
├── test_event_to_alert_conversion()
├── test_threshold_checking()
├── test_event_correlation()
├── test_alertmanager_api_call()
└── test_configurable_rules()
```

**Implementation**:
```python
core/events/alert_generator.py (100 lines)
├── EventAlertGenerator class
├── process_event(event)
└── _get_event_count() with window

core/events/event_correlator.py (80 lines)
├── EventCorrelator class
├── add_event() + _detect_patterns()
└── Pattern definitions

core/events/mesh_event_subscriber.py (80 lines)
├── MeshEventSubscriber class
├── subscribe_to_topics()
└── NATS listener loop

config/event_rules.yaml (50 lines)
├── Topic → AlertName mappings
├── Thresholds per topic
└── Severity levels

core/notification_system.py (+20 lines)
├── send_alert_to_alertmanager()
```

### Phase 2A.4: Dashboards & Configuration (1.5 hours)

**Dashboard Creation**:
```python
monitoring/grafana-provisioning/dashboards/
├── mesh-topology.json (6 panels)
│   ├── Providers per Capability
│   ├── Advertisement Success Rate
│   ├── Capability Churn
│   ├── Consensus Lag
│   ├── Provider Health Distribution
│   └── Heartbeat Failures
└── mesh-costs.json (5 panels)
    ├── Cost per Operation
    ├── SLA Compliance (Latency, Availability, Errors)
    ├── Budget Remaining
    ├── Projected Overrun
    └── Cost Trend

Links: Dashboard variables + drill-down links
```

**Configuration Files**:
```yaml
config/alert_thresholds.yaml (40 lines)
├── advertisement_failures: 3/min
├── heartbeat_timeout: 1 event
├── consensus_lag: 100 events
└── provider_churn: 5/min

config/webhook_routes.yaml (30 lines)
├── critical → immediate notify
├── warning → batch notify (5m)
└── info → daily digest

config/event_topics.yaml (20 lines)
├── Subscribed topics list
├── Enabled/disabled per environment
```

### Phase 2A.5: Kubernetes Preparation (1.5 hours)

**Helm Charts**:
```yaml
k8s/helm/monitoring/
├── Chart.yaml (metadata)
├── values.yaml (defaults for all environments)
├── values-docker-compose.yaml (local overrides)
├── values-minikube.yaml (testing K8s)
└── values-prod.yaml (production)

templates/
├── mesh-api-deployment.yaml
├── mesh-api-service.yaml
├── mesh-api-configmap.yaml
├── mesh-api-hpa.yaml (HPA for scaling)
├── mesh-api-pdb.yaml (Pod disruption budgets)
└── NOTES.txt (deployment instructions)
```

---

## Total Effort

- **Phase 2A.1** (Webhooks): 2-2.5 hours
- **Phase 2A.2** (Metrics): 2 hours
- **Phase 2A.3** (Events): 2 hours
- **Phase 2A.4** (Dashboards): 1.5 hours
- **Phase 2A.5** (K8s): 1.5 hours
- **Documentation**: 1 hour
- **Integration Testing**: 1 hour

**Total: 9-10 hours across multiple sessions**

Can be split into:
- **Session 1** (3 hours): Webhook + basic tests
- **Session 2** (3 hours): Metrics + integration
- **Session 3** (2 hours): Events + dashboards
- **Session 4** (1-2 hours): K8s + docs

---

## Success Criteria

### Webhooks
- [x] AlertManager → Slack within 60s
- [x] Linear events → webhook handler
- [x] Custom mesh events → web
