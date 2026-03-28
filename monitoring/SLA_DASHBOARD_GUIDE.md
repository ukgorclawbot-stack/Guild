# SLA Compliance Dashboard - Documentation

**File**: `monitoring/grafana-provisioning/dashboards/mesh-sla-compliance.json`

**Purpose**: Real-time tracking of SLA compliance, budget utilization, and incident metrics.

---

## Dashboard Overview

The SLA Compliance Dashboard provides a unified view of operational health against SLA targets. It tracks five key dimensions:

1. **SLA Compliance %** - Overall compliance with 99% target
2. **Provider Availability** - Current availability percentage
3. **Cost Per Operation** - Trend analysis by provider
4. **Budget Utilization** - Monthly burn vs. budget
5. **Incident Response** - MTTD (Mean Time To Detect) and MTTR (Mean Time To Resolve)
6. **Incident Trends** - Daily count of incidents and alerts
7. **Provider Rankings** - SLA by provider (top 10)

---

## Panels Explained

### Panel 1: Overall SLA Compliance (Gauge)

**Location**: Top-left  
**Purpose**: Single number showing current SLA compliance percentage

**Formula**:
```
100 - (mesh_provider_error_rate > 0.05)
```

**Interpretation**:
- **Green (≥99%)**: Meeting SLA target
- **Yellow (98-98.9%)**: At risk of SLA breach
- **Orange (95-97.9%)**: SLA breach warning
- **Red (<95%)**: SLA violation in progress

**Action Items**:
- Green: Continue normal operations
- Yellow: Increase monitoring frequency, prepare remediation
- Orange: Activate incident response, page on-call
- Red: Escalate immediately, CEO notification

---

### Panel 2: Provider Availability (Gauge)

**Location**: Top-center  
**Purpose**: Current infrastructure availability percentage

**Formula**:
```
avg(mesh_provider_availability) * 100
```

**Target**: ≥99% (based on SLA)

**Interpretation**:
- Shows average across all providers
- Includes planned maintenance windows
- Excludes customer errors (authentication, quota)

**Action Items**:
- <90%: Investigate provider infrastructure
- 90-95%: Review maintenance windows, reschedule if possible
- >99%: Normal operations

---

### Panel 3: Cost Per Operation (Time Series)

**Location**: Top-right  
**Purpose**: Track cost trends to identify:
- Cost anomalies (sudden spikes)
- Cost optimization opportunities
- Provider cost-effectiveness

**Formula**:
```
mesh_cost_per_operation
```

**Breakdown**:
- Each colored line = one provider
- X-axis = time (7-day default)
- Y-axis = cost per operation in dollars

**Action Items**:
- Flat trend: Normal, no action
- Upward trend: Investigate scale increase or pricing changes
- Downward trend: Optimization working, maintain momentum
- Spikes: Check for misconfiguration or abuse

---

### Panel 4: Monthly Budget Utilization (Time Series)

**Location**: Middle-left  
**Purpose**: Track spending against monthly budget

**Formula**:
```
(mesh_monthly_cost / mesh_monthly_budget) * 100
```

**Target**: <80% by mid-month, <100% by month-end

**Interpretation**:
- 0-50%: Well under budget
- 50-80%: Normal pace
- 80-95%: Approaching limit, review usage
- 95-100%: At/near limit, freeze new deployments
- >100%: Over budget, requires budget review/increase

**Action Items**:
- <50% at midmonth: Increase workload or reduce spend
- 80-95%: Review cost drivers, consider optimization
- >100%: Emergency review, potential outage if overage penalty

---

### Panel 5: Incident Response Times (Time Series)

**Location**: Middle-right  
**Purpose**: Track response speed to incidents

**Metrics**:
- **MTTD** (Mean Time To Detect): Alert fired to incident acknowledged
- **MTTR** (Mean Time To Resolve): Incident acknowledged to resolution

**Formula**:
```
MTTD = avg(mesh_incident_mttd_seconds)
MTTR = avg(mesh_incident_mttr_seconds)
```

**Targets**:
- MTTD: <300 seconds (5 minutes)
- MTTR: <1800 seconds (30 minutes)

**Interpretation**:
- Lower is better (faster response)
- Trends show if team is getting faster/slower
- Spikes indicate systemic issues

