# Phase 2A Observability Checklist

**Purpose**: Comprehensive validation framework to verify Phase 2A monitoring stack deployment, configuration, and operational readiness.

**Audience**: Operators, DevOps engineers, and deployment teams.

**Duration**: ~2-3 hours for complete validation.

---

## 1. Pre-Deployment Validation

### 1.1 Code & Configuration Review

- [ ] **Source code compiled successfully**
  - Run: `python -m py_compile core/webhook/*.py core/metrics/*.py core/events/*.py`
  - Expected: No compilation errors
  - Issues: Check Python version compatibility (3.8+)

- [ ] **All required files present**
  - [ ] `core/webhook/unified_adapter.py` - Alert format detection
  - [ ] `core/webhook/handlers.py` - Handler implementations
  - [ ] `core/metrics/hub.py` - Metrics aggregation
  - [ ] `core/events/alert_generator.py` - Event-to-alert conversion
  - [ ] `core/events/event_correlator.py` - Correlation logic
  - [ ] `core/events/mesh_event_subscriber.py` - Mesh event subscription
  - [ ] Command: `find core -name "*.py" | wc -l`
  - Expected: 18+ files

- [ ] **Configuration files present and valid**
  - [ ] `monitoring/prometheus.yml` - Scrape configuration
  - [ ] `monitoring/prometheus-rules.yml` - Alert rules
  - [ ] `monitoring/alertmanager.yml` - Alert routing
  - [ ] `monitoring/docker-compose.yml` - Service definitions
  - [ ] `k8s/helm/monitoring/values.yaml` - Helm configuration

- [ ] **Webhook endpoint is in auth exemptions**
  - Command: `grep -n "webhook/unified" core/security/auth.py`
  - Expected: Line showing `/webhook/unified` in exempt_paths
  - If missing: Add to line 50 in `core/security/auth.py`

- [ ] **No duplicate imports in web_server.py**
  - Command: `grep -c "^import os" core/web_server.py`
  - Expected: 1 (exactly once)
  - If 2+: Remove duplicate at line 5078

### 1.2 Dependencies & Environment

- [ ] **Python dependencies installed**
  - Run: `pip list | grep -E "prometheus|alertmanager|flask|requests"`
  - Expected: All present with versions >= specified
  - Install: `pip install -r requirements.txt`

- [ ] **Docker daemon running** (for Docker Compose deployment)
  - Command: `docker ps`
  - Expected: Command succeeds, shows containers
  - If fails: Start Docker daemon

- [ ] **Kubernetes cluster accessible** (for Helm deployment)
  - Command: `kubectl cluster-info`
  - Expected: Shows cluster info
  - If fails: Configure kubeconfig

- [ ] **kubectl and helm installed**
  - Commands: `kubectl version --client` and `helm version`
  - Expected: Both show versions > 1.20 and > 3.0 respectively

- [ ] **Network connectivity verified**
  - Command: `curl -s http://localhost:9090/metrics -o /dev/null -w "%{http_code}"`
  - Expected: Eventually 200 (once services start)
  - Note: Services may not be running yet

### 1.3 Storage & Permissions

- [ ] **Storage directories writable**
  - Command: `test -w monitoring/prometheus && test -w monitoring/grafana && echo "OK"`
  - Expected: OK
  - If fails: Fix directory permissions: `chmod 755 monitoring/{prometheus,grafana}`

- [ ] **Docker volume mount paths accessible**
  - Check Docker daemon has access to monitoring directories
  - Command: `docker run --rm -v $(pwd)/monitoring:/data alpine ls /data`
  - Expected: Lists monitoring directory contents

- [ ] **Kubernetes PersistentVolumes available**
  - Command: `kubectl get pv`
  - Expected: At least 1 available PV for monitoring data
  - Note: Skip if using ephemeral storage for testing

---

## 2. Docker Compose Deployment Validation

### 2.1 Service Startup

- [ ] **All services start successfully**
  - Command: `cd monitoring && docker-compose up -d`
  - Wait: 30 seconds for services to stabilize
  - Check: `docker-compose ps`
  - Expected: 5 services with status "Up"
  - Services: prometheus, alertmanager, grafana, node-exporter, cadvisor

- [ ] **Prometheus starts and initializes**
  - Command: `docker-compose logs prometheus | grep -E "startup|ready|listening"`
  - Expected: Log entries showing successful startup
  - Port: 9090 listening

