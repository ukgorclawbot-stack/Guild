# Guild Orchestration Director - Quick Reference

## 🚀 Launch Commands

```powershell
# Standard start (60s interval)
.\scripts\windows\start_orchestration_director.ps1

# Fast monitoring (30s interval)
.\scripts\windows\start_orchestration_director.ps1 -Interval 30

# Background mode
.\scripts\windows\start_orchestration_director.ps1 -Background
```

## 📊 Check Status

```powershell
# View recent snapshots
Get-ChildItem ".opencode\runs\orchestration\snapshots" | Sort-Object LastWriteTime -Descending | Select-Object -First 5

# Read latest snapshot
Get-Content ".opencode\runs\orchestration\snapshots\snapshot-$(Get-Date -Format 'yyyyMMdd')*.json" | Select-Object -Last 1 | ConvertFrom-Json | Format-List

# Monitor logs (if file logging enabled)
Get-Content ".opencode\runs\orchestration\orchestration.log" -Tail 50 -Wait
```

## 🐳 Docker Infrastructure

```bash
# Start NATS, Prometheus, Grafana
docker-compose -f docker-compose.orchestration.yml up -d

# Check status
docker-compose -f docker-compose.orchestration.yml ps

# View logs
docker-compose -f docker-compose.orchestration.yml logs -f

# Stop
docker-compose -f docker-compose.orchestration.yml down
```

## 🔍 Service URLs

| Service | URL | Purpose |
|---------|-----|---------|
| NATS Monitoring | http://localhost:8222 | Message broker status |
| Prometheus | http://localhost:9090 | Metrics queries |
| Grafana | http://localhost:3000 | Dashboards (admin/admin) |
| Metrics Server | http://localhost:8000/metrics | AAS metrics endpoint |

## 🎯 Context Dimensions

The director monitors **7 dimensions** every cycle:

1. **Resource** - CPU, memory, disk, idle time
2. **Task** - Guild task board state, priorities
3. **Git** - Repository cleanliness
4. **Metrics** - Prometheus metrics
5. **Roadmap** - Phase progress
6. **Contract** - Schema health
7. **Workflow** - Active profiles

## 🤝 Agent Council

**5 agents** vote on every decision:

- **ResourceAgent** - Monitors system load
- **TaskAgent** - Analyzes task priorities
- **RoadmapAgent** - Ensures strategic alignment
- **QualityAgent** - Guards code quality
- **FederationAgent** - Validates contracts

## 🔄 Workflow Transitions

| From | To | Trigger |
|------|-----|---------|
| balanced | aggressive | Low CPU + high task pressure |
| balanced | conservative | High CPU or memory |
| aggressive | balanced | Task pressure drops |
| * (any) | pause | Contract violations |

## 📡 NATS Topics

| Topic | Content |
|-------|---------|
| `aas.orchestration.context` | Context snapshots |
| `aas.orchestration.decisions` | Council decisions |
| `aas.orchestration.commands` | Control commands |
| `aas.orchestration.events` | Lifecycle events |

## 🛠️ Configuration

Edit `orchestration_config.yaml` for:

- Monitor interval
- Resource thresholds
- Agent voting strategy
- Workflow adaptation rules
- Integration toggles

## 🔧 Troubleshooting

### Director Won't Start
```powershell
# Check Python
.\.venv\Scripts\python.exe --version

# Test import
.\.venv\Scripts\python.exe -c "from scripts.guild_orchestration_director import OrchestrationDirector; print('OK')"
```

### NATS Connection Failed
```bash
# Check NATS running
docker ps | grep nats

# Restart NATS
docker-compose -f docker-compose.orchestration.yml restart nats

# Check NATS logs
docker logs aas-nats
```

### No Context Gathered
```powershell
# Check Prometheus metrics
Invoke-WebRequest http://localhost:8000/metrics

# Check task board
Test-Path "guild\tasks"

# Check git repos
git status
```

## 📚 Documentation

- **Full Guide**: [docs/ORCHESTRATION_DIRECTOR.md](docs/ORCHESTRATION_DIRECTOR.md)
- **Phase 5 Roadmap**: [docs/ROADMAP.md](docs/ROADMAP.md#phase-5-autonomy--evolution)
- **Completion Report**: [PHASE_5_ORCHESTRATION_COMPLETE.md](PHASE_5_ORCHESTRATION_COMPLETE.md)

## 🎓 Key Concepts

**Omniscient Context** = Complete system state across all 7 dimensions

**Agent Council** = Multi-agent voting system for intelligent decisions

**Federation** = NATS-based communication with contract-based envelopes

**Adaptation** = Automatic workflow transitions based on conditions

---

**"The culmination of every piece of the AAS Suite."**
