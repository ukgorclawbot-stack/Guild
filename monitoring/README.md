# Monitoring System - Docker Compose Stack

**For**: Solo maintainers wanting production-grade observability for Mesh Coordinator  
**Status**: ✅ Operational  
**Last Updated**: March 27, 2026

---

## 30-Second Start

```bash
cd monitoring
docker-compose up -d

# Access services
# Prometheus: http://localhost:9090
# Grafana: http://localhost:3000 (admin/admin)
# AlertManager: http://localhost:9093
```

---

## What You Get

**5 Services in One Command**:
- **Prometheus**: Metrics database + alert engine
- **Grafana**: Beautiful dashboards and visualizations
- **AlertManager**: Alert routing and notifications
- **Node Exporter**: Host system metrics (CPU, memory, disk)
- **cAdvisor**: Docker container metrics

**16 Alert Rules**:
- Service availability (MeshCoordinatorDown)
- Performance (latency thresholds)
- Resource usage (memory, disk, CPU)
- Error rates and consensus health
- Cost anomalies

**Pre-configured Dashboard**:
- Real-time metrics for Mesh Coordinator
- Service health status
- Resource utilization charts
- Alert history

---

## Documentation

| Doc | Purpose | When |
|-----|---------|------|
| **[QUICK_HEALTH_CHECK.md](QUICK_HEALTH_CHECK.md)** | 5-minute system verification | Every day |
| **[MAINTENANCE_GUIDE.md](MAINTENANCE_GUIDE.md)** | Day-to-day operations & procedures | Daily maintenance |
| **[ALERT_REFERENCE.md](ALERT_REFERENCE.md)** | What each alert means & how to respond | When alerts fire |
| **[ARCHITECTURE.md](ARCHITECTURE.md)** | How the system works | Understanding design |
| **[TROUBLESHOOTING.md](TROUBLESHOOTING.md)** | Common problems & fixes | When things break |
| **[VERIFICATION_REPORT_2026_03_27.md](VERIFICATION_REPORT_2026_03_27.md)** | Phase 1 validation results | Reference/historical |
| **[SETUP_GUIDE.md](SETUP_GUIDE.md)** | Configuration & troubleshooting reference | Initial setup |

---

## Quick Commands

### Start/Stop

```bash
# Start monitoring stack
cd monitoring && docker-compose up -d

# Stop (graceful shutdown)
docker-compose down

# Restart individual service
docker-compose restart prometheus

# View logs
docker-compose logs -f prometheus
```

### Health Check

```bash
# Simple check
docker-compose ps

# Detailed check
./quick_check.sh  # Or see QUICK_HEALTH_CHECK.md

# Check metrics are flowing
curl http://localhost:9090/api/v1/targets
```

### Access Services

```bash
# Prometheus: Query metrics, view alerts
open http://localhost:9090

# Grafana: View dashboards
open http://localhost:3000  # admin/admin

# AlertManager: View alert status
open http://localhost:9093

# Node Exporter: Raw metrics
curl http://localhost:9100/metrics | head -20

# cAdvisor: Container metrics
curl http://localhost:8080/metrics | head -20
```

---

## Common Tasks

### Enable Slack Notifications

1. Create Slack webhook: https://api.slack.com/apps
2. Set environment variable:
   ```bash
   export SLACK_WEBHOOK_URL="https://hooks.slack.com/..."
   ```
3. Update `alertmanager.yml` with Slack config (template provided in comments)
4. Restart AlertManager: `docker-compose restart alertmanager`

### Add Custom Alert

1. Edit `prometheus-rules.yml`
2. Add new alert rule
3. Reload: `curl -X POST http://localhost:9090/-/reload`

### View Metrics

1. Go to http://localhost:9090/graph
2. Enter PromQL query, e.g.: `up{job="mesh-coordinator"}`
3. Click Execute

**Useful Queries**:
```promql
# System availability
up{job="mesh-coordinator"}

# Memory usage
process_resident_memory_bytes / 1024 / 1024

# Error rate
rate(mesh_directory_errors_total[5m])

# Latency
histogram_quantile(0.99, rate(mesh_directory_lookup_latency_seconds_bucket[5m]))
```

---

## System Architecture

```
┌─ Mesh Coordinator (your app at :8000)
│  └─ /metrics endpoint → Prometheus scrapes
│
├─ Prometheus (:9090)
│  ├─ Time-series database
│  ├─ Evaluates alert rules
│  └─ Sends to AlertManager
│
├─ Grafana (:3000)
│  ├─ Beautiful dashboards
│  └─ Queries Prometheus for graphs
│
├─ AlertManager (:9093)
│  ├─ Routes alerts by severity
│  ├─ Sends to Slack (when configured)
│  └─ Deduplicates and repeats
│
├─ Node Exporter (:9100)
│  └─ Collects host metrics
│
└─ cAdvisor (:8080)
   └─ Collects container metrics
```

---