- [ ] **AlertManager starts and loads configuration**
  - Command: `docker-compose logs alertmanager | grep -i "config\|startup"`
  - Expected: No errors, config loaded
  - Port: 9093 listening

- [ ] **Grafana initializes database**
  - Command: `docker-compose logs grafana | grep -E "initialization|ready"`
  - Expected: Database initialized successfully
  - Port: 3000 listening

### 2.2 Connectivity & Health

- [ ] **Prometheus is accessible and responding**
  - Command: `curl -s http://localhost:9090/-/healthy`
  - Expected: Status code 200, response body "Prometheus Server is Healthy"

- [ ] **AlertManager is accessible and responding**
  - Command: `curl -s http://localhost:9093/-/healthy`
  - Expected: Status code 200

- [ ] **Grafana is accessible and responding**
  - Command: `curl -s http://localhost:3000/api/health`
  - Expected: Status code 200, JSON response with status: "ok"

- [ ] **Web server webhook endpoint is accessible**
  - Command: `curl -s -X POST http://localhost:8000/webhook/unified -H "Content-Type: application/json" -d '{}'`
  - Expected: Status code 200 or 400 (not 404 or 405)
  - Note: Empty payload may return 400 - that's OK

### 2.3 Prometheus Scrape Targets

- [ ] **Prometheus has targets configured**
  - Navigate to: http://localhost:9090/targets
  - Expected: At least 5 targets listed (prometheus, node-exporter, cadvisor, etc.)

- [ ] **All scrape targets show as UP**
  - Check: http://localhost:9090/targets
  - Expected: All targets have state = UP (green)
  - If DOWN: Check logs and network connectivity
  - Common issues: Firewall, wrong URL, service not ready

- [ ] **Metrics are being collected**
  - Command: `curl -s 'http://localhost:9090/api/v1/query?query=up' | jq '.data.result | length'`
  - Expected: Number > 0
  - This confirms metrics flowing into Prometheus

- [ ] **Mesh provider metrics are present**
  - Command: `curl -s 'http://localhost:9090/api/v1/label/__name__/values' | jq '.data[] | select(startswith("mesh_"))'`
  - Expected: mesh_provider_active, mesh_provider_error_rate, etc.

### 2.4 AlertManager Configuration

- [ ] **AlertManager has webhook receiver configured**
  - Command: `curl -s http://localhost:9093/api/v1/status | jq '.config.receivers'`
  - Expected: At least one receiver with webhook_configs
  - URL should be: http://host.docker.internal:8000/webhook/unified or equivalent

- [ ] **Alert routing is configured**
  - Command: `curl -s http://localhost:9093/api/v1/status | jq '.config.route'`
  - Expected: Route has receiver pointing to webhook receiver

- [ ] **No critical configuration errors**
  - Command: `docker-compose logs alertmanager | grep -i "error\|fatal"`
  - Expected: No errors (or only warning-level issues)

### 2.5 Data Flow Testing

- [ ] **Test alert can be created in Prometheus**
  - SSH into prometheus container: `docker-compose exec prometheus /bin/sh`
  - Create a test alert by modifying rules (optional)
  - Or wait for natural alert generation

- [ ] **Prometheus fires an alert**
  - Navigate to: http://localhost:9090/alerts
  - Expected: At least one alert in "Firing" state (may take 1-2 minutes)
  - Or trigger manually if possible

- [ ] **AlertManager receives the alert**
  - Navigate to: http://localhost:9093
  - Check: Alerts tab
  - Expected: Alert appears in AlertManager (within 30 seconds of being fired)

- [ ] **Webhook receives alert from AlertManager**
  - Check web server logs: `docker logs <container-id>`
  - Expected: POST request logged to `/webhook/unified`
  - Verify: Check application logs show alert processing

- [ ] **Alert is processed by handlers**
  - Metrics should increase: `curl -s 'http://localhost:9090/api/v1/query?query=alert_count'`
  - Expected: Non-zero value indicating alerts processed
  - Slack/Linear handlers may create external records

---

## 3. Kubernetes Helm Deployment Validation

### 3.1 Pre-Installation

- [ ] **Helm chart passes validation**
  - Command: `helm lint k8s/helm/monitoring/`
  - Expected: 0 errors, may have warnings
  - Command: `helm template monitoring k8s/helm/monitoring/ --validate`
  - Expected: Valid YAML output

- [ ] **Values file is complete**
  - Check: `k8s/helm/monitoring/values.yaml`
  - Has: image, replicas, resources, persistence, webhook config
  - All required fields present

