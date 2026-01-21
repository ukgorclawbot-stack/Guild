# Top 3 Immediate Plugin Candidates

Based on fit scores, synergy with existing AAS components, and immediate value delivery, these are the recommended next plugins to integrate:

## 1. **Skyvern-AI/skyvern** (Fit Score: 0.71)

**Why Now:**

- **Synergy with Maelstrom**: Web automation + LLM-powered decision making directly enhances game client control
- **Immediate Applicability**: Browser automation capabilities can augment visual recognition and decision-making in wizard101
- **Solves**: Visual automation gaps in current task execution (currently manual or basic CV)
- **Code Maturity**: Production-ready Python codebase, well-maintained
- **Integration Path**: Create `plugins/skyvern_automation/` wrapping browser control services for Maelstrom IPC

**MVP Plugin Scope:**

- Screenshot → LLM analysis → Action synthesis
- Async task queuing for concurrent game automation
- Decision logging for imitation learning feedback loop

**Effort**: Medium (~2-3 weeks)
**Impact**: High - Unlocks intelligent game automation without requiring custom CV models

---

## 2. **Home Assistant/core** (Fit Score: 0.77 - Highest Score)

**Why Now:**

- **Highest Fit Score**: Best alignment with AAS architecture and philosophy
- **Extend Existing Plugin**: Complements `home_server` plugin with production-grade smart home platform
- **Mature Ecosystem**: 10K+ integrations, battle-tested, enterprise adoption
- **Immediate Wins**:
  - Climate control automation
  - Device discovery and state management
  - Event-driven task triggering
  - Multi-room coordination

**MVP Plugin Scope:**

- Wrap Home Assistant REST API as AAS plugin
- Entity discovery and state synchronization
- Service call abstraction layer for AAS commands
- Event bus integration with Hub event system

**Effort**: Low (~1-2 weeks, API wrapping)
**Impact**: Very High - Production-grade smart home platform unlocks new use cases, customer-ready

---

## 3. **Apache Airflow** (Fit Score: 0.75)

**Why Now:**

- **Task Orchestration Evolution**: Guild's task system could migrate to Airflow's DAG-based model
- **Enterprise Production Readiness**: 15K+ GitHub stars, Fortune 500 adoption
- **Scheduling Gap**: Current guild system lacks sophisticated scheduling (cron, conditional, retries)
- **Workflow Visualization**: Built-in DAG UI for observability (vs. current HEALTH_REPORT.md approach)
- **Scaling Path**: Handles 1000s of concurrent tasks; future-proofs AAS

**MVP Plugin Scope:**

- Wrap Airflow REST API for DAG management
- Guild task → Airflow DAG converter
- Integration with Linear issue tracking (already supported by Handoff Manager)
- Dashboard visualization of task workflows

**Effort**: Medium-High (~3-4 weeks, complex domain)
**Impact**: Very High - Unlocks enterprise task orchestration, replaces ad-hoc guild system

---

## Recommended Execution Order

1. **Start with Home Assistant** (2-3 weeks)
   - Lowest risk, fastest iteration
   - Extends existing `home_server` plugin
   - Delivers value immediately (smart home customers)
   - Builds confidence in plugin architecture

2. **Parallelize Skyvern** (2-3 weeks)
   - While Home Assistant integration runs
   - Direct game automation enhancement
   - Validates plugin architecture with async browser control
   - Feeds imitation learning pipeline

3. **Plan Airflow Integration** (3-4 weeks post-1&2)
   - Best approached after successful Home Assistant + Skyvern deployments
   - Allows refinement of plugin patterns first
   - Requires deeper guild system refactoring (good iteration target)

---

## Success Metrics

### Home Assistant Plugin

- ✅ 10+ device types discovered and controllable
- ✅ Event → Hub task triggering working
- ✅ Dashboard accessible from AAS UI

### Skyvern Plugin

- ✅ Screenshot analysis returning JSON action plan
- ✅ 3+ game automation workflows demonstrable
- ✅ Imitation learning pipeline accepting logs

### Airflow Plugin

- ✅ Guild tasks convertible to Airflow DAGs
- ✅ Scheduler UI accessible from AAS
- ✅ Conditional task execution (e.g., retry on failure)

---

## Resource Allocation

| Plugin          | Dev Time | Team Size   | Risk   | ROI        |
| --------------- | -------- | ----------- | ------ | ---------- |
| Home Assistant  | 2-3w     | 1 dev       | Low    | Very High  |
| Skyvern         | 2-3w     | 1 dev + ML  | Medium | High       |
| Airflow         | 3-4w     | 1-2 devs    | Medium | Very High  |

**Total MVP Timeline**: 7-10 weeks (parallelized Home Assistant + Skyvern, then Airflow)
