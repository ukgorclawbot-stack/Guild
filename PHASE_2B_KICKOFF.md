# Phase 2B Kickoff - Let's Get to Work

**Date**: March 28, 2026  
**What**: Phase 2B Extended Monitoring  
**When**: Starting now

---

## What Phase 2A Got Us

- Webhook handler that can detect AlertManager/Linear/mesh event formats
- Metrics hub that tracks provider topology, costs, latency
- Alert generation from metrics + event correlation
- Prometheus/AlertManager/Grafana stack
- NATS integration with mesh coordinator
- 91 passing tests, Helm chart, docs

Solid base. Works. Time to build on it.

---

## Phase 2B: What We're Adding

### Tier 1 (Next 3-4 weeks)

1. **Custom Metrics** (3-4 days)
   - Apps can POST metrics to `/metrics/custom/submit`
   - We store them, expose in `/metrics` for Prometheus
   - Just like Phase 2A metrics but user-defined

2. **Multi-Region** (1-2 weeks)
   - Deploy Phase 2A monitoring in 3 regions (US, EU, APAC)
   - Prometheus federates metrics from all regions to a central hub
   - Global dashboards show cross-region health
   - Regional dashboards drill down per region

3. **HA Coordinator** (1 week)
   - Right now: point-to-point NATS to one coordinator
   - Problem: if coordinator dies, we lose events
   - Fix: connect to 3+ coordinators, queue events locally, replay when we reconnect
   - No duplicates (idempotency handler)

### Tier 2 & 3 (Later)

- Advanced anomaly detection (ML stuff - Prophet, LSTM)
- Distributed tracing (APM integration)
- Auto-remediation (automated actions)

Deferring these because Tier 1 gets us the core reliability.

---

## The Decisions We're Making

### How many regions?
**3 regions**: US-West, EU-West, APAC-Southeast
- Covers regulatory zones (US, GDPR, APAC)
- Manageable complexity
- 3x cost is reasonable for global coverage

### How do we handle coordinator failover?
**Active-passive with local event queue**
- Primary coordinator + 2 replicas
- NATS client connects to all 3, uses whoever's available
- Local queue stores events while all coordinators are down
- Idempotency prevents duplicate processing on reconnect

### Anomaly detection approach?
**Statistical models for now, ML later**
- Isolation forest (weird patterns in provider availability)
- Z-score (metric deviations)
- We can add Prophet/LSTM in Tier 2
- Faster to ship, sufficient for production

### Distributed tracing?
**Design it now, implement later**
- We'll design span generation as pluggable exporter
- Tier 2: pick a backend (Jaeger, Tempo, Datadog) and integrate
- Not critical for Tier 1, want to focus on core reliability first

### How do custom metrics work?
**Applications POST metrics to us**
- Endpoint: `/metrics/custom/submit`
- We validate the schema, check cardinality limits, set TTL
- Output in Prometheus format
- Simple, no extra scrape targets needed

### Auto-remediation?
**Framework only for Tier 1**
- We'll stub out the coordinator API client
- Tier 2: add graceful drain + rebalance
- Tier 3: add scale/restart actions
- Don't want to break things, so we're being conservative

---

## What Needs to Happen

### Right now (today)

1. Read this doc
2. Align on the decisions above
3. Create feature branches:
   - `feature/custom-metrics-framework`
   - `feature/ha-coordinator-integration`
   - `feature/multi-region-monitoring`

### Week 1

**Custom Metrics (Days 1-4)**:
- New file: `core/metrics/custom_registry.py`
- Endpoint: `/metrics/custom/submit` on web_server.py
- Tests: ~30 tests for validation, TTL, cardinality
- Docs: API guide + examples

**HA Coordinator (Days 3-7)** (parallel with custom metrics):
- New file: `core/events/event_queue.py` (store events while disconnected)
- New file: `core/events/idempotency.py` (prevent duplicates)
- Update: `core/events/mesh_event_subscriber.py` (use NATS clustering)
- Tests: ~20 tests for failover, replay, deduplication
- Docs: failover guide

**Multi-Region (Days 8-14)**:
- Helm: add multi-region values
- Prometheus: federation config
- Grafana: global + regional dashboards
- Tests: ~20 tests for federation, region labels
- Docs: multi-region deployment guide