- [ ] **Namespace exists or will be created**
  - Command: `kubectl create namespace observability --dry-run=client`
  - Expected: Success output
  - Actual: `kubectl create namespace observability` (run if needed)

### 3.2 Installation

- [ ] **Helm installation succeeds**
  - Command: `helm install monitoring k8s/helm/monitoring/ -n observability --create-namespace`
  - Expected: Status message "STATUS: deployed"

- [ ] **All pods start successfully**
  - Command: `kubectl get pods -n observability -w`
  - Wait: 2-3 minutes
  - Expected: All pods showing Ready 1/1 with status Running
  - Check each pod:
    - [ ] monitoring-prometheus-* (1 pod)
    - [ ] monitoring-alertmanager-* (1 pod)
    - [ ] monitoring-grafana-* (1 pod)

- [ ] **Pod startup logs are clean**
  - Command: `kubectl logs -n observability <pod-name>`
  - Expected: No FATAL or ERROR level logs (warnings OK)
  - Each pod: prometheus, alertmanager, grafana

- [ ] **Services are created and accessible**
  - Command: `kubectl get svc -n observability`
  - Expected: 3 services (monitoring-prometheus, monitoring-alertmanager, monitoring-grafana)
  - All with ClusterIP assigned

- [ ] **ConfigMaps are mounted correctly**
  - Command: `kubectl get configmap -n observability`
  - Expected: At least monitoring-config present
  - Verify: `kubectl describe configmap monitoring-config -n observability`

### 3.3 Service Connectivity

- [ ] **Port forward to Prometheus**
  - Command: `kubectl port-forward -n observability svc/monitoring-prometheus 9090:9090 &`
  - Access: http://localhost:9090
  - Expected: Prometheus UI loads

- [ ] **Port forward to AlertManager**
  - Command: `kubectl port-forward -n observability svc/monitoring-alertmanager 9093:9093 &`
  - Access: http://localhost:9093
  - Expected: AlertManager UI loads

- [ ] **Port forward to Grafana**
  - Command: `kubectl port-forward -n observability svc/monitoring-grafana 3000:3000 &`
  - Access: http://localhost:3000
  - Login: admin/admin
  - Expected: Grafana dashboard loads

### 3.4 Kubernetes-Specific Checks

- [ ] **HPA (Horizontal Pod Autoscaler) is configured**
  - Command: `kubectl get hpa -n observability`
  - Expected: monitoring HPA present
  - Min replicas: 3, Max replicas: 10

- [ ] **PDB (Pod Disruption Budget) is enforced**
  - Command: `kubectl get pdb -n observability`
  - Expected: monitoring PDB with min available = 2

- [ ] **RBAC roles are assigned**
  - Command: `kubectl get role,rolebinding -n observability`
  - Expected: monitoring roles and bindings present

- [ ] **Resource limits are set**
  - Command: `kubectl describe pod -n observability <pod-name> | grep -A 10 "Limits\|Requests"`
  - Expected: CPU and memory limits/requests visible
  - Check: Resources align with values.yaml

- [ ] **Liveness probes are configured**
  - Command: `kubectl describe pod -n observability <pod-name> | grep -A 3 "Liveness"`
  - Expected: Liveness probe configured
  - Initial delay: 10-30 seconds

- [ ] **Readiness probes are configured**
  - Command: `kubectl describe pod -n observability <pod-name> | grep -A 3 "Readiness"`
  - Expected: Readiness probe configured
  - Initial delay: 5-10 seconds

---

## 4. Configuration Validation

### 4.1 Webhook Configuration

- [ ] **Webhook receiver exists in AlertManager**
  - Check: `monitoring/alertmanager.yml` (Docker) or ConfigMap (K8s)
  - Expected: `receivers:` section with webhook receiver defined
  - URL must point to correct endpoint (docker.internal or service DNS)

- [ ] **Webhook URL is correctly formatted**
  - Expected format: `http://host:8000/webhook/unified` or `http://web-server:8000/webhook/unified`
  - Verify: Can be resolved from AlertManager container/pod

- [ ] **Alert routing uses webhook receiver**
  - Check: `alertmanager.yml` `route:` section
  - Expected: `receiver: webhook` or equivalent routing to webhook

- [ ] **Webhook endpoint auth exemption is active**
  - Check: `core/security/auth.py`
  - Expected: `/webhook/unified` in `exempt_paths` list
  - Line: Should be around line 50

