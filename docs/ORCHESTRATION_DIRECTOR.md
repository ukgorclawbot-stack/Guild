# Guild Orchestration Director

**Phase 5: Autonomy & Evolution - The Culmination of AAS**

The Orchestration Director is the intelligent, aware, and informed coordination system that integrates **all** AAS components into a unified, self-aware automation platform.

## 🎯 Vision

This represents the Phase 5 culmination described in the [AAS Roadmap](../docs/ROADMAP.md) - a self-evolving system that:

1. **Monitors continuously** - Resource usage, task priorities, git state, roadmap progress, contract health
2. **Gathers context** - Omniscient awareness across all AAS modules and repositories
3. **Makes intelligent decisions** - Multi-agent council deliberates on optimal actions
4. **Coordinates workflows** - Dynamic adaptation of workflow profiles based on conditions
5. **Communicates federally** - NATS-based message passing across Guild, Library, Maelstrom, Workbench, Merlin, MyFortress, AndroidApp, and optional external repos.
6. **Learns and adapts** - Persists snapshots and outcomes to optimize future decisions

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    Orchestration Director                        │
│                     (Phase 5 Culmination)                        │
└────────────────────────┬────────────────────────────────────────┘
                         │
         ┌───────────────┼───────────────┐
         │               │               │
         ▼               ▼               ▼
    ┌────────┐     ┌─────────┐    ┌──────────┐
    │Context │     │ Agent   │    │Federation│
    │Gatherer│     │ Council │    │Messenger │
    └────┬───┘     └────┬────┘    └────┬─────┘
         │              │              │
    ┌────┴──────┐  ┌───┴────┐    ┌────┴─────┐
    │7 Dimensions│ │5 Agents│    │   NATS   │
    └───────────┘  └────────┘    └──────────┘
         │
    ┌────┴─────────────────────────────────┐
    │                                       │
    ▼                                       ▼
Resource  Task   Git  Metrics  Roadmap  Contract  Workflow
Context Context Context Context Context Context Context
```

### Context Dimensions

The director gathers context from **7 dimensions**:

1. **Resource** - CPU%, memory%, disk%, idle time, network latency
2. **Task** - Guild task board state, priorities, completion rates
3. **Git** - Repository cleanliness, unmerged branches, ahead commits
4. **Metrics** - Prometheus metrics from metrics server
5. **Roadmap** - Current phase, completion %, active milestones
6. **Contract** - Federation contract health, schema violations
7. **Workflow** - Active profiles, cycles remaining, heartbeats

Contract context is sourced from both local AAS schemas and **Library contract authority** paths (`Library/contracts/discovery`, `governance`, `runtime`, `events`, `capabilities`).

### Agent Council

**5 specialized agents** vote on optimal actions:

1. **ResourceAgent** - Monitors system resources, votes for workload-appropriate profiles
2. **TaskAgent** - Analyzes task priorities and pressure, advocates for throughput
3. **RoadmapAgent** - Ensures strategic alignment, flags blocked items
4. **QualityAgent** - Guards code quality, slows down when repos are dirty
5. **FederationAgent** - Validates contract health, pauses on violations

**Voting Strategy**: Majority wins, with confidence threshold (default 0.6)

### Federation Communication

All context and decisions are published via **NATS** to federation topics:

- `aas.orchestration.context` - Context snapshots every cycle
- `aas.orchestration.decisions` - Council decisions with reasoning
- `aas.orchestration.records.decision.v1` - Canonical `governance.decision_record.v1` envelopes
- `aas.orchestration.records.work_packet.v1` - Canonical `runtime.work_packet_record.v1` envelopes
- `aas.orchestration.records.roadmap.v1` - Canonical `governance.roadmap_record.v1` envelopes
- `aas.orchestration.records.outcome.v1` - Canonical `runtime.outcome_record.v1` envelopes emitted by scheduler cycles
- `aas.orchestration.commands` - Workflow transition commands
- `aas.orchestration.events` - Lifecycle events (start, stop, error)

Other AAS modules (Guild, Library, Maelstrom, etc.) can subscribe to these topics.

### Schema Hardening

All canonical records (decision, work-packet, outcome, roadmap) are validated against their JSON Schema contracts **before** being:
1. Written to local disk (`.opencode/runs/orchestration/records/`)
2. Published to NATS

Invalid records:
- **Outcome records**: quarantined to `.../records/outcome/invalid/` subdirectory
- **Other records**: not written or published (logged as error)

This ensures all federated messages comply with Library vNext contracts.

### Record Validation

Validate all orchestration records (schema + linkage integrity):

```bash
# Validate all records (schema + linkage)
python scripts/validate_orchestration_records.py --repo-root .