**Action Items**:
- MTTD >5 min: Review alerting thresholds/sensitivity
- MTTR >30 min: Review runbooks, automate responses
- Increasing trend: Insufficient team resources or training

---

### Panel 6: Daily Incidents & Alerts (Time Series)

**Location**: Bottom-left  
**Purpose**: Track operational load and incident frequency

**Metrics**:
- **Incidents**: Critical events requiring intervention
- **Alerts**: All alerts (including informational)

**Formula**:
```
Incidents = increase(mesh_incident_count_total[1d])
Alerts = increase(mesh_alert_count_total[1d])
```

**Interpretation**:
- Baseline shows normal operational load
- Spikes indicate:
  - Cascading failures
  - Configuration changes
  - External issues (provider outage)

**Action Items**:
- Baseline stable: Normal operations
- Small spike (20-30% above baseline): Investigate cause
- Large spike (>50%): Possible cascade, activate incident response
- Trending up over week: Systemic issue, needs investigation

---

### Panel 7: SLA by Provider (Table)

**Location**: Bottom-right  
**Purpose**: Individual provider SLA ranking

**Formula**:
```
topk(10, avg(mesh_provider_availability) by (provider) * 100)
```

**Columns**:
- Provider: Name/ID
- SLA %: Availability percentage (color-coded)

**Color Coding**:
- Red (<90%): Critical
- Orange (90-95%): Degraded
- Yellow (95-99%): At risk
- Green (≥99%): Healthy

**Action Items**:
- Green providers: Consider increased workload
- Yellow: Increase monitoring, plan for degradation
- Orange: Reduce workload, investigate issues
- Red: Emergency response, possible failover

---

## Using the Dashboard

### Daily Review (5-10 minutes)

1. Check Overall SLA Compliance gauge
2. Scan Provider Availability
3. Review yesterday's incident count
4. Check budget utilization % of target

### Weekly Review (20-30 minutes)

1. Review 7-day SLA trend
2. Analyze cost per operation trends
3. Compare MTTD/MTTR to targets
4. Review incident trends for patterns
5. Check provider SLA rankings

### Monthly Review (1 hour)

1. Final SLA compliance for month
2. Budget utilization vs. monthly target
3. Incident count and cost correlation
4. Provider performance ranking
5. MTTD/MTTR trends for team efficiency
6. Cost-effectiveness by provider

---

## Required Metrics

For the dashboard to work, these Prometheus metrics must be available:

| Metric | Type | Labels | Description |
|--------|------|--------|-------------|
| `mesh_provider_availability` | Gauge | provider | 0-1 decimal availability |
| `mesh_provider_error_rate` | Gauge | provider | 0-100 percentage |
| `mesh_cost_per_operation` | Gauge | provider | Cost in dollars |
| `mesh_monthly_cost` | Gauge | - | Total monthly spend |
| `mesh_monthly_budget` | Gauge | - | Monthly budget limit |
| `mesh_incident_mttd_seconds` | Gauge | - | Mean time to detect |
| `mesh_incident_mttr_seconds` | Gauge | - | Mean time to resolve |
| `mesh_incident_count_total` | Counter | severity | Total incidents by severity |
| `mesh_alert_count_total` | Counter | severity | Total alerts by severity |

### Generating Metrics

**If metrics not present**, create them in your observability pipeline:

```python
# Example: Create from existing metrics
def generate_sla_metrics():
    # Availability = (success_count / total_count) * 100
    availability = (success_operations / total_operations) * 100
    gauge('mesh_provider_availability', availability, labels={'provider': name})
    
    # Error rate = (error_count / total_count) * 100
    error_rate = (error_operations / total_operations) * 100
    gauge('mesh_provider_error_rate', error_rate, labels={'provider': name})
    
    # Cost tracked from billing system
    cost_per_op = monthly_cost / total_operations
    gauge('mesh_cost_per_operation', cost_per_op, labels={'provider': name})
```

---

## Customization

### Change Time Range

By default, dashboard shows 7 days. To change:

1. Click time picker (top-right, "last 7 days")
2. Select desired range (24h, 30d, 90d, etc.)
3. Set custom range if needed

### Change Refresh Interval

Default: 30 seconds. To change:

1. Click refresh icon (top-right)
2. Select new interval
3. Or set "Auto" for automatic refresh

### Add Custom Thresholds

Edit panel and change thresholds:

1. Click panel title → "Edit"
2. Go to "Field" tab
3. Update thresholds section:
   - Red: <95% (example)
   - Orange: 95-99%
   - Green: ≥99%

### Add New Panel

1. Click "+" button (top menu)
2. Select visualization type
3. Enter PromQL query
4. Configure display options
5. Save dashboard

---

## Alert Rules for SLA

Recommended alert rules to complement this dashboard:

```yaml
# Alert when SLA drops below 99%
- alert: SLABreach
  expr: avg(mesh_provider_availability) < 0.99
  for: 15m
  annotations:
    summary: "SLA compliance dropped below 99%"

# Alert when budget exceeded
- alert: BudgetExceeded
  expr: mesh_monthly_cost > mesh_monthly_budget
  for: 5m
  annotations:
    summary: "Monthly budget exceeded"

# Alert when MTTR exceeds target
- alert: HighMTTR
  expr: avg(mesh_incident_mttr_seconds) > 1800
  for: 1h
  annotations:
    summary: "Mean time to resolve exceeds 30 minutes"

# Alert on unusual incident spike
- alert: IncidentSpike
  expr: increase(mesh_incident_count_total[1h]) > 10
  for: 5m
  annotations:
    summary: "Unusual spike in incident count"
```

---

## Integration with Incident Response

**When SLA breaches**:

1. Dashboard shows gauge in red
2. Alert fires to on-call team
3. Incident response initiated
4. Team checks SLA dashboard for context
5. Cost and MTTD metrics tracked automatically

**Post-Incident Review**:

1. Check incident count spike on dashboard
2. Review MTTD/MTTR for that incident
3. Compare SLA impact vs. other incidents
4. Update runbooks based on findings

---

## Common Patterns

### Pattern 1: Slow Budget Burn
- **Symptom**: Budget line stays flat/slow for days
- **Cause**: Low usage, good efficiency
- **Action**: Increase workload or re-baseline budget

### Pattern 2: Sudden Cost Spike
- **Symptom**: Cost per operation jumps 2-3x
- **Cause**: Scale increase, misconfiguration, or provider price change
- **Action**: Investigate immediately, check logs and configuration

### Pattern 3: Declining SLA
- **Symptom**: SLA gauge trending downward over days
- **Cause**: Increased error rate or provider issues
- **Action**: Check provider availability panel, contact provider if red

### Pattern 4: Long MTTR
- **Symptom**: MTTR line consistently >30 min
- **Cause**: Slow incident response, complex issues, or runbook gaps
- **Action**: Review runbooks, increase automation, cross-train team

### Pattern 5: Alert Fatigue
- **Symptom**: Alert count consistently >50/day
- **Cause**: Low alert thresholds, misconfiguration
- **Action**: Review alert rules, adjust thresholds, reduce noise

---

## Troubleshooting

### Dashboard Shows "No Data"

**Cause**: Required metrics not available

**Fix**:
1. Check Prometheus has metrics: `http://localhost:9090/graph`
2. Run query: `mesh_provider_availability` (should return results)
3. If empty, generate metrics using handler or exporter
4. Wait 2-3 minutes for data to appear

### Gauge Shows Weird Values (>100%)

**Cause**: Metric calculation error

**Fix**:
1. Check metric formula is producing 0-100 or 0-1 range
2. Verify metric source is correct
3. Check for divide-by-zero errors
4. Update metric generation logic

### Time Range Shows No Data

**Cause**: Metrics collection started recently or data expired

**Fix**:
1. Check Prometheus retention: `http://localhost:9090/api/v1/query_range`
2. Ensure metrics are older than 5 minutes
3. Reduce time range if just started
4. Wait for sufficient data collection

---

## Support & Questions

- **Metric questions**: See Phase 2A ARCHITECTURE.md
- **Grafana docs**: https://grafana.com/docs/
- **PromQL help**: https://prometheus.io/docs/prometheus/latest/querying/
- **Customization help**: See Grafana documentation on dashboard creation

---

**Status**: Production-Ready ✅  
**Created**: Phase 2A Medium-Priority Tasks  
**Last Updated**: March 28, 2026