### 4.2 Prometheus Configuration

- [ ] **Prometheus scrape config is valid YAML**
  - Command: `python -c "import yaml; yaml.safe_load(open('monitoring/prometheus.yml'))"`
  - Expected: No errors

- [ ] **Scrape targets are defined**
  - Check: `monitoring/prometheus.yml`
  - Expected: `scrape_configs:` has 5+ targets
  - Targets: prometheus, node-exporter, cadvisor, web-server, etc.

- [ ] **Scrape interval is reasonable**
  - Expected: 15s (default) to 60s (max)
  - Too frequent: Load on targets
  - Too infrequent: Delayed alerting

- [ ] **Metric retention is configured**
  - Command: `grep "storage.tsdb.retention" monitoring/prometheus.yml`
  - Expected: Retention policy (e.g., 15d)
  - Verify: Storage space available for retention period

- [ ] **Alert rules are configured**
  - Check: `monitoring/prometheus-rules.yml`
  - Expected: `alert:` rules section with 7+ rules
  - Rules: HighErrorRate, HighChurn, CoordinatorDown, LowAvailability, LowCoverage, SLAViolation, CostOverage

### 4.3 Alert Rules Validation

- [ ] **Each alert rule has required fields**
  - For each rule in `prometheus-rules.yml`:
    - [ ] `alert:` - Alert name
    - [ ] `expr:` - PromQL query
    - [ ] `for:` - Duration before firing
    - [ ] `labels:` - severity, etc.
    - [ ] `annotations:` - summary, description

- [ ] **Alert rule queries are syntactically valid**
  - Command: For each query, test in Prometheus: http://localhost:9090/graph
  - Expected: Query returns results without errors

- [ ] **Alert thresholds are reasonable**
  - HighErrorRate: > 5%
  - HighChurn: > 2 events/min
  - LowAvailability: < 80%
  - LowCoverage: < 85%
  - SLA: < 99%

- [ ] **Alert evaluation frequency is appropriate**
  - Check: `prometheus.yml` `evaluation_interval`
  - Expected: 15-30 seconds
  - Too frequent: CPU load
  - Too infrequent: Delayed alerting

### 4.4 Handler Configuration

- [ ] **MetricsHandler is configured**
  - Check: `core/webhook/handlers.py` MetricsHandler class
  - Expected: Initialized with MetricsHub singleton
  - Verify: handle() method records metrics

- [ ] **SlackHandler is configured** (if Slack integration enabled)
  - Check: `core/webhook/handlers.py` SlackHandler class
  - Expected: Webhook URL configured (in env or config)
  - Verify: handle() method formats message

- [ ] **LinearForwarder is configured** (if Linear integration enabled)
  - Check: `core/webhook/handlers.py` LinearForwarder class
  - Expected: Linear API key configured
  - Verify: handle() method creates issues

- [ ] **EventBusHandler is configured** (if NATS integration enabled)
  - Check: `core/webhook/handlers.py` EventBusHandler class
  - Expected: NATS server address configured
  - Verify: handle() method publishes events

---

## 5. Monitoring Stack Operation Validation

### 5.1 Prometheus Health

- [ ] **Prometheus is scraping metrics successfully**
  - Navigate to: http://localhost:9090/targets (or port-forward)
  - Expected: All targets show state="UP" with green indicator
  - If DOWN: Check target URL and network connectivity

- [ ] **Prometheus has metrics in time series database**
  - Navigate to: http://localhost:9090/graph
  - Run query: `up`
  - Expected: Results showing multiple series (one per target)

- [ ] **Prometheus storage is not filling up**
  - Command: `docker exec <prometheus-container> du -sh /prometheus`
  - Expected: Size < 80% of allocated storage
  - Verify: Monitor growth over 24 hours

- [ ] **Prometheus configuration reload works**
  - Command: `docker-compose exec prometheus curl -X POST http://localhost:9090/-/reload`
  - Expected: 200 OK response
  - Or: `kubectl exec -n observability <pod> -- curl -X POST http://localhost:9090/-/reload`

### 5.2 AlertManager Health

- [ ] **AlertManager is receiving metrics from Prometheus**
  - Navigate to: http://localhost:9093/status
  - Expected: Status shows "up"
  - Verify: Recent alert evaluation times

- [ ] **AlertManager alerts are evaluating**
  - Navigate to: http://localhost:9093
  - Check: "Alerts" tab shows recent alerts
  - Expected: Timestamps within last few minutes