# Verbose mode (per-file validation results)
python scripts/validate_orchestration_records.py --repo-root . --verbose

# Skip schema validation (linkage only)
python scripts/validate_orchestration_records.py --skip-schema

# Skip linkage validation (schema only)
python scripts/validate_orchestration_records.py --skip-linkage

# Emit Prometheus metrics during validation
python scripts/validate_orchestration_records.py --emit-metrics
```

The validator checks:
- **Schema compliance**: All records validate against their `.schema.json` contracts
- **Linkage integrity**: All `outcome_record.work_packet_id` references point to valid work-packet records
- **JSON validity**: All record files parse correctly

Direct module usage is also supported for Guild agents and CI helpers:

```python
from pathlib import Path

from core.orchestration_validation import run_validation

results = run_validation(
    repo_root=Path("."),
    skip_schema=True,
)

if not results.is_valid():
    raise SystemExit(1)
```

Exit codes:
- `0` = All validations passed
- `1` = One or more validation failures (CI-friendly)

#### CI Integration

The validation runs automatically in CI (`ci.yml`) after the Library consumption contract check:

```yaml
- name: Validate orchestration records (schema + linkage)
  run: |
    if [ -f scripts/validate_orchestration_records.py ]; then
      python scripts/validate_orchestration_records.py --repo-root .
    else
      echo "Skipping orchestration record validation; script missing"
    fi
```

This ensures all canonical records comply with Library vNext contracts before merging PRs.

#### Metrics Emission

When `--emit-metrics` is used, the validator emits the following Prometheus metrics:

- `orchestration_records_validated_total{record_type, status}` - Counter of validated records
- `orchestration_record_schema_errors_total{record_type}` - Counter of schema validation errors
- `orchestration_record_linkage_errors_total` - Counter of orphan outcome records
- `orchestration_record_files_gauge{record_type}` - Gauge of current file counts
- `orchestration_record_invalid_json_total{record_type}` - Counter of invalid JSON files

These metrics are available via the omnidirectional metrics server on `/metrics`.

## 🚀 Quick Start

### Prerequisites

```bash
# Install Python dependencies
pip install -r requirements.txt

# Optional: NATS for federation
pip install nats-py

# Optional: psutil for resource monitoring
pip install psutil

# Optional: jsonschema for record validation
pip install jsonschema
```

### Start Infrastructure

```bash
# Start NATS, Prometheus, Grafana
docker-compose -f docker-compose.orchestration.yml up -d

# Verify services
curl http://localhost:8222/healthz  # NATS health
curl http://localhost:9090/-/healthy  # Prometheus health
curl http://localhost:3000/api/health  # Grafana health
```

### Run Orchestration Director

```powershell
# Simple start (60s interval)
.\scripts\windows\start_orchestration_director.ps1

# Custom interval
.\scripts\windows\start_orchestration_director.ps1 -Interval 30

# Background mode
.\scripts\windows\start_orchestration_director.ps1 -Background