### Success looks like

- 161 tests passing (91 from Phase 2A + 70 new)
- Custom metrics showing up in Prometheus
- Coordinator failover working (tested)
- Global dashboards showing data from all regions
- All code merged, documented, ready to run

---

## Architecture (No Corporate Bullshit)

Phase 2A is modular. We extend it:

```
Phase 2A Webhook
    ↓
Phase 2A MetricsHub (fixed metrics)
    ↓ (extends)
Phase 2B CustomMetrics (user-defined metrics)
    ↓
Prometheus /metrics endpoint
```

```
Phase 2A MeshEventSubscriber (single NATS connection)
    ↓ (upgrades to)
Phase 2B with HA (NATS cluster, event queue, idempotency)
```

```
Phase 2A Prometheus (single region)
    ↓ (extends to)
Phase 2B with Regional Prometheus instances
    ↓ (federate to)
Central Prometheus Hub
    ↓
Global Grafana Dashboards
```

No major rewrites. Build on what works.

---

## Risks (Real Talk)

| What | How we handle it |
|------|-----------------|
| Custom metrics blow up cardinality | Label validation, cardinality limits, TTL |
| Coordinator failover is messy | Idempotency handler + event queue |
| Prometheus federation is slow | Use local Prometheus first, federation as secondary |
| Multi-region network breaks | Each region independent, federation gracefully degrades |
| We bite off too much | Fixed 3-4 week timeline, defer Tier 2 |

---

## Files We're Creating

**Phase 2B Tier 1**:

```
core/metrics/
  └─ custom_registry.py (NEW, ~300 lines)

core/events/
  ├─ event_queue.py (NEW, ~250 lines)
  ├─ idempotency.py (NEW, ~150 lines)
  └─ mesh_event_subscriber.py (UPDATE, add clustering)

k8s/helm/monitoring/
  └─ values-multiregion.yaml (NEW)

tests/
  ├─ test_custom_metrics.py (NEW, ~30 tests)
  ├─ test_ha_coordinator.py (NEW, ~20 tests)
  └─ test_multi_region.py (NEW, ~20 tests)

monitoring/
  ├─ CUSTOM_METRICS_GUIDE.md (NEW)
  ├─ HA_COORDINATOR_GUIDE.md (NEW)
  └─ MULTI_REGION_GUIDE.md (NEW)
```

---

## Code Examples (What We're Building)

**Custom Metrics Endpoint**:
```python
@app.post("/metrics/custom/submit")
async def submit_custom_metrics(request):
    data = await request.json()
    
    # Validate: metric name, labels, cardinality
    if not is_valid_metric(data):
        return 400, "invalid metric"
    
    # Store with TTL
    custom_registry.submit_metric(data)
    return 200, "ok"
```

**Event Queue** (for HA):
```python
class EventQueue:
    def enqueue(self, event):
        # Store while coordinators are down
        self.queue.append(event)
    
    def dequeue_all(self):
        # Get all events when reconnected
        return list(self.queue)
```

**Idempotency** (prevent duplicates):
```python
class IdempotencyHandler:
    def is_duplicate(self, event_id):
        # Check if we've seen this event
        return event_id in self.seen_events
    
    def mark_processed(self, event_id):
        # Remember we processed it
        self.seen_events.add(event_id)
```

---

## Testing Strategy

**Custom Metrics**:
- Valid/invalid metric submission
- Cardinality limits enforced
- TTL cleanup works
- Prometheus format correct

**HA Coordinator**:
- Failover to replica when primary dies
- Event queue stores while disconnected
- Queued events replay on reconnect
- No duplicates (idempotency works)

**Multi-Region**:
- Central Prometheus scrapes all regions
- Metrics have region labels
- Global dashboard aggregates
- Regional drill-down filters correctly

---

## Next Step

Pick which track you want to start on:
1. Custom Metrics (quickest, no dependencies)
2. HA Coordinator (critical, can start immediately)
3. Multi-Region (infrastructure, depends on custom metrics working)

Or run all three in parallel if we've got the people.

**Let's ship it.**