- [ ] **AlertManager is routing alerts correctly**
  - Navigate to: http://localhost:9093/status
  - Check: Configuration shows webhook receiver
  - Expected: Route matches alerts to webhook receiver

- [ ] **AlertManager silences can be created and deleted**
  - Click: "New Silence" button
  - Enter: Test data
  - Expected: Silence created successfully
  - Verify: Appears in Silences list
  - Delete: Silence removes from list

### 5.3 Webhook Integration Health

- [ ] **Webhook receives test alert**
  - Use: curl command from QUICK_REFERENCE.md
  - Send: Test alert to `/webhook/unified`
  - Expected: 200 OK response from endpoint

- [ ] **Webhook handlers process alert**
  - Check: Application logs for processing message
  - Expected: MetricsHandler records alert
  - Expected: Other handlers process without errors

- [ ] **Alert latency is acceptable**
  - Measure: Time from Prometheus firing alert to webhook receiving it
  - Expected: < 1 second typically
  - Alert "for" duration affects this

- [ ] **Webhook handles alert burst gracefully**
  - Send: Multiple alerts rapidly to `/webhook/unified`
  - Expected: All processed without drops or errors
  - Verify: Response times degrade gracefully

### 5.4 Metrics Flow Validation

- [ ] **Mesh provider metrics are collected**
  - Query Prometheus: `mesh_provider_active`
  - Expected: Results with provider labels
  - Check: Multiple providers if configured

- [ ] **Topology metrics are updating**
  - Query: `mesh_provider_churn_rate`
  - Expected: Values changing over time (refresh graph)
  - Verify: Staleness metrics updated recently

- [ ] **Cost metrics are being tracked**
  - Query: `mesh_cost_per_operation`
  - Expected: Non-zero values
  - Verify: Multiple cost dimensions if configured

- [ ] **Error rate metrics are collected**
  - Query: `mesh_provider_error_rate`
  - Expected: Numeric values (0-100)
  - Verify: Updates as errors occur

---

## 6. Grafana Dashboard Validation

### 6.1 Grafana Access

- [ ] **Grafana is accessible**
  - Navigate to: http://localhost:3000 (or port-forward)
  - Expected: Login page loads

- [ ] **Default credentials work**
  - Login: admin/admin
  - Expected: Successful login, redirects to home
  - Action: Change password for production

- [ ] **Prometheus data source is configured**
  - Navigate to: Configuration > Data Sources
  - Expected: Prometheus data source present
  - URL: http://prometheus:9090 (or equivalent)
  - Expected: Status shows "Data source is working"

- [ ] **Dashboards are loaded**
  - Navigate to: Dashboards
  - Expected: At least 2 dashboards visible
  - Dashboard names: mesh-topology, mesh-costs (or similar)

### 6.2 Dashboard Functionality

- [ ] **Mesh Topology dashboard loads**
  - Open: mesh-topology dashboard
  - Expected: Dashboard renders without errors
  - Panels: Provider health, churn rate, availability, coverage

- [ ] **Mesh Costs dashboard loads**
  - Open: mesh-costs dashboard
  - Expected: Dashboard renders without errors
  - Panels: Cost per operation, budget tracking, SLA compliance

- [ ] **Dashboard queries are working**
  - Check: Each panel shows data
  - Expected: No "No Data" errors
  - Verify: Panels have metrics

- [ ] **Dashboard variables work** (if configured)
  - Check: Variable dropdowns (e.g., provider selection)
  - Expected: Dropdowns populate with values
  - Verify: Changing variable updates dashboard

- [ ] **Time range selector works**
  - Change: Time range (1h, 24h, 7d, etc.)
  - Expected: Dashboard updates to show selected time range
  - Verify: Data changes appropriately

### 6.3 Alerting Integration

- [ ] **Alerts are visible in Grafana**
  - Navigate to: Alerts or Check Health icon
  - Expected: Any firing alerts shown
  - Verify: Alert names match AlertManager alerts

- [ ] **Dashboard annotations show alerts**
  - Check: Dashboard panels for alert markers
  - Expected: Vertical lines or markers where alerts fired
  - Verify: Correlates with metrics changes

---

## 7. Security Validation

### 7.1 Authentication & Authorization

- [ ] **Webhook endpoint is auth-exempt**
  - Check: `core/security/auth.py` line 50
  - Expected: `/webhook/unified` in `exempt_paths`
  - Verify: Can curl without auth token