# Direct Python invocation
python scripts/guild_orchestration_director.py --interval 60
```

## 📊 Monitoring

### Logs

Orchestration logs are written to:
- **Console**: Real-time output with context gathering and decisions
- **File**: `.opencode/runs/orchestration/orchestration.log`

### Snapshots

Context and decision snapshots are persisted to:
```
.opencode/runs/orchestration/snapshots/
├── snapshot-20260309_143022.json
├── snapshot-20260309_143122.json
└── snapshot-20260309_143222.json
```

Canonical contract records are also persisted locally:

```
.opencode/runs/orchestration/records/
├── decision/
├── outcome/
├── work-packet/
└── roadmap/
```

`outcome/` records are generated by `scripts/guild_idle_scheduler.py` after each autopilot cycle, keyed to slot ownership and task execution result.
When NATS publication is enabled (`--publish-outcome-nats`, default on), the scheduler also publishes those records to `aas.orchestration.records.outcome.v1`.

Schema hardening:

- Director validates `decision`, `work-packet`, and `roadmap` records against Library JSON Schemas before writing/publishing.
- Scheduler validates `outcome` records against `Library/contracts/runtime/outcome_record.v1.schema.json` before NATS publish.
- Invalid outcome records are quarantined under `.opencode/runs/orchestration/records/outcome/invalid/`.

Validate linkage integrity (no orphan outcomes):

`python scripts/validate_orchestration_record_linkage.py --repo-root .`

Each snapshot contains:
- **context**: Complete 7-dimension context
- **decision**: Council decision with reasoning
- **timestamp**: ISO 8601 timestamp

### Grafana Dashboards

Access dashboards at `http://localhost:3000` (default: admin/admin):

- **Orchestration Overview** - Real-time context visualization
- **Agent Council Decisions** - Decision history and confidence
- **Workflow Adaptation** - Profile transitions over time
- **Federation Health** - NATS message flow and contract status

## ⚙️ Configuration

Edit `orchestration_config.yaml` for customization:

```yaml
# Monitoring interval
monitor_interval_sec: 60

# NATS federation
nats:
  url: "nats://localhost:4222"

# Resource thresholds
resource_thresholds:
  idle:
    cpu_max: 10
  light:
    cpu_max: 40
  moderate:
    cpu_max: 70
  heavy:
    cpu_max: 90

# Agent council
agent_council:
  voting_strategy: "majority"
  confidence_threshold: 0.6

# Workflow adaptation
workflow_adaptation:
  enabled: true
  transitions:
    - from: "balanced"
      to: "aggressive"
      conditions:
        - resource_workload: ["idle", "light"]
        - task_priority_pressure: ">0.7"
```

## 🔄 Workflow Adaptation

The director **automatically adapts** workflow profiles based on conditions:

| From | To | Condition |
|------|-----|-----------|
| balanced | aggressive | Resources idle/light + high task pressure + clean repos |
| balanced | conservative | Resources heavy/critical |
| aggressive | balanced | Task pressure drops below 0.4 |
| * (any) | pause | Contract violations OR critical resource load |

### Manual Override

To force a specific workflow:

```bash
# Via NATS command (TODO: implement)
nats pub aas.orchestration.commands '{"command":"set_workflow","workflow":"aggressive"}'
```

## 🤝 Integration with Existing Systems

### Guild Autopilot

The orchestrator **monitors** autopilot workflow heartbeats and **actively executes** profile transitions (with safety gates and cooldown). The guild scheduler/supervisor runtime applies these transitions via slot-aware workflow launchers:

1. Director publishes decision to `aas.orchestration.decisions`
2. Director invokes `start_guild_autopilot_workflow.ps1` for the target slot/workflow
3. Supervisor/runtime executes the selected profile (`conservative|balanced|aggressive|overnight|continuous`)

Current control protections:
- Contract violation gate blocks unsafe transitions
- Transition cooldown prevents oscillation/thrashing
- Dry-run mode allows simulation without runtime mutation

### Policy Orchestrator (UAF)

If `uaf.policy_orchestrator` is available, the director:

1. Routes task metadata through policy engine
2. Respects routing profiles (minimal, standard, deep, exhaustive)
3. Incorporates escalation signals into context

### Prometheus Metrics

The director:

1. Scrapes metrics from `http://localhost:8000/metrics`
2. Parses autopilot cycle counts, task claims, escalations
3. Publishes its own metrics for Grafana visualization

