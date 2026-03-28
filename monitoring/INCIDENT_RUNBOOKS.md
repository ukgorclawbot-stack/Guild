# Phase 2A Incident Runbooks

**Purpose**: Step-by-step procedures for responding to common Phase 2A monitoring incidents.

**Audience**: On-call operators, incident commanders, platform engineers.

**How to Use**: 
1. Identify the incident type that matches your symptoms
2. Follow the numbered steps in order
3. Use verification steps to confirm resolution
4. Escalate if issue persists after following runbook

**Escalation Path**: Team lead → Platform engineering → Architecture review

---

## Table of Contents

1. [Alert Storm (1000+ alerts firing)](#alert-storm)
2. [Metric Collection Gap (No new metrics)](#metric-collection-gap)
3. [Webhook Endpoint Failures](#webhook-endpoint-failures)
4. [High Memory Usage (>3GB Prometheus)](#high-memory-usage)
5. [AlertManager Configuration Errors](#alertmanager-config-errors)

---

## 1. Alert Storm (1000+ alerts firing) {#alert-storm}

### Symptoms
- AlertManager UI shows 1000+ alerts in Alerts tab
- Webhook endpoints receiving burst of traffic
- Slack/Linear getting flooded with notifications
- Alert processing latency increasing (>5 seconds)

### Root Causes
- **Most Common**: Alert rule threshold too low (e.g., error rate > 2% instead of > 5%)
- **Provider Cascade**: Multiple mesh providers failing simultaneously
- **False Positive**: Temporary metric spike or transient error
- **Misconfiguration**: Alert rule eval frequency too high

### Response Procedure

**Step 1: Acknowledge and Assess** (1-2 minutes)
```bash
# Check how many alerts are firing
curl -s http://localhost:9093/api/v1/alerts | jq '.data | length'

# Check alert names and frequency
curl -s http://localhost:9093/api/v1/alerts | jq '.data[] | .labels.alertname' | sort | uniq -c | sort -rn | head -10

# Get context: Is this real incident or false alarm?
curl -s 'http://localhost:9090/api/v1/query?query=ALERTS{severity="critical"}' | jq '.data.result | length'
```

**Step 2: Silence Non-Critical Alerts** (2-3 minutes)
- If alert storm is from non-critical alerts, silence to reduce noise
- Navigate to AlertManager: http://localhost:9093
- Click "New Silence"
- Enter matcher: `alertname = ~"WarningAlert1|WarningAlert2|..."`
- Set duration: 1 hour
- Comment: "Alert storm - investigating"

**Step 3: Investigate Root Cause** (3-5 minutes)

**If multiple provider failures:**
```bash
# Check provider health metrics
curl -s 'http://localhost:9090/api/v1/query?query=mesh_provider_active' | jq '.data.result'

# Check error rates
curl -s 'http://localhost:9090/api/v1/query?query=mesh_provider_error_rate' | jq '.data.result[] | {provider: .metric.provider, error_rate: .value[1]}'

# If >3 providers down simultaneously = cascade pattern
# This is expected during provider maintenance or network issues
```

**If single provider affected:**
```bash
# Check logs for that provider
# Example for mesh-1:
docker logs mesh-1-container 2>&1 | tail -50 | grep -i error

# Or in Kubernetes:
kubectl logs -n observability <pod-with-mesh-1-service> --tail=50
```

**Step 4: Resolve Root Cause**

**For transient errors (spikes lasting < 5 minutes):**
- Wait 5 minutes and observe if alerts self-resolve
- No action needed if metric stabilizes

**For alert threshold issue:**
```bash
# Edit Prometheus alert rules
# File: monitoring/prometheus-rules.yml (Docker)
# Or: kubectl edit configmap monitoring-config -n observability (K8s)

# Example: Change HighErrorRate from > 2% to > 5%
# Before:
#   - alert: HighErrorRate
#     expr: mesh_provider_error_rate > 2
# After:
#   - alert: HighErrorRate
#     expr: mesh_provider_error_rate > 5

# Reload Prometheus config
curl -X POST http://localhost:9090/-/reload
# Or: kubectl rollout restart deployment/monitoring -n observability
```

**For provider cascade (multiple providers down):**
- This is likely a network or infrastructure issue
- Check provider status directly: `kubectl get pods -n mesh-providers`
- If providers are down, this is expected behavior
- Investigation should be with provider team, not monitoring

**Step 5: Verify Resolution**
```bash
# Check alert count returning to normal
curl -s http://localhost:9093/api/v1/alerts | jq '.data | length'
# Expected: Back to baseline (typically 0-5)

# Check webhook traffic returning to normal
# Monitor web server logs:
docker logs web-server 2>&1 | grep "webhook" | tail -10
# Expected: Normal request frequency (1 per 5-10 minutes)

# Check AlertManager eval time
curl -s http://localhost:9093/-/reload
# Should return quickly
```

**Step 6: Post-Incident**
- Remove silences once root cause is fixed
- Document in incident log: timestamp, root cause, resolution, duration
- If alert threshold was wrong, verify it's appropriate for environment
- If cascade detection didn't work, review EventCorrelator configuration

### Escalation Criteria
- If >10,000 alerts and cannot reduce through silences: **ESCALATE**
- If provider cascade lasting >30 minutes: **ESCALATE to Infrastructure**
- If alert rule threshold changes don't resolve: **ESCALATE to Architecture**

---

## 2. Metric Collection Gap (No new metrics) {#metric-collection-gap}

### Symptoms
- Prometheus UI shows no new datapoints for >5 minutes
- Grafana dashboards show flat lines or "No Data"
- AlertManager has no new alert evaluations (stuck in time)
- Webhook not receiving any alerts

### Root Causes
- **Most Common**: Scrape target down or unreachable
- **Network Partition**: Firewall blocking metrics endpoint
- **Storage Full**: Prometheus disk full, can't write metrics
- **Prometheus Crashed**: Service restarted or unresponsive

### Response Procedure

**Step 1: Check Prometheus Health** (1-2 minutes)
```bash
# Is Prometheus responding?
curl -s http://localhost:9090/-/healthy
# Expected: "Prometheus Server is Healthy"

# If not responding:
docker ps | grep prometheus  # Is container running?
docker restart prometheus     # Restart if needed
# Or in K8s:
kubectl get pods -n observability | grep prometheus
kubectl restart pod <prometheus-pod> -n observability
```

**Step 2: Check Scrape Targets** (1-2 minutes)
```bash
# Navigate to: http://localhost:9090/targets
# OR via API:
curl -s 'http://localhost:9090/api/v1/targets' | jq '.data.activeTargets[] | {job: .labels.job, state: .health, lastError: .lastError}'

# Expected: All targets show "up"
# If any show "down":
#   1. Check if target service is running
#   2. Check network connectivity to target
#   3. Check firewall rules
```

**Step 3: Verify Specific Targets**
```bash
# Test each target manually
# Example: Node Exporter at localhost:9100
curl -s http://localhost:9100/metrics | head -5

# Example: Web Server metrics at localhost:8000/metrics
curl -s http://localhost:8000/metrics | head -5

# If curl fails with "Connection refused":
#   Target service is down - restart it
# If curl fails with "Connection timeout":
#   Network/firewall issue - check rules
```

**Step 4: Check Prometheus Storage** (1-2 minutes)
```bash
# Check disk usage
docker exec prometheus df -h /prometheus
# Or in K8s:
kubectl exec -n observability <prometheus-pod> -- df -h /prometheus

# If usage > 95%:
# Option 1: Increase retention (if disk space available)
# Option 2: Decrease retention period
# Option 3: Delete old data and restart
```

**Step 5: Resolve Target Issues**

**If target service is down:**
```bash
# Docker Compose:
docker-compose restart <service-name>

# Kubernetes:
kubectl scale deployment <service> -n observability --replicas=0
kubectl scale deployment <service> -n observability --replicas=1
```

**If target URL is wrong:**
```bash
# Edit Prometheus config (prometheus.yml or ConfigMap)
# Verify target URLs match actual service DNS/IP
# Common issue: localhost:9090 vs prometheus:9090

# Reload Prometheus:
curl -X POST http://localhost:9090/-/reload
```

**If network is blocking metrics:**
```bash
# Check firewall rules
# Docker: Check docker network configuration
# Kubernetes: Check NetworkPolicies and security groups

# Temporarily open port for testing:
# Then verify metrics flow, then close
```

**Step 6: Verify Recovery** (2-3 minutes)
```bash
# Check for new metrics arriving
curl -s 'http://localhost:9090/api/v1/query?query=up' | jq '.data.result | length'
# Expected: Non-zero (metrics flowing)

# Check dashboard updates
# Navigate to: http://localhost:3000
# Expected: Dashboards updating in real-time

# Monitor for alerts firing again
curl -s 'http://localhost:9090/api/v1/query?query=ALERTS' | jq '.data.result | length'
# Expected: Previous alert baseline returning
```

**Step 7: Post-Incident**
- Document which target was down and why
- Check if target has health checks (liveness probes)
- Consider why target wasn't detected as down sooner
- Update alerting for "TargetDown" condition if needed

### Escalation Criteria
- If multiple targets down and cannot determine cause: **ESCALATE**
- If storage is full and no resolution path: **ESCALATE to Ops**
- If network partition affecting multiple services: **ESCALATE to Infrastructure**

---

## 3. Webhook Endpoint Failures {#webhook-endpoint-failures}

### Symptoms
- Alerts firing in Prometheus/AlertManager but not reaching handlers
- Webhook returning 500 errors or timeouts
- AlertManager showing failed webhook deliveries
- Linear issues not being created, Slack messages not sent

### Root Causes
- **Most Common**: Web server down or unresponsive
- **Webhook Auth**: /webhook/unified not in auth exemptions
- **Invalid Payload**: AlertManager sending malformed alert
- **Handler Failure**: Slack/Linear API down or credentials expired

### Response Procedure

**Step 1: Verify Webhook Endpoint Reachable** (1-2 minutes)
```bash
# Test endpoint with simple POST
curl -v -X POST http://localhost:8000/webhook/unified \
  -H "Content-Type: application/json" \
  -d '{"test": true}'

# Expected: 200 OK (or 400/422 from validation, NOT 404 or 503)

# If "Connection refused":
#   Web server not running - restart it

# If "Connection timeout":
#   Web server unresponsive - check logs

# If 503 Service Unavailable:
#   Web server overloaded - check resource usage
```

**Step 2: Check Web Server Health** (1-2 minutes)
```bash
# Docker Compose:
docker ps | grep web-server
docker logs web-server 2>&1 | tail -20

# Kubernetes:
kubectl get pods -n default | grep web-server
kubectl logs <web-server-pod> --tail=20
kubectl describe pod <web-server-pod>

# Look for: errors, auth issues, port conflicts
```

**Step 3: Check Auth Exemptions** (1-2 minutes)
```bash
# Verify /webhook/unified is exempt from auth
grep -n "webhook/unified" core/security/auth.py

# Expected: Line showing "/webhook/unified" in exempt_paths
# If missing:
#   1. Edit: core/security/auth.py
#   2. Add to exempt_paths around line 50
#   3. Restart web server
```

**Step 4: Test Webhook with Real Alert** (2-3 minutes)
```bash
# Create test alert in AlertManager
curl -X POST http://localhost:9093/api/v1/alerts \
  -H "Content-Type: application/json" \
  -d '{
    "labels": {
      "alertname": "TestAlert",
      "severity": "critical"
    },
    "annotations": {
      "summary": "Test alert for webhook"
    },
    "generatorURL": "http://prometheus:9090/graph"
  }'

# Check if webhook received it
docker logs web-server 2>&1 | grep -i "webhook\|test" | tail -5

# If no log entry: Check web server is actually receiving requests
curl -v http://localhost:8000/webhook/unified 2>&1 | grep "Connected\|refused"
```

**Step 5: Check Handler Credentials** (2-3 minutes)

**For Slack Handler:**
```bash
# Verify Slack webhook URL is configured
env | grep SLACK_WEBHOOK_URL

# Test Slack connection directly
SLACK_URL="your-webhook-url"
curl -X POST $SLACK_URL \
  -H "Content-Type: application/json" \
  -d '{"text": "Test message from webhook"}'
# Expected: 200 OK
```

**For Linear Handler:**
```bash
# Verify Linear API key is configured
env | grep LINEAR_API_KEY

# Check Linear API is accessible
curl -s -H "Authorization: Bearer YOUR_API_KEY" \
  https://api.linear.app/graphql \
  -d '{"query": "query { viewer { id } }"}'
# Expected: JSON response with viewer ID
```

**For Event Bus Handler:**
```bash
# Verify NATS server is reachable
# If configured: nats://nats:4222
# Test connection (if available):
telnet nats 4222
# Or check logs for NATS connection errors
docker logs web-server 2>&1 | grep -i "nats"
```

**Step 6: Verify AlertManager Webhook Config** (1-2 minutes)
```bash
# Check AlertManager knows about webhook receiver
curl -s http://localhost:9093/api/v1/status | jq '.config.receivers'

# Expected: Entry with webhook_configs pointing to /webhook/unified

# If webhook_urls not in config:
#   1. Edit: monitoring/alertmanager.yml
#   2. Add webhook_configs to receivers section
#   3. Reload AlertManager: curl -X POST http://localhost:9093/-/reload
```

**Step 7: Test Full Flow** (2-3 minutes)
```bash
# 1. Fire a test alert in Prometheus
# 2. Verify it appears in AlertManager: http://localhost:9093
# 3. Check webhook logs: docker logs web-server | grep webhook
# 4. Verify handler processed: Check Slack/Linear for message/issue

# If any step fails, check handler logs for specific error
```

**Step 8: Post-Incident**
- Verify which handler(s) failed
- Check handler credentials/tokens aren't expired
- Ensure external APIs (Slack, Linear) didn't have outage
- Add monitoring for webhook failures if not present

### Escalation Criteria
- If webhook endpoint unreachable and cannot restart: **ESCALATE**
- If handler external API (Slack, Linear) down: **ESCALATE to Vendor**
- If auth exemptions not working: **ESCALATE to Security/Platform**

---

## 4. High Memory Usage (>3GB Prometheus) {#high-memory-usage}

### Symptoms
- Prometheus container using >3GB memory
- Kubernetes pod showing OOMKilled status
- Prometheus performance degrading (slow queries)
- Alert evaluation taking >30 seconds

### Root Causes
- **Most Common**: Too many time series (high cardinality)
- **Large Queries**: Complex PromQL queries storing large result sets
- **Memory Leak**: Prometheus bug or handler storing data
- **Retention Too High**: Keeping too much historical data

### Response Procedure

**Step 1: Check Current Memory Usage** (1 minute)
```bash
# Docker Compose:
docker stats prometheus --no-stream

# Kubernetes:
kubectl top pod -n observability <prometheus-pod>

# If >80% of limit, need to reduce urgently
```

**Step 2: Check Metric Cardinality** (1-2 minutes)
```bash
# High cardinality = too many unique time series
curl -s 'http://localhost:9090/api/v1/label/__name__/values' | jq 'length'
# Expected: < 10,000 metrics
# If > 50,000: Cardinality issue

# Find highest cardinality metrics
curl -s 'http://localhost:9090/api/v1/label/__name__/values' | jq '.data' | while read metric; do
  curl -s "http://localhost:9090/api/v1/query?query=$metric" | jq '.data.result | length' > /tmp/count.txt
  count=$(cat /tmp/count.txt)
  if [ $count -gt 1000 ]; then
    echo "$metric: $count series"
  fi
done
```

**Step 3: Check Retention Period** (1 minute)
```bash
# Docker: Check prometheus.yml
grep "retention" monitoring/prometheus.yml
# Or: docker exec prometheus cat /etc/prometheus/prometheus.yml | grep retention

# Kubernetes: Check ConfigMap
kubectl get configmap monitoring-config -n observability -o yaml | grep retention

# Current typical: 15d (days)
# Reducing to 7d or 3d saves significant memory
```

**Step 4: Quick Fix - Reduce Retention** (2-3 minutes)

**Docker Compose:**
```bash
# Edit monitoring/prometheus.yml
# Change:
#   --storage.tsdb.retention.time=15d
# To:
#   --storage.tsdb.retention.time=3d

# Or in docker-compose.yml:
# Edit prometheus service command to add retention flag

# Restart Prometheus:
docker-compose restart prometheus
```

**Kubernetes:**
```bash
# Edit ConfigMap
kubectl edit configmap monitoring-config -n observability

# Update retention in prometheus.yml section
# Change: retention: 15d → retention: 3d

# Restart deployment
kubectl rollout restart deployment/monitoring -n observability
```

**Step 5: Investigate Cardinality Issue** (5-10 minutes)

**If memory remains high after retention reduction:**
```bash
# Find which labels have high cardinality
curl -s 'http://localhost:9090/api/v1/label' | jq '.data[]' | while read label; do
  count=$(curl -s "http://localhost:9090/api/v1/label/$label/values" | jq '.data | length')
  if [ $count -gt 100 ]; then
    echo "$label: $count unique values"
  fi
done

# High cardinality example:
# - "instance" label with 1000+ unique IPs
# - "path" label with every URL path
# - Unbound dimension labels

# To fix: Add metric_relabel_configs in prometheus.yml to drop high-cardinality labels
# Example:
#   metric_relabel_configs:
#     - source_labels: [__name__]
#       regex: 'metric_with_high_cardinality'
#       action: drop
```

**Step 6: Verify Memory Reduction** (2-3 minutes)
```bash
# Monitor for 5-10 minutes
docker stats prometheus --no-stream  # Repeat several times
# Expected: Gradual reduction as old data expires

# After 30 minutes (one full evaluation cycle):
docker stats prometheus --no-stream
# Expected: Back to <1.5GB
```

**Step 7: Monitor Query Performance** (ongoing)
```bash
# Slow queries increase memory usage
# Check Prometheus for slow queries:
curl -s 'http://localhost:9090/api/v1/query_log'  # Not available on all versions

# Alternative: Check dashboard query performance in Grafana
# Look for: queries taking >5 seconds

# If specific query is slow:
#   1. Optimize the PromQL
#   2. Reduce time range
#   3. Use rate() and irate() for counters
```

**Step 8: Post-Incident**
- Document new retention period
- Monitor cardinality growth over time
- Consider implementing label cardinality alerts
- Review if any new high-cardinality metrics were added

### Prevention
- Set memory limit in Prometheus pod: `--storage.tsdb.max-block-duration`
- Enable metric_relabel_configs to drop unnecessary labels
- Regular cardinality audits (weekly)
- Alert on memory usage >70%

### Escalation Criteria
- If memory > 95% and cannot reduce: **ESCALATE**
- If OOMKilled happening repeatedly: **ESCALATE to Platform**
- If cardinality issue from application metrics: **ESCALATE to App Team**

---

## 5. AlertManager Configuration Errors {#alertmanager-config-errors}

### Symptoms
- AlertManager UI shows "Configuration Error"
- Alerts not routing to correct receivers
- /webhook/unified not receiving alerts
- AlertManager repeatedly restarting

### Root Causes
- **Most Common**: YAML syntax error in alertmanager.yml
- **Invalid Receiver**: Receiver referenced but not defined
- **Bad Route**: Route matcher logic incorrect
- **Missing Required Fields**: Group/resolve timeouts not set

### Response Procedure

**Step 1: Check AlertManager Status** (1-2 minutes)
```bash
# Is AlertManager running?
docker ps | grep alertmanager
# Or:
kubectl get pods -n observability | grep alertmanager

# Check logs for errors:
docker logs alertmanager 2>&1 | grep -i "error\|invalid\|config" | tail -10
# Or:
kubectl logs -n observability <alertmanager-pod> | grep -i "error"
```

**Step 2: Validate Configuration YAML** (1-2 minutes)
```bash
# Check YAML syntax
python -c "import yaml; yaml.safe_load(open('monitoring/alertmanager.yml'))"
# Expected: No error (silent success)

# Or use online validator: https://www.yamllint.com/

# If error shown: Fix syntax (quote strings, indentation, etc.)
```

**Step 3: Check Current Configuration** (1-2 minutes)
```bash
# Get AlertManager's understanding of config
curl -s http://localhost:9093/api/v1/status | jq '.config' > /tmp/alertmanager-config.json

# Look at it:
cat /tmp/alertmanager-config.json | jq '.'

# Common issues:
# - "receivers" section empty
# - "route" section missing "receiver" field
# - "global" section missing
# - Invalid webhook_url format
```

**Step 4: Fix Common Issues**

**Missing Webhook Receiver:**
```yaml
# Should have in alertmanager.yml:
receivers:
  - name: webhook
    webhook_configs:
      - url: http://web-server:8000/webhook/unified
        send_resolved: true
```

**Route Not Using Receiver:**
```yaml
# Should have in alertmanager.yml:
route:
  receiver: webhook
  # OR route specific alerts:
  routes:
    - matchers:
        - alertname = "HighErrorRate"
      receiver: webhook
```

**Invalid YAML Syntax:**
```bash
# Common issues:
# - Tabs instead of spaces (YAML requires spaces)
# - Missing quotes around URLs with special characters
# - Unquoted colons in strings
# - Wrong indentation level

# Fix: Edit monitoring/alertmanager.yml carefully
# Use space indentation (not tabs)
# Quote all strings with special characters
```

**Step 5: Reload Configuration** (1-2 minutes)
```bash
# After fixing alertmanager.yml:
curl -X POST http://localhost:9093/-/reload
# Expected: 200 OK

# If error:
curl -X POST http://localhost:9093/-/reload 2>&1
# Check error message for what's wrong

# If reload fails: Restart AlertManager
docker-compose restart alertmanager
# Or:
kubectl rollout restart deployment/monitoring -n observability
```

**Step 6: Verify Configuration Applied** (1-2 minutes)
```bash
# Check new config in effect:
curl -s http://localhost:9093/api/v1/status | jq '.config.receivers'
# Should show webhook receiver

curl -s http://localhost:9093/api/v1/status | jq '.config.route.receiver'
# Should show: "webhook"

# Check AlertManager UI:
# http://localhost:9093
# Expected: No error banner, Alerts tab working
```

**Step 7: Test Alert Routing** (2-3 minutes)
```bash
# Create test alert
curl -X POST http://localhost:9093/api/v1/alerts \
  -H "Content-Type: application/json" \
  -d '{
    "labels": {
      "alertname": "TestAlert",
      "severity": "warning"
    },
    "annotations": {
      "summary": "Testing alert routing"
    }
  }'

# Verify it appears in AlertManager
curl -s http://localhost:9093/api/v1/alerts | jq '.data[] | .labels.alertname'
# Expected: "TestAlert" appears

# Verify webhook received it
docker logs web-server 2>&1 | grep -i "webhook\|testaert" | tail -3
# Expected: POST request logged
```

**Step 8: Post-Incident**
- Document what configuration was wrong
- Consider adding YAML validation to deployment process
- Add tests for AlertManager config (for Kubernetes: helm template validation)
- Monitor AlertManager logs for future config errors

### Common Configuration Templates

**Basic Working Config:**
```yaml
global:
  resolve_timeout: 5m

receivers:
  - name: webhook
    webhook_configs:
      - url: http://web-server:8000/webhook/unified
        send_resolved: true

route:
  receiver: webhook
  group_by: ['alertname', 'cluster', 'service']
  group_wait: 10s
  group_interval: 10s
  repeat_interval: 12h
```

### Escalation Criteria
- If configuration cannot be fixed: **ESCALATE to Architecture**
- If AlertManager repeatedly crashing: **ESCALATE to Platform**
- If webhook config correct but alerts still not routing: **ESCALATE**

---

## General Escalation Path

If an incident is not resolved after following the runbook:

1. **Gather Information**
   - Timestamps of incident start/end
   - All error messages and logs
   - Steps already taken
   - Current status

2. **Escalate to**
   - Level 1: Team lead (on-call)
   - Level 2: Platform engineering
   - Level 3: Architecture review

3. **Document**
   - Create incident ticket with all information
   - Post-mortem after resolution
   - Update runbook if new pattern discovered

---

## Quick Reference Table

| Incident | Diagnosis | Quick Fix | Time |
|----------|-----------|----------|------|
| Alert Storm | Check alert count via API | Silence non-critical alerts | 5-10 min |
| Metric Gap | Check prometheus health | Restart Prometheus or targets | 5 min |
| Webhook Failures | Test endpoint with curl | Verify auth exemptions | 3-5 min |
| High Memory | Check metric cardinality | Reduce retention period | 10-30 min |
| AlertManager Errors | Check config YAML | Fix syntax, reload | 5 min |

---

## On-Call Tips

- **Keep tabs open**: Prometheus UI, AlertManager UI, Grafana, web server logs
- **Use keyboard shortcuts**: For faster navigation
- **Set up aliases** in your shell:
  ```bash
  alias prom='curl -s http://localhost:9090'
  alias am='curl -s http://localhost:9093'
  alias webhook='curl -v -X POST http://localhost:8000/webhook/unified'
  ```
- **Bookmark links**: Direct URLs to status pages and dashboards
- **Enable notifications**: Slack/email for incident pages you're monitoring
- **Maintain history**: Keep recent incidents documented for pattern recognition

---

**Created**: Phase 2A Medium-Priority Completion  
**Status**: Ready for immediate use  
**Last Updated**: March 28, 2026