- [ ] **Other endpoints require auth**
  - Try: `curl -s http://localhost:8000/metrics`
  - Expected: 401 Unauthorized (if auth required)
  - Or: Verify auth token required in request headers

- [ ] **Grafana admin credentials secured**
  - Action: Change default admin/admin password
  - Expected: Password changed on first login
  - Verify: New password works

- [ ] **AlertManager has no default credentials**
  - AlertManager: No authentication by default (expected)
  - Verify: Behind network policies or firewall
  - Action: Don't expose AlertManager UI to untrusted networks

### 7.2 Network Security

- [ ] **Services are not exposed unnecessarily**
  - Command: `docker ps` or `kubectl get svc -n observability`
  - Verify: Only required ports exposed
  - Ports: 9090 (Prometheus), 9093 (AlertManager), 3000 (Grafana)

- [ ] **Webhook endpoint validates input**
  - Send: Invalid JSON to `/webhook/unified`
  - Expected: 400 Bad Request or 422 Unprocessable Entity
  - Verify: Not 500 Internal Server Error

- [ ] **Sensitive data not logged**
  - Check: Logs for API keys, tokens, credentials
  - Expected: No sensitive data in logs
  - Verify: AlertManager and handler logs

- [ ] **TLS/SSL used for production**
  - Note: Docker Compose typically HTTP only
  - Action: Enable TLS for Kubernetes deployment
  - Verify: All external connections encrypted

### 7.3 Data Protection

- [ ] **Prometheus metrics data is retained appropriately**
  - Check: `monitoring/prometheus.yml` retention setting
  - Expected: Retention balances disk usage and data availability
  - Typical: 15 days to 30 days

- [ ] **Alert silence data is not persisted insecurely**
  - Verify: AlertManager uses in-memory or secured storage
  - Expected: No unencrypted backup of silences

- [ ] **Grafana API keys have expiration**
  - Navigate to: Configuration > API Keys
  - Expected: Keys have expiration dates
  - Verify: Expired keys are rotated

---

## 8. Performance & Load Testing

### 8.1 Resource Consumption

- [ ] **Prometheus memory usage is acceptable**
  - Command: `docker stats` or `kubectl top pod -n observability`
  - Expected: < 2GB for typical deployment
  - Monitor: Memory growth over 24 hours

- [ ] **Prometheus CPU usage is acceptable**
  - Expected: < 50% CPU average (depends on query load)
  - Monitor: CPU spikes during scrapes

- [ ] **AlertManager memory usage is acceptable**
  - Expected: < 100MB
  - Monitor: Should not grow unbounded

- [ ] **AlertManager alert processing latency**
  - Expected: < 30 seconds from rule evaluation to webhook
  - Verify: Check alert firing timestamp vs webhook receive time

### 8.2 Throughput

- [ ] **Webhook handles 10+ alerts per second**
  - Test: Send 100+ alerts to `/webhook/unified` in rapid succession
  - Expected: All processed without timeouts or drops
  - Verify: No 503 Service Unavailable errors

- [ ] **Prometheus handles 1000+ metrics per scrape**
  - Verify: Scrape duration < 5 seconds
  - Monitor: Scrape duration in Prometheus UI

- [ ] **Grafana dashboard loads within 3 seconds**
  - Measure: Dashboard load time
  - Expected: < 3 seconds on average
  - Monitor: Query performance for large time ranges

### 8.3 Scalability

- [ ] **HPA scales up under load** (Kubernetes only)
  - Action: Generate sustained load to /webhook/unified
  - Expected: Pod count increases (monitor with `kubectl get hpa`)
  - Verify: Min 3 → up to 10 replicas

- [ ] **HPA scales down after load reduction**
  - Action: Stop load generation
  - Wait: 5 minutes
  - Expected: Pod count decreases back to minimum
  - Verify: Takes 3-5 minutes to scale down

- [ ] **PDB prevents too many pod disruptions**
  - Command: `kubectl get pdb -n observability`
  - Expected: Min available = 2
  - Verify: Kubernetes respects disruption budget

---

## 9. Documentation Validation

### 9.1 Documentation Completeness

- [ ] **QUICK_REFERENCE.md exists and is current**
  - File: `monitoring/QUICK_REFERENCE.md`
  - Contains: Common commands, port-forward patterns, health checks
  - Expected: Printable, 2-3 pages, actionable