### Linear Integration

When enabled, the director:

1. Syncs task board with Linear issues
2. Updates issue status based on completion
3. Creates issues for blocked roadmap items

## 🧪 Development

### Running Tests

```bash
# Unit tests (TODO: add tests)
pytest tests/test_orchestration_director.py

# Integration tests
pytest tests/integration/test_orchestration_integration.py
```

### Adding New Agents

To add a new council agent:

1. Add agent to `orchestration_config.yaml`:
   ```yaml
   agent_council:
     agents:
       - ResourceAgent
       - TaskAgent
       - ... (existing)
       - MyNewAgent  # <-- Add here
   ```

2. Implement voting logic in `AgentCouncil.deliberate()`:
   ```python
   # MyNewAgent vote
   if <my_condition>:
       votes['MyNewAgent'] = 'aggressive'
       reasoning['MyNewAgent'] = "My reasoning"
   ```

### Adding New Context Dimensions

To add a new context dimension:

1. Define dataclass in `guild_orchestration_director.py`:
   ```python
   @dataclass
   class MyContext:
       my_field: str
       timestamp: datetime = field(default_factory=datetime.now)
   ```

2. Add to `OmniscientContext`:
   ```python
   @dataclass
   class OmniscientContext:
       ...
       my_context: MyContext
   ```

3. Implement gatherer in `ContextGatherer`:
   ```python
   async def gather_my_context(self) -> MyContext:
       ...
       return MyContext(my_field="value")
   ```

4. Add to `gather_omniscient_context()`:
   ```python
   my_ctx, ... = await asyncio.gather(
       self.gather_my_context(),
       ...
   )
   ```

## 📚 Related Documentation

- [AAS Roadmap](../docs/ROADMAP.md) - Phase 5: Autonomy & Evolution
- [Guild Autopilot](./guild_idle_scheduler.py) - Autonomous task execution
- [Policy Orchestrator](../uaf/policy_orchestrator.py) - UAF routing engine
- [Contracts Documentation](../contracts/README.md) - Federation contracts
- [NATS Documentation](https://docs.nats.io/) - Message broker

## 🎯 Roadmap

### Phase 5.1 (Current)
- ✅ Context gathering from 7 dimensions
- ✅ Multi-agent council deliberation
- ✅ NATS federation communication
- ✅ Snapshot persistence
- 🔄 Automatic workflow adaptation
- 🔄 Grafana dashboard provisioning

### Phase 5.2 (Next)
- [ ] Linear integration for roadmap sync
- [ ] Machine learning for decision optimization
- [ ] Cross-repo coordination (trigger builds, PRs, etc.)
- [ ] Anomaly detection and alerting
- [ ] Self-healing workflows

### Phase 5.3 (Future)
- [ ] Swarm intelligence (multi-director coordination)
- [ ] Generative systems (vision-to-code)
- [ ] Behavioral cloning from human decisions
- [ ] Federated learning across instances

## 🙋 FAQ

**Q: Why does this exist when we already have guild_idle_scheduler?**

A: The scheduler is a **worker** that executes tasks. The director is the **orchestrator** that decides *which* workers should run, *when*, and with *what profile*. It's the "brain" that coordinates all AAS components.

**Q: Can I run multiple directors?**

A: Not yet - Phase 5.3 will add swarm coordination for multi-director deployments. For now, run one director per AAS installation.

**Q: How does this relate to the Phase 5 roadmap?**

A: This **is** Phase 5. The roadmap describes "Autonomy & Evolution" - this director is that vision implemented.

**Q: What if NATS is unavailable?**

A: The director continues operating without federation - it just won't publish context or decisions externally. All other functionality remains intact.

**Q: How do I stop runaway workflows?**

A: The director will detect critical resource load or contract violations and issue a `pause` decision automatically. You can also stop the supervisor manually.

## 📝 License

Part of the Aaroneous Automation Suite - see [LICENSE](../LICENSE) for details.

---

**"The culmination of every piece of the AAS Suite working in harmony."**
