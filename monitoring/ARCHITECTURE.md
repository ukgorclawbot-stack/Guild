# Monitoring System Architecture

**Purpose**: Understanding how the monitoring system works and how all pieces fit together  
**Audience**: System maintainer (you)  
**Last Updated**: March 27, 2026  

---

## Table of Contents

1. [System Overview](#system-overview)
2. [Component Architecture](#component-architecture)
3. [Data Flow](#data-flow)
4. [Service Communication](#service-communication)
5. [Deployment Architecture](#deployment-architecture)
6. [Storage Architecture](#storage-architecture)
7. [Alert Flow](#alert-flow)
8. [Scalability Considerations](#scalability-considerations)

---

## System Overview

### What This System Does

This is a **monitoring, alerting, and observability stack** for the Mesh Directory Coordinator system. It:

1. **Collects** metrics from the Mesh Coordinator and infrastructure
2. **Stores** metrics in a time-series database (Prometheus)
3. **Analyzes** metrics against alert rules to detect problems
4. **Visualizes** metrics in dashboards (Grafana)
5. **Routes** alerts to you when problems are detected (AlertManager)

### Why Each Component Exists

| Component | Why | What It Does |
|-----------|-----|-------------|
| **Prometheus** | Central metric database | Scrapes targets, stores time-series data, evaluates alert rules |
| **Grafana** | Human visualization | Displays metrics in dashboards and graphs |
| **AlertManager** | Notification routing | Routes alerts to appropriate channels (console, Slack, PagerDuty, etc.) |
| **Node Exporter** | Infrastructure monitoring | Collects host OS metrics (CPU, memory, disk, network) |
| **cAdvisor** | Container monitoring | Collects Docker container metrics (memory, CPU, I/O) |

---

## Component Architecture

### Prometheus

**Role**: The heart of the system - stores all metrics and evaluates alert rules

```
┌─────────────────────────────────────────────┐
│        PROMETHEUS                           │
│  ┌────────────────────────────────────────┐ │
│  │  Time-Series Database (TSDB)           │ │
│  │  • Stores metrics with timestamps      │ │
│  │  • Indexes by metric name + labels     │ │
│  │  • Retention: 30d (configurable)       │ │
│  └────────────────────────────────────────┘ │
│                                             │
│  ┌────────────────────────────────────────┐ │
│  │  Scrape Manager                        │ │
│  │  • Pulls metrics from targets          │ │
│  │  • Every 15 seconds by default         │ │
│  │  • Handles authentication + retries    │ │
│  └────────────────────────────────────────┘ │
│                                             │
│  ┌────────────────────────────────────────┐ │
│  │  Rule Evaluator                        │ │
│  │  • Evaluates alert rules every 30s     │ │
│  │  • Evaluates recording rules every 30s │ │
│  │  • Sends alerts to AlertManager        │ │
│  └────────────────────────────────────────┘ │
│                                             │
│  ┌────────────────────────────────────────┐ │
│  │  Query Engine                          │ │
│  │  • PromQL language for queries         │ │
│  │  • Used by Grafana & Web UI            │ │
│  └────────────────────────────────────────┘ │
└─────────────────────────────────────────────┘
```

**Key Features**:
- Automatically indexes all label combinations
- Pull-based model (scrapes targets, targets don't push)
- Local storage on disk (no need for separate database)
- Built-in query language (PromQL)

**Storage Location**: `monitoring/prometheus/data/`

---

### Grafana

**Role**: Visualizes metrics and provides alerting dashboard

```
┌─────────────────────────────────────────────┐
│        GRAFANA                              │
│  ┌────────────────────────────────────────┐ │
│  │  Web UI (http://localhost:3000)        │ │
│  │  • Dashboards (visualized metrics)     │ │
│  │  • Alerting rules configuration        │ │
│  │  • User authentication                 │ │
│  └────────────────────────────────────────┘ │
│                                             │
│  ┌────────────────────────────────────────┐ │
│  │  Data Source Manager                   │ │
│  │  • Pre-configured with Prometheus      │ │
│  │  • Queries Prometheus API for graphs   │ │
│  └────────────────────────────────────────┘ │
│                                             │
│  ┌────────────────────────────────────────┐ │
│  │  Dashboard Provisioning                │ │
│  │  • Auto-loads dashboards from files    │ │
│  │  • "Mesh Coordinator Dashboard"        │ │
│  │  • Pre-configured panels               │ │
│  └────────────────────────────────────────┘ │
└─────────────────────────────────────────────┘
```

**Key Features**:
- Beautiful graphs and visualizations
- Multiple panel types (graph, stat, gauge, etc.)
- Auto-refreshing dashboards
- Annotation support (mark events on graphs)
- Alert state visibility

**Configuration**: `monitoring/grafana-provisioning/`

---

### AlertManager

**Role**: Routes alerts to appropriate channels based on severity

```
┌─────────────────────────────────────────────────────────┐
│        ALERTMANAGER                                     │
│  ┌───────────────────────────────────────────────────┐  │
│  │  Alert Receiver                                   │  │
│  │  • Listens on port 9093                           │  │
│  │  • Receives alerts from Prometheus                │  │
│  │  • Deduplicates identical alerts                  │  │
│  └───────────────────────────────────────────────────┘  │
│                                                         │
│  ┌───────────────────────────────────────────────────┐  │
│  │  Router (Routes by Severity)                      │  │
│  │                                                   │  │
│  │  severity: critical                               │  │
│  │    ↓ (repeat: 5m) → mesh-critical receiver        │  │
│  │                                                   │  │
│  │  severity: warning                                │  │
│  │    ↓ (repeat: 1h) → mesh-alerts receiver          │  │
│  │                                                   │  │
│  │  severity: info                                   │  │
│  │    ↓ (repeat: 1d) → mesh-info receiver            │  │
│  └───────────────────────────────────────────────────┘  │
│                                                         │
│  ┌───────────────────────────────────────────────────┐  │
│  │  Inhibition Engine                                │  │
│  │  • Suppresses lower-severity alerts when          │  │
│  │    higher-severity alert exists                   │  │
│  │  • Reduces alert fatigue                          │  │
│  │  • Example: suppress "warning" when "critical"    │  │
│  │    is already firing                              │  │
│  └───────────────────────────────────────────────────┘  │
│                                                         │
│  ┌───────────────────────────────────────────────────┐  │
│  │  Notification Senders                             │  │
│  │  • Currently: empty (ready for Slack)             │  │
│  │  • Support for: Slack, PagerDuty, Email, etc.    │  │
│  └───────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────┘
```

**Key Features**:
- Routes alerts based on configurable rules
- Groups similar alerts together
- Prevents alert storms with inhibition rules
- Automatically repeats alerts at intervals
- No persistent storage (stateless)

**Configuration**: `monitoring/alertmanager.yml`

---

### Node Exporter

**Role**: Collects host operating system metrics

```
┌────────────────────────────────────┐
│    NODE EXPORTER                   │
│  ┌────────────────────────────────┐│
│  │  Metric Collectors              ││
│  │  • /proc filesystem metrics     ││
│  │  • CPU, memory, disk, network   ││
│  │  • System uptime, load average  ││
│  │  • Filesystem usage             ││
│  │  • Network connections          ││
│  └────────────────────────────────┘│
│                                    │
│  Exposes on port 9100              │
│  Text-based format (~1000 lines)   │
└────────────────────────────────────┘
```

**What It Monitors**:
- CPU utilization
- Memory (free, available, used)
- Disk space (total, used, available)
- Filesystem mount points
- Network interfaces (bytes in/out)
- System load average
- System uptime
- And ~100+ other metrics

**Data Source**: Linux `/proc` and `/sys` filesystems

---

### cAdvisor

**Role**: Collects Docker container metrics

```
┌────────────────────────────────────┐
│    CADVISOR (Container Advisor)    │
│  ┌────────────────────────────────┐│
│  │  Container Metric Collectors    ││
│  │  • CPU usage per container      ││
│  │  • Memory usage per container   ││
│  │  • I/O operations per container ││
│  │  • Network stats per container  ││
│  │  • Reads from Docker daemon     ││
│  └────────────────────────────────┘│
│                                    │
│  Exposes on port 8080              │
│  Prometheus-format metrics         │
└────────────────────────────────────┘
```

**What It Monitors**:
- Per-container CPU usage
- Per-container memory usage
- Per-container network I/O
- Per-container block device I/O
- Container uptime
- Container lifecycle events

**Data Source**: Docker daemon `/var/run/docker.sock`

---

## Data Flow

### Complete Request Path for "Is Mesh Coordinator Down?"

```
1. MESH COORDINATOR (Port 8000)
   ├─ Provides metrics endpoint: /metrics
   └─ Exposes Prometheus-format metrics

2. PROMETHEUS (Every 15 seconds)
   ├─ Scrapes: http://mesh-coordinator:8000/metrics
   ├─ Stores metrics in TSDB
   └─ Labels each with job="mesh-coordinator"

3. PROMETHEUS RULE EVALUATOR (Every 30 seconds)
   ├─ Evaluates: up{job="mesh-coordinator"} == 0
   ├─ Checks: "Is metric 'up' equal to 0?"
   ├─ For how long: "for: 2m" (wait 2 minutes)
   └─ If true for 2m: Fire alert

4. PROMETHEUS SENDS ALERT
   ├─ Sends to: http://alertmanager:9093/api/v1/alerts
   ├─ Includes: AlertName, Labels, Annotations, Timestamp
   └─ Example: {alertname: "MeshCoordinatorDown", severity: "critical"}

5. ALERTMANAGER RECEIVES
   ├─ Deduplicates alert (haven't seen this exact one?)
   ├─ Applies routing rules: severity=critical → mesh-critical
   ├─ Checks inhibition rules
   ├─ Groups with similar alerts
   └─ Repeats every 5 minutes (until fixed)

6. GRAFANA DISPLAYS
   ├─ Queries Prometheus API: /api/v1/alerts
   ├─ Shows firing alerts in dashboard
   ├─ Red background on Mesh Coordinator panel
   └─ You see the problem
```

---

### Metric Lifecycle

```
MINUTE 1:
┌──────────────────────────────────────────────────┐
│ Mesh Coordinator metric endpoint: up = 1         │
│ (Service is healthy)                             │
└──────────────────────────────────────────────────┘
         │
         ▼ (Prometheus scrapes)
┌──────────────────────────────────────────────────┐
│ Prometheus stores:                               │
│ up{job="mesh-coordinator"} = 1 at 14:00:00       │
└──────────────────────────────────────────────────┘

MINUTE 2:
┌──────────────────────────────────────────────────┐
│ Mesh Coordinator crashes                         │
│ Metrics endpoint no longer responds              │
└──────────────────────────────────────────────────┘
         │
         ▼ (Prometheus scrape fails)
┌──────────────────────────────────────────────────┐
│ Prometheus stores:                               │
│ up{job="mesh-coordinator"} = 0 at 14:00:15       │
└──────────────────────────────────────────────────┘

MINUTE 3-4:
┌──────────────────────────────────────────────────┐
│ Alert rule waits (for: 2m)                       │
│ up{job="mesh-coordinator"} == 0 for 120 seconds? │
│ Still waiting... still down... still waiting...  │
└──────────────────────────────────────────────────┘

MINUTE 5:
┌──────────────────────────────────────────────────┐
│ Alert condition met: down for 2+ minutes         │
│ FIRE: MeshCoordinatorDown alert                  │
└──────────────────────────────────────────────────┘
         │
         ▼ (To AlertManager)
┌──────────────────────────────────────────────────┐
│ AlertManager routes: severity=critical           │
│ Sends to: mesh-critical receiver                 │
└──────────────────────────────────────────────────┘
         │
         ▼ (Grafana queries)
┌──────────────────────────────────────────────────┐
│ You see red alert on dashboard                   │
│ Now you can investigate and restart service      │
└──────────────────────────────────────────────────┘
```

---

## Service Communication

### Network Diagram

```
┌──────────────────────────────────────────────────────────┐
│                    YOUR MACHINE                          │
│                                                          │
│  ┌────────────────────────────────────────────────────┐ │
│  │         Docker Network: monitoring-net             │ │
│  │                                                    │ │
│  │  ┌──────────────┐  ┌──────────────┐ ┌──────────┐ │ │
│  │  │ Prometheus   │  │ Grafana      │ │AlertMgr  │ │ │
│  │  │ :9090        │  │ :3000        │ │:9093     │ │ │
│  │  │              │  │              │ │          │ │ │
│  │  │ Scrapes ▼    │  │ Queries ▶    │ │◀ Receives│ │ │
│  │  │              │  │              │ │  alerts  │ │ │
│  │  └──────────────┘  └──────────────┘ └──────────┘ │ │
│  │         ▲                    ▲            ▲        │ │
│  │         │ Metrics            │ UI        │        │ │
│  │         │ (JSON/text)        │ (HTTP)    │        │ │
│  │  ┌──────┴──────┐  ┌──────────┴─────┐ ┌──┴──────┐ │ │
│  │  │Node Exporter│  │   cAdvisor      │ │Prom     │ │ │
│  │  │ :9100       │  │   :8080         │ │(itself) │ │ │
│  │  └─────────────┘  └─────────────────┘ └─────────┘ │ │
│  │                                                    │ │
│  │  ┌──────────────────────────────────────────────┐ │ │
│  │  │  Mesh Coordinator (if running)               │ │ │
│  │  │  :8000 - Would provide /metrics endpoint     │ │ │
│  │  └──────────────────────────────────────────────┘ │ │
│  │                                                    │ │
│  └────────────────────────────────────────────────────┘ │
│                                                          │
│  ┌──────────────────────────────────────────────────────┐
│  │  HOST MACHINE (Linux/WSL)                            │
│  │  • Docker daemon running                             │
│  │  • Port 9090 exposed to host                         │
│  │  • Port 3000 exposed to host                         │
│  │  • Port 9093 exposed to host                         │
│  └──────────────────────────────────────────────────────┘
│                                                          │
│  YOU CAN ACCESS:                                        │
│  • http://localhost:9090  → Prometheus                  │
│  • http://localhost:3000  → Grafana                     │
│  • http://localhost:9093  → AlertManager                │
│  • http://localhost:9100  → Node Exporter               │
│  • http://localhost:8080  → cAdvisor                    │
└──────────────────────────────────────────────────────────┘
```

### Communication Matrix

| From | To | Protocol | Purpose | Frequency |
|------|-----|----------|---------|-----------|
| Prometheus | Node Exporter | HTTP GET :9100/metrics | Collect host metrics | Every 15s |
| Prometheus | cAdvisor | HTTP GET :8080/metrics | Collect container metrics | Every 15s |
| Prometheus | Mesh Coordinator | HTTP GET :8000/metrics | Collect app metrics | Every 30s |
| Prometheus | AlertManager | HTTP POST :9093/alerts | Send firing alerts | When triggered |
| Grafana | Prometheus | HTTP GET :9090/api/v1/* | Query metrics for graphs | Every 30s (dashboard refresh) |
| You | Prometheus | HTTP GET :9090 | Read metrics/alerts | Manual |
| You | Grafana | HTTP GET :3000 | View dashboards | Manual |
| You | AlertManager | HTTP GET :9093 | Check alert status | Manual |

---

## Deployment Architecture

### Local Development (Current)

```
┌─────────────────────────────────────┐
│   docker-compose.yml                │
│                                     │
│   ├─ prometheus service             │
│   │  ├─ image: prom/prometheus      │
│   │  ├─ ports: 9090                 │
│   │  └─ volumes: ./prometheus.yml   │
│   │           : ./prometheus-rules  │
│   │                                 │
│   ├─ grafana service                │
│   │  ├─ image: grafana/grafana      │
│   │  ├─ ports: 3000                 │
│   │  └─ volumes: provisioning/      │
│   │                                 │
│   ├─ alertmanager service           │
│   │  ├─ image: prom/alertmanager    │
│   │  ├─ ports: 9093                 │
│   │  └─ volumes: ./alertmanager.yml │
│   │                                 │
│   ├─ node-exporter service          │
│   │  ├─ image: prom/node-exporter   │
│   │  └─ ports: 9100                 │
│   │                                 │
│   └─ cadvisor service               │
│      ├─ image: gcr.io/cadvisor      │
│      └─ ports: 8080                 │
│                                     │
└─────────────────────────────────────┘
```

**Characteristics**:
- All services in single docker-compose file
- Easy start/stop: `docker-compose up/down`
- Data persisted to local volumes
- Perfect for development and learning

---

### Future: Kubernetes Deployment

```
┌─────────────────────────────────────┐
│  Kubernetes Cluster                 │
│                                     │
│  ┌──────────────────────────────┐   │
│  │ Prometheus Pod               │   │
│  │ • 2GB memory                 │   │
│  │ • 500m CPU                   │   │
│  │ • PersistentVolume: 100GB    │   │
│  └──────────────────────────────┘   │
│                                     │
│  ┌──────────────────────────────┐   │
│  │ Grafana Pod                  │   │
│  │ • Replica: 2 (HA)            │   │
│  │ • 512MB memory               │   │
│  │ • ConfigMaps for config      │   │
│  └──────────────────────────────┘   │
│                                     │
│  ┌──────────────────────────────┐   │
│  │ AlertManager Pod             │   │
│  │ • Replica: 3 (HA + mesh)     │   │
│  │ • Cluster communication      │   │
│  │ • ConfigMap for routing      │   │
│  └──────────────────────────────┘   │
│                                     │
│  + ServiceMonitor CRDs              │
│    (auto-configure scraping)        │
│                                     │
└─────────────────────────────────────┘
```

---

## Storage Architecture

### Prometheus Local Storage

```
monitoring/prometheus/
├─ data/
│  ├─ wal/                    # Write-Ahead Log
│  │  ├─ 00000000             # Current WAL segment
│  │  ├─ 00000001
│  │  └─ checkpoint.00000000  # Durability checkpoint
│  │
│  └─ BLOCKS/
│     ├─ 01ARZ3NDEKTSV4RRFFQ (compressed blocks)
│     │  ├─ index
│     │  ├─ chunks/
│     │  │  ├─ 000001
│     │  │  └─ 000002
│     │  └─ meta.json
│     │
│     └─ (older blocks get compacted)
│
├─ prometheus.yml             # Config
├─ prometheus-rules.yml       # Alert rules
└─ targets.json              # Service discovery state
```

**How It Works**:

1. **Real-time data** → WAL (Write-Ahead Log)
   - Fast writes to disk
   - Survives crashes

2. **WAL → Memory** → Every 2 hours
   - Loaded into memory for fast queries
   - Compacted for storage efficiency

3. **Memory → Blocks** → Continuous process
   - Blocks are immutable
   - Compressed for disk efficiency
   - Old blocks are deleted per retention policy

4. **Retention Policy**:
   - Keep: 30 days of data (configurable)
   - Keep: 50GB of data (configurable)
   - Whichever limit is hit first, older data is deleted

**Disk Usage**: ~10MB per million samples (rule of thumb)
- At 30 scrape targets × 100 metrics each × 15s interval
- ≈ 3000 samples/min = 4.3M samples/day
- ≈ 43 MB/day × 30 days = ~1.3GB for 30-day retention

---

## Alert Flow

### From Alert Rule to You

```
STEP 1: PROMETHEUS EVALUATES RULE
┌───────────────────────────────────┐
│ Alert: MeshCoordinatorDown        │
│ expr: up{job="coordinator"} == 0  │
│ for: 2m                           │
│ labels: severity=critical         │
└───────────────────────────────────┘
        ▼ (every 30 seconds)
Condition met? ─── No ──→ Wait 30s
        │
        │ Yes, and been true for 2m?
        │
        ▼ Yes
        
STEP 2: PROMETHEUS FIRES ALERT
┌───────────────────────────────────┐
│ Alert state: firing               │
│ First alert time: 14:05:00        │
│ Current time: 14:07:03            │
│ Fired for: 2m 3s                  │
└───────────────────────────────────┘
        ▼
Send to AlertManager HTTP API:
POST http://alertmanager:9093/api/v1/alerts
{
  "alerts": [
    {
      "status": "firing",
      "labels": {
        "alertname": "MeshCoordinatorDown",
        "severity": "critical",
        "component": "mesh-coordinator",
        "instance": "host.docker.internal:8000"
      },
      "annotations": {
        "summary": "Mesh Coordinator is down",
        "description": "Mesh Coordinator has been unavailable for more than 2 minutes"
      },
      "startsAt": "2026-03-27T14:05:00.000Z",
      "endsAt": "0001-01-01T00:00:00Z"
    }
  ]
}

STEP 3: ALERTMANAGER RECEIVES
┌───────────────────────────────────┐
│ AlertManager checks:              │
│ 1. Is this a duplicate?           │
│ 2. Does it match a route?         │
│ 3. Is it inhibited?               │
└───────────────────────────────────┘
        ▼
severity: critical
        ├─ Matches route: mesh-critical
        ├─ Not inhibited (no critical alert suppresses it)
        └─ Group: alertname=MeshCoordinatorDown
        
STEP 4: ROUTING DECISION
┌───────────────────────────────────┐
│ Route: mesh-critical receiver      │
│ GroupWait: 0s (send immediately)   │
│ RepeatInterval: 5m                 │
└───────────────────────────────────┘
        ▼ (Currently configured to console only)
┌───────────────────────────────────┐
│ Routes to: mesh-critical receiver  │
│ (empty - no notifications)         │
│                                   │
│ Add Slack to activate:             │
│ slack_configs:                     │
│   - api_url: ${SLACK_WEBHOOK_URL} │
│     channel: '#alerts'             │
│     title: 'Critical Alert'        │
└───────────────────────────────────┘

STEP 5: YOU GET NOTIFIED (When Slack configured)
┌───────────────────────────────────┐
│ Slack Message:                     │
│ [CRITICAL] Mesh Coordinator Down  │
│                                   │
│ Instance: host.docker.internal... │
│ Description: Has been unavailable │
│              for more than 2 min   │
│                                   │
│ Summary: Mesh Coordinator is down  │
└───────────────────────────────────┘

STEP 6: YOU FIX IT
┌───────────────────────────────────┐
│ You investigate and restart service│
│                                   │
│ $ docker ps                        │
│ $ docker logs mesh-coordinator    │
│ $ docker restart mesh-coordinator │
└───────────────────────────────────┘
        ▼
Mesh Coordinator metrics: up = 1
        ▼
Prometheus detects: up == 1 (not 0)
        ▼ (after 2m)
Alert resolves: status=resolved

STEP 7: RESOLVED NOTIFICATION
┌───────────────────────────────────┐
│ Slack Message:                     │
│ [RESOLVED] Mesh Coordinator Down   │
│                                   │
│ Resolved at: 14:10:00             │
│ Duration: 5m                       │
└───────────────────────────────────┘
```

---

## Scalability Considerations

### Current Setup Capacity

| Metric | Capacity | Status |
|--------|----------|--------|
| Scrape targets | 10-20 | ✅ Comfortable |
| Metrics per target | 1000+ | ✅ OK |
| Total metrics cardinality | 50K-100K | ✅ Good |
| Retention | 30 days | ✅ Reasonable |
| Query rate | 10-100/sec | ✅ Fine |
| Alert rules | 20-50 | ✅ Fine |
| Concurrent dashboards | 5-10 | ✅ OK |

### When to Scale Up

**Scale horizontally (add more instances) if**:
- You have >100 scrape targets
- You want HA/redundancy
- You want to keep >1 year of data
- You have >10 teams querying independently

**Scale vertically (bigger machine) if**:
- Single instance runs out of memory
- Disk fills up too fast
- Query latency becomes unacceptable

### What Scales Easily

✅ **Easy to scale**:
- Add more scrape targets (Prometheus handles 10K+)
- Store more retention (add disk)
- Increase query complexity
- Add more Grafana instances (read-only)

⚠️ **Requires redesign**:
- Prometheus currently single-instance
- AlertManager clustering requires configuration
- Long-term storage (years of data)

---

## Key Design Decisions

### Why Pull-Based (Not Push)?

| Aspect | Pull-Based | Push-Based |
|--------|-----------|-----------|
| **Network Load** | Only when healthy | Constant |
| **Fault Tolerance** | Survives target restarts | Targets must buffer |
| **Target Complexity** | Simple | More complex |
| **Latency** | Scrape interval | Real-time |

**Decision**: Pull-based chosen for simplicity and fault tolerance.

---

### Why Local Storage?

| Aspect | Local (Current) | Remote (Alternative) |
|--------|-----------------|---------------------|
| **Setup** | Included in container | Requires external DB |
| **Cost** | Disk space only | Subscription cost |
| **Complexity** | Low | High |
| **Scale** | Sufficient for years | Infinite |

**Decision**: Local storage chosen for simplicity. Can migrate to remote storage later if needed.

---

### Why Three Alert Severity Levels?

```
CRITICAL (5m repeat)
├─ Service down
├─ Data loss risk
├─ Security issue
└─ Immediate action needed

WARNING (1h repeat)
├─ Degraded performance
├─ Resource pressure
├─ Non-critical errors
└─ Should investigate

INFO (1d repeat)
├─ Status changes
├─ Informational events
├─ Can wait until business hours
└─ Often automatic resolution
```

**Decision**: Matches operational reality - different problems need different responses.

---

## Comparing to Alternatives

### Why This Stack?

| Feature | Prometheus | Datadog | New Relic | CloudWatch |
|---------|-----------|---------|-----------|-----------|
| **Cost** | Free | $$ | $$ | $$ |
| **Setup** | Self-hosted | SaaS | SaaS | SaaS |
| **Data Ownership** | You | Them | Them | AWS |
| **Local Deployment** | Yes | No | No | No |
| **Open Source** | Yes | No | No | No |
| **K8s Native** | Yes | Yes | Yes | No |
| **Query Language** | PromQL (powerful) | DQL | NRQL | CloudWatch Insights |

**Chosen**: Prometheus because it's free, self-hosted, and designed for Kubernetes.

---

## Document References

- **Maintenance**: See [MAINTENANCE_GUIDE.md](MAINTENANCE_GUIDE.md)
- **Alerts**: See [ALERT_REFERENCE.md](ALERT_REFERENCE.md)
- **Troubleshooting**: See [TROUBLESHOOTING.md](TROUBLESHOOTING.md)
- **Configuration**: See `prometheus.yml`, `alertmanager.yml`, `prometheus-rules.yml`

---

**Last Updated**: March 27, 2026  
**Audience**: Solo Maintainer (Aarogaming)  
**Level**: Intermediate (assumes Docker/Linux familiarity)