- [ ] **E2E_TESTING_GUIDE.md covers all scenarios**
  - File: `monitoring/E2E_TESTING_GUIDE.md`
  - Contains: 6-point validation, 3 test scenarios, debugging
  - Expected: Complete and up-to-date

- [ ] **DEPLOYMENT_GUIDE.md is comprehensive**
  - File: `k8s/helm/monitoring/DEPLOYMENT_GUIDE.md`
  - Contains: Quick start, configuration, scaling, troubleshooting
  - Expected: 500+ lines, production-ready

- [ ] **ARCHITECTURE.md explains design**
  - File: `monitoring/ARCHITECTURE.md`
  - Contains: System design, components, data flow
  - Expected: Detailed and accurate

- [ ] **ALERT_REFERENCE.md documents all rules**
  - File: `monitoring/ALERT_REFERENCE.md`
  - Contains: All 7 alert rules with thresholds and resolution
  - Expected: Complete reference

- [ ] **TROUBLESHOOTING.md has solutions**
  - File: `monitoring/TROUBLESHOOTING.md`
  - Contains: Common issues and step-by-step fixes
  - Expected: Covers all common failure modes

### 9.2 Code Comments & Inline Documentation

- [ ] **Phase 2A code has docstrings**
  - Check: Classes and functions in core/webhook, core/metrics, core/events
  - Expected: Triple-quoted docstrings on all public functions
  - Verify: Explain purpose, parameters, return values

- [ ] **Complex logic is explained**
  - Check: EventCorrelator cascade detection, AlertEnvelope format detection
  - Expected: Inline comments explaining algorithm
  - Verify: Non-obvious logic is documented

---

## 10. Test Coverage Validation

### 10.1 Unit Test Execution

- [ ] **All unit tests pass**
  - Command: `pytest tests/test_webhook_handlers.py tests/test_metrics_hub.py tests/test_event_alerting.py -v`
  - Expected: 91/91 tests passing
  - Check: No FAILED or ERROR statuses

- [ ] **Webhook handler tests pass**
  - Command: `pytest tests/test_webhook_handlers.py -v`
  - Expected: 20/20 passing
  - Verify: AlertEnvelope, MetricsHandler, SlackHandler, LinearForwarder, EventBusHandler

- [ ] **Metrics hub tests pass**
  - Command: `pytest tests/test_metrics_hub.py -v`
  - Expected: 34/34 passing
  - Verify: Metrics recording, aggregation, retention

- [ ] **Event alerting tests pass**
  - Command: `pytest tests/test_event_alerting.py -v`
  - Expected: 37/37 passing
  - Verify: Alert generation, correlation, cascading failures

### 10.2 Integration Test Execution

- [ ] **End-to-end alert test script runs**
  - Command: `python monitoring/test_e2e_alerts.py`
  - Expected: All validation steps pass
  - Verify: Complete flow from metrics to handlers

- [ ] **Integration tests pass**
  - Command: `pytest tests/test_e2e_integration.py -v`
  - Expected: 40+ integration tests passing
  - Verify: Prometheus → AlertManager → Webhook → Handlers

### 10.3 Code Quality

- [ ] **Code passes linting**
  - Command: `pylint core/webhook core/metrics core/events` (if enabled)
  - Expected: Score > 8.0 or similar acceptable threshold
  - Verify: No critical style issues

- [ ] **Code has no type errors** (if using type hints)
  - Command: `mypy core/webhook core/metrics core/events` (if enabled)
  - Expected: 0 errors
  - Verify: Type hints are correct

- [ ] **Code has no import issues**
  - Command: `python -m py_compile core/webhook/*.py core/metrics/*.py core/events/*.py`
  - Expected: All files compile successfully
  - Verify: No circular imports or missing dependencies

---

## 11. Operational Readiness

### 11.1 Runbook & Emergency Procedures

- [ ] **Alert runbooks exist**
  - Files: Should exist in `monitoring/` or referenced in alerts
  - Expected: At least 5 runbooks for common alerts
  - Verify: Each alert has runbook URL (annotations.runbook_url)

- [ ] **Emergency escalation procedure documented**
  - Expected: Clear process for critical alerts
  - Verify: Who to contact, when to escalate, how to page

- [ ] **Data backup strategy documented**
  - Expected: How Prometheus data is backed up
  - Verify: Recovery procedures exist

### 11.2 Monitoring the Monitor

- [ ] **Prometheus uptime is monitored**
  - Expected: Alert if Prometheus down for > 5 minutes
  - Verify: Alert rule exists