## Monitoring Your Mesh Coordinator

### Before Starting

Make sure your Mesh Coordinator has a metrics endpoint:

```python
# Your app at port 8000 should have:
@app.route('/metrics')
def metrics():
    # Return Prometheus-format metrics
    return prometheus_client.generate_latest()
```

### After Starting Coordinator

1. Run coordinator: `python your_app.py` (must expose `/metrics`)
2. Start monitoring: `docker-compose up -d`
3. Wait 30 seconds for first scrape
4. Check Prometheus: http://localhost:9090/targets
5. Should see `mesh-coordinator:8000` as "UP"
6. View in Grafana: http://localhost:3000

### Monitor Alerts

Go to http://localhost:9090/alerts to see:
- **FIRING**: Red - requires attention
- **INACTIVE**: Green - everything OK

See **[ALERT_REFERENCE.md](ALERT_REFERENCE.md)** for what each alert means.

---

## Troubleshooting

### Container won't start
```bash
docker-compose logs <service>
# See TROUBLESHOOTING.md for solutions
```

### No metrics in Prometheus
```bash
# Check targets
curl http://localhost:9090/api/v1/targets | grep health

# If mesh-coordinator is DOWN:
# - Start your app with /metrics endpoint
# - Verify http://localhost:8000/metrics works
# - Wait 30 seconds for scrape
```

### Grafana shows no data
```bash
# Test Prometheus datasource:
# 1. http://localhost:3000 → Data Sources → Prometheus
# 2. Click "Test" button
# 3. Should say "Data source is working"
```

See **[TROUBLESHOOTING.md](TROUBLESHOOTING.md)** for more problems & solutions.

---

## Configuration Files

| File | Purpose |
|------|---------|
| `docker-compose.yml` | Service definitions |
| `prometheus.yml` | Prometheus config (scrape targets, intervals) |
| `prometheus-rules.yml` | 16 alert rules + 8 recording rules |
| `alertmanager.yml` | Alert routing (severity levels, receivers) |
| `grafana-provisioning/` | Dashboard and datasource auto-configuration |

---

## Storage

**Location**: `monitoring/prometheus/data/`  
**Default Retention**: 30 days or 50GB (whichever comes first)  
**Typical Size**: ~10MB per million metrics

To change retention, edit `prometheus.yml`:
```yaml
global:
  retention:
    retention: 60d      # Keep 60 days instead of 30
    size: '100GB'       # Or 100GB instead of 50GB
```

---

## Performance Notes

**Memory Usage**:
- Prometheus: ~500MB typical
- Grafana: ~300MB typical
- AlertManager: ~100MB typical
- Node Exporter: ~50MB typical
- cAdvisor: ~200MB typical

**Disk Usage**:
- ~10MB per million metrics collected
- At typical rates: ~1-2GB per month
- 30-day retention ≈ 1-2GB

**CPU**:
- Minimal (<1% each service when idle)
- Scales with metrics cardinality and query complexity

---

## Security Notes

**Current Setup (Development)**:
- No authentication enabled
- Services only accessible on localhost
- Suitable for local development and single-machine deployment

**For Production**:
- Add authentication (reverse proxy with auth)
- Enable TLS/HTTPS
- Restrict network access
- Add rate limiting
- See monitoring documentation or deployment guides

---

## Next Steps

1. **Today**: Get it running, verify it works
2. **This Week**: Enable Slack notifications, create custom dashboards
3. **This Month**: Set up retention policies, optimize storage
4. **Later**: Deploy to Kubernetes, add HA setup

---

## Quick Reference

| Need | Command |
|------|---------|
| Start system | `docker-compose up -d` |
| Stop system | `docker-compose down` |
| Check health | `./quick_check.sh` |
| View logs | `docker-compose logs -f prometheus` |
| Query metrics | http://localhost:9090/graph |
| View dashboards | http://localhost:3000 |
| Check alerts | http://localhost:9090/alerts |

---

## Support Docs

- **I see an alert**: [ALERT_REFERENCE.md](ALERT_REFERENCE.md)
- **Something isn't working**: [TROUBLESHOOTING.md](TROUBLESHOOTING.md)
- **How do I maintain this?**: [MAINTENANCE_GUIDE.md](MAINTENANCE_GUIDE.md)
- **How does it work?**: [ARCHITECTURE.md](ARCHITECTURE.md)
- **5-minute check**: [QUICK_HEALTH_CHECK.md](QUICK_HEALTH_CHECK.md)

---

## Status

✅ **Phase 1 (Local Validation)**: Complete  
✅ **All 5 Services**: Running and healthy  
✅ **16 Alert Rules**: Loaded and evaluating  
✅ **Documentation**: Comprehensive self-maintenance guides  

**Next**: Phase 1.5 documentation enhancements + Phase 2 Kubernetes preparation

---

**Maintained By**: Aarogaming  
**Last Verified**: March 27, 2026  
**Contact**: See project README for support