- [ ] **AlertManager uptime is monitored**
  - Expected: Alert if AlertManager down for > 5 minutes
  - Verify: Alert rule exists

- [ ] **Webhook endpoint uptime is monitored**
  - Expected: Health check endpoint exists
  - Verify: `curl http://localhost:8000/webhook/unified` or similar

- [ ] **Grafana uptime is monitored**
  - Expected: Alert if Grafana down for > 10 minutes
  - Verify: Alert rule exists

### 11.3 Capacity Planning

- [ ] **Prometheus disk space requirement documented**
  - Expected: Calculation based on metrics rate and retention
  - Typical: 500MB - 5GB per 30 days
  - Verify: Current allocation meets requirement

- [ ] **Memory requirements documented**
  - Expected: Prometheus 1-2GB, AlertManager 100MB, Grafana 500MB
  - Verify: Cluster has sufficient resources

- [ ] **Network bandwidth requirements estimated**
  - Expected: Metrics ingest rate documented (e.g., 50KB/s)
  - Verify: Network has sufficient capacity

---

## 12. Final Validation Checklist

### 12.1 Complete Deployment Flow

- [ ] **Fresh deployment succeeds from scratch**
  - Action: Destroy and recreate entire stack
  - Command: `docker-compose down -v && docker-compose up -d` (Docker)
  - Or: `helm uninstall monitoring && helm install monitoring k8s/helm/monitoring/` (K8s)
  - Expected: All services up and healthy in < 5 minutes

- [ ] **All services reach Ready state**
  - Expected: No CrashLoopBackOff or pending states
  - Verify: All probes passing (liveness, readiness)

- [ ] **Alerts flow end-to-end**
  - Expected: Metrics → Prometheus → AlertManager → Webhook → Handlers
  - Time: < 1 minute from metric change to handler processing
  - Verify: No stages are stuck or delayed

### 12.2 Cross-Checklist Validation

- [ ] **No blockers in Code & Configuration** (Section 1)
- [ ] **No blockers in Docker Compose** (Section 2)
- [ ] **No blockers in Kubernetes** (Section 3)
- [ ] **No issues in Configuration** (Section 4)
- [ ] **All monitoring stack healthy** (Section 5)
- [ ] **Grafana dashboards operational** (Section 6)
- [ ] **Security controls in place** (Section 7)
- [ ] **Performance acceptable** (Section 8)
- [ ] **Documentation complete** (Section 9)
- [ ] **All tests passing** (Section 10)
- [ ] **Operational procedures ready** (Section 11)

### 12.3 Sign-Off

- [ ] **Deployment date**: ____________
- [ ] **Validated by**: ____________
- [ ] **Team**: ____________
- [ ] **Environment**: ☐ Dev ☐ Staging ☐ Production
- [ ] **Issues found and resolved**: ____________
- [ ] **Ready for production**: ☐ Yes ☐ No (explain)

---

## Quick Status Check (Abbreviated Checklist)

For ongoing operational validation, use this abbreviated checklist:

```bash
# Docker Compose Quick Check
docker-compose ps                           # All 5 services up
curl -s http://localhost:9090/-/healthy     # Prometheus OK
curl -s http://localhost:9093/-/healthy     # AlertManager OK
curl -s http://localhost:3000/api/health    # Grafana OK
curl -s 'http://localhost:9090/api/v1/query?query=up' | jq '.data.result | length'  # Metrics flowing

# Kubernetes Quick Check
kubectl get pods -n observability           # All pods Running
kubectl get hpa -n observability            # HPA configured
kubectl top pods -n observability           # Resources OK
helm status monitoring -n observability     # Release deployed
```

---

## Troubleshooting This Checklist

**If you encounter issues during validation:**

1. **Check Phase 2A documentation**: See monitoring/TROUBLESHOOTING.md
2. **Review logs**: Docker Compose (`docker-compose logs`) or K8s (`kubectl logs`)
3. **Verify prerequisites**: Ensure all items in Section 1 are complete
4. **Test components in isolation**: Start with Prometheus, then AlertManager, then webhook
5. **Consult runbooks**: Check for known issues and resolutions
6. **Escalate if needed**: Contact your observability team

---

**Status**: This checklist is comprehensive and production-ready for Phase 2A Mesh-Swarm-Hive Monitoring.

**Last Updated**: Phase 2A completion documentation

**Next Steps**: Move to Phase 2B or continue Phase 2A enhancements as needed.
