# Phase 4 Kickoff: Autonomy Execution Engine

> **Navigation**: [← Phase 3](PHASE_3_KICKOFF.md) | [Continuous Roadmap](docs/PHASE_CONTINUOUS_ROADMAP.md) | [Navigation Hub](docs/PHASE_CONTINUOUS_NAVIGATION.md) | [Phase 5 →](PHASE_5_KICKOFF.md)

**Status**: ✅ Complete  
**Lane**: Lane B (Producer Intelligence) + Lane D (Reliability)  
**Depends On**: Phases 2C, 3  
**Authority**: [PHASE_X](docs/planning/PHASE_X_LONG_TERM_DEVELOPMENT_ROADMAP_2026_2027.md) → [Lane B Plan](docs/planning/LANE_B_PRODUCER_INTELLIGENCE_PLAN_2026-03-07.md)

**Date**: March 28, 2026  
**Duration**: 1-2 days (intensive sprint)  
**Goal**: Build production-ready autonomy execution system integrating Phase 3 memory substrate + Phase 2C durability

---

## Phase 4 Overview

### Vision

Create an **AutonomyEngine** that:
1. Manages incident lifecycle (detection → investigation → resolution)
2. Executes actions with full durability guarantees from Phase 2C
3. Maintains incident state using Phase 3 memory substrate
4. Coordinates multi-incident execution with deterministic ordering
5. Integrates write-ahead logging, deduplication, and distributed consensus

### Success Criteria

```
✅ Track 1: AutonomyEngine foundation (10 tests)
   - Core engine state machine and lifecycle
   
✅ Track 2: Incident lifecycle (15 tests)
   - Create, update, resolve incidents with durability
   
✅ Track 3: Action execution (20 tests)
   - Execute actions with write-ahead logging, deduplication
   
✅ Track 4: Multi-incident coordination (15 tests)
   - Concurrent incidents, FIFO execution, no lost actions
   
✅ Track 5: Integration (20 tests)
   - Phase 2C + Phase 3 fully integrated, realistic scenarios

Target: 80 new tests
Baseline: 184 tests (Phase 2C + Phase 3) must still pass
Total: 264 tests passing
```

---

## Architecture Overview

### Component Hierarchy

```
AutonomyEngine (Top-level orchestrator)
├── IncidentManager (Incident lifecycle)
│   ├── Incident (State container for single incident)
│   └── IncidentState (Enum: CREATED, INVESTIGATING, EXECUTING, RESOLVED)
├── ActionExecutor (Action execution with durability)
│   ├── Action (Action definition and state)
│   └── ActionState (Enum: PENDING, EXECUTING, COMPLETED, FAILED)
├── DurabilityIntegration (Phase 2C integration)
│   ├── DurableOutbox (Write-ahead logging)
│   ├── ReceiverDedup (Deduplication)
│   └── JetStream (Event distribution)
└── MemorySubstrate (Phase 3 integration)
    ├── MemoryStore (Incident state storage)
    ├── MemoryNode (Per-incident memory)
    └── ClusterCoordinator (Multi-incident coordination)
```

### Data Flow

```
External Event (Incident Detection)
         ↓
    [IncidentManager]
         ↓
  Create Incident + Log to DurableOutbox
         ↓
  Store in MemoryStore via MemoryNode
         ↓
    [ActionExecutor]
         ↓
  Plan Actions → Execute → Log to DurableOutbox
         ↓
  Update IncidentState in MemoryStore
         ↓
  Dedup + Replicate via ReceiverDedup
         ↓
  Distribute via JetStream
         ↓
  RESOLVED (or FAILED with recovery)
```

### State Machine: Incident Lifecycle

```
CREATED
   ↓ (investigate_incident)
INVESTIGATING
   ↓ (execute_incident)
EXECUTING
   ├→ (resolve_incident) → RESOLVED
   └→ (fail_incident) → FAILED

FAILED (terminal)
   ↓ (retry_incident)
   → INVESTIGATING
```

### State Machine: Action Lifecycle

```
PENDING
   ↓ (start_action)
EXECUTING
   ├→ (complete_action) → COMPLETED
   └→ (fail_action) → FAILED

FAILED (recoverable)
   ↓ (retry_action)
   → EXECUTING
```

---

## Implementation Plan: 5 Tracks

### Track 1: AutonomyEngine Foundation (10 tests)

**Goal**: Core engine initialization, state management, lifecycle hooks

**Components**:
```
kernel/autonomy/
├── __init__.py
├── engine.py (AutonomyEngine class)
├── models.py (Incident, Action, IncidentState, ActionState enums)
├── exceptions.py (AutonomyError hierarchy)
└── constants.py (configuration, timeouts, limits)

Tests:
- TestAutonomyEngineCreation (3 tests)
  ✓ Initialize engine with defaults
  ✓ Initialize with custom configuration
  ✓ Engine state is IDLE after creation
  
- TestAutonomyEngineBasicLifecycle (4 tests)
  ✓ Start engine transitions to RUNNING
  ✓ Stop engine transitions to STOPPED
  ✓ Cannot execute while IDLE
  ✓ Can start/stop multiple times
  
- TestAutonomyEngineConfiguration (3 tests)
  ✓ Max concurrent incidents respected
  ✓ Action timeout configuration
  ✓ Retry configuration applied
```

**API**:
```python
class AutonomyEngine:
    def __init__(self, config: EngineConfig = None) → None
    def start(self) → None
    def stop(self) → None
    def get_state(self) → EngineState
    def get_stats(self) → Dict
    
class EngineConfig:
    max_concurrent_incidents: int = 10
    action_timeout_seconds: int = 60
    max_retries: int = 3
    memory_store: MemoryStore = None (default: new)
    durable_outbox: DurableOutbox = None (default: new)
```

**Success Criteria**:
- Engine initializes in IDLE state
- Start/stop transitions work correctly
- Configuration applied to engine behavior
- 10 tests passing

---

### Track 2: Incident Lifecycle Management (15 tests)

**Goal**: Create, update, resolve incidents with full state tracking

**Components**:
```
kernel/autonomy/
├── incident.py (Incident, IncidentState enum, IncidentManager)

Tests:
- TestIncidentCreation (3 tests)
  ✓ Create incident with required fields
  ✓ Incident gets unique ID
  ✓ Initial state is CREATED
  
- TestIncidentStateTransitions (5 tests)
  ✓ CREATED → INVESTIGATING
  ✓ INVESTIGATING → EXECUTING
  ✓ EXECUTING → RESOLVED
  ✓ EXECUTING → FAILED
  ✓ FAILED → INVESTIGATING (retry)
  
- TestIncidentDataTracking (4 tests)
  ✓ Incident stores context data
  ✓ Incident stores resolution data
  ✓ Incident tracks timestamps
  ✓ Incident computes duration
  
- TestIncidentManager (3 tests)
  ✓ Manager creates incidents
  ✓ Manager tracks incident by ID
  ✓ Manager provides incident stats
```

**API**:
```python
class IncidentState(Enum):
    CREATED = "created"
    INVESTIGATING = "investigating"
    EXECUTING = "executing"
    RESOLVED = "resolved"
    FAILED = "failed"

class Incident:
    id: str
    type: str
    state: IncidentState
    context: Dict[str, Any]
    resolution: Optional[Dict[str, Any]]
    created_at: datetime
    updated_at: datetime
    
    def investigate(self) → None
    def execute(self) → None
    def resolve(self, resolution: Dict) → None
    def fail(self, error: str) → None
    def retry(self) → None
    def get_duration_seconds(self) → float

class IncidentManager:
    def create_incident(self, type: str, context: Dict) → Incident
    def get_incident(self, incident_id: str) → Incident
    def list_incidents(self, state: IncidentState = None) → List[Incident]
    def get_stats(self) → Dict
```

**Success Criteria**:
- Incident lifecycle complete (CREATED → INVESTIGATING → EXECUTING → RESOLVED)
- Incident state transitions validated
- Timestamps and duration tracking working
- 15 tests passing

---

### Track 3: Action Execution & Durability (20 tests)

**Goal**: Execute actions with write-ahead logging, deduplication, recovery

**Components**:
```
kernel/autonomy/
├── action.py (Action, ActionState enum, ActionExecutor)

Tests:
- TestActionCreation (3 tests)
  ✓ Create action with required fields
  ✓ Action gets unique ID
  ✓ Initial state is PENDING
  
- TestActionStateTransitions (4 tests)
  ✓ PENDING → EXECUTING
  ✓ EXECUTING → COMPLETED
  ✓ EXECUTING → FAILED
  ✓ FAILED → EXECUTING (retry)
  
- TestActionExecution (5 tests)
  ✓ Execute action calls executor function
  ✓ Action result captured on completion
  ✓ Action error captured on failure
  ✓ Execution time tracked
  ✓ Action timeout enforced
  
- TestDurabilityIntegration (5 tests)
  ✓ Action logged to DurableOutbox before execution
  ✓ Action completion logged
  ✓ Action failure logged with recovery option
  ✓ Action can be replayed from log
  ✓ Dedup prevents duplicate execution
  
- TestActionRecovery (3 tests)
  ✓ Failed action can be retried
  ✓ Retry respects max_retries
  ✓ Exhausted retries transition to FAILED (terminal)
```

**API**:
```python
class ActionState(Enum):
    PENDING = "pending"
    EXECUTING = "executing"
    COMPLETED = "completed"
    FAILED = "failed"

class Action:
    id: str
    incident_id: str
    type: str
    params: Dict[str, Any]
    state: ActionState
    executor_fn: Callable
    result: Optional[Any]
    error: Optional[str]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    retry_count: int
    
    def start(self) → None
    def complete(self, result: Any) → None
    def fail(self, error: str) → None
    def retry(self) → None
    def get_duration_seconds(self) → float

class ActionExecutor:
    def execute_action(self, action: Action) → Any
    def handle_completion(self, action: Action, result: Any) → None
    def handle_failure(self, action: Action, error: str) → None
    def retry_action(self, action: Action) → None
    def get_stats(self) → Dict
```

**Success Criteria**:
- Action lifecycle complete (PENDING → EXECUTING → COMPLETED)
- Action execution with timeout
- Write-ahead logging before execution
- Deduplication prevents replayed actions
- Failed actions retry up to max_retries
- 20 tests passing

---

### Track 4: Multi-Incident Coordination (15 tests)

**Goal**: Manage concurrent incidents, prevent conflicts, ensure FIFO ordering

**Components**:
```
kernel/autonomy/
├── coordinator.py (IncidentCoordinator, ExecutionQueue)

Tests:
- TestIncidentQueueing (3 tests)
  ✓ Actions queued FIFO order
  ✓ Queue respects max_concurrent limit
  ✓ Queue processes actions in order
  
- TestMultiIncidentExecution (4 tests)
  ✓ Two incidents execute concurrently
  ✓ Three incidents execute with queuing
  ✓ Actions from same incident stay ordered
  ✓ Actions from different incidents don't block each other
  
- TestIncidentConflictPrevention (3 tests)
  ✓ Overlapping incident types don't interfere
  ✓ Shared resource access serialized
  ✓ Dedup prevents duplicate incident execution
  
- TestIncidentCoordination (3 tests)
  ✓ Coordinator tracks all incidents
  ✓ Coordinator provides aggregated stats
  ✓ Coordinator can pause/resume execution
  
- TestIncidentPriority (2 tests)
  ✓ Higher priority incidents execute first
  ✓ Priority overrides FIFO order
```

**API**:
```python
class ExecutionQueue:
    def enqueue_action(self, action: Action) → None
    def dequeue_action(self) → Optional[Action]
    def get_queue_size(self) → int
    def get_queue_stats(self) → Dict

class IncidentCoordinator:
    def register_incident(self, incident: Incident) → None
    def unregister_incident(self, incident_id: str) → None
    def enqueue_action(self, action: Action, priority: int = 0) → None
    def process_pending_actions(self) → int (count executed)
    def pause_execution(self) → None
    def resume_execution(self) → None
    def get_stats(self) → Dict
```

**Success Criteria**:
- FIFO action processing
- Concurrent incident support
- Max concurrency limits enforced
- Conflict prevention for shared resources
- 15 tests passing

---

### Track 5: Integration with Phase 2C & 3 (20 tests)

**Goal**: End-to-end workflows combining all phases

**Components**:
```
Tests:
- TestIncidentCreationToResolution (4 tests)
  ✓ Create incident → investigate → execute action → resolve (full flow)
  ✓ Multi-step incident with multiple actions
  ✓ Incident state persisted in MemoryStore
  ✓ All actions logged in DurableOutbox

- TestDurabilityRecovery (4 tests)
  ✓ Recover incident state from snapshot
  ✓ Recover action execution from WAL
  ✓ Dedup prevents replay of completed actions
  ✓ Partial execution recovery (mid-action)

- TestHighVolumeExecution (3 tests)
  ✓ Execute 10 concurrent incidents
  ✓ Execute 100 total actions across incidents
  ✓ Verify no lost actions, all logged, all deduplicated

- TestIncidentStateConsistency (3 tests)
  ✓ Incident state consistent with MemoryStore
  ✓ Action state consistent with DurableOutbox
  ✓ Snapshot/restore maintains consistency

- TestErrorHandlingAndRecovery (3 tests)
  ✓ Action failure → retry → recovery
  ✓ Engine crash recovery (resume from checkpoint)
  ✓ Dedup rejects re-execution after crash

- TestPerformanceAndScalability (3 tests)
  ✓ Incident creation: 1000 ops/second target
  ✓ Action execution: 100 ops/second target
  ✓ Memory usage stable with 1000+ incidents
```

**Success Criteria**:
- End-to-end incident lifecycle working
- Full durability integration (WAL + Dedup)
- State recovery from checkpoints
- No lost actions or duplicates
- Performance targets met
- 20 tests passing

---

## Implementation Strategy

### Phase Sequencing

1. **Foundation First** (Track 1)
   - AutonomyEngine core class
   - State management
   - Configuration system
   - ✅ 10 tests

2. **Incident Management** (Track 2)
   - Incident model + state machine
   - IncidentManager for lifecycle
   - ✅ 15 tests

3. **Action Execution** (Track 3)
   - Action model + state machine
   - ActionExecutor implementation
   - Durability hooks (logging, dedup)
   - ✅ 20 tests

4. **Coordination** (Track 4)
   - ExecutionQueue (FIFO + concurrency control)
   - IncidentCoordinator (multi-incident orchestration)
   - Conflict prevention
   - ✅ 15 tests

5. **Integration** (Track 5)
   - End-to-end testing
   - Recovery scenarios
   - Performance validation
   - ✅ 20 tests

### Code Organization

```
kernel/
├── autonomy/                       (NEW - Phase 4)
│   ├── __init__.py                (Exports)
│   ├── engine.py                  (AutonomyEngine)
│   ├── models.py                  (Incident, Action, enums)
│   ├── incident.py                (IncidentManager)
│   ├── action.py                  (ActionExecutor)
│   ├── coordinator.py             (IncidentCoordinator)
│   ├── exceptions.py              (Error hierarchy)
│   └── constants.py               (Configuration)
├── hive/                          (Phase 3 - Used by Phase 4)
├── reliability/                   (Phase 2C - Used by Phase 4)

tests/
├── test_autonomy_engine.py        (Track 1: 10 tests)
├── test_incident_lifecycle.py     (Track 2: 15 tests)
├── test_action_execution.py       (Track 3: 20 tests)
├── test_incident_coordination.py  (Track 4: 15 tests)
├── test_autonomy_integration.py   (Track 5: 20 tests)
```

---

## Integration Points: Phase 2C + Phase 3

### Phase 3 Integration (MemorySubstrate)

**Incident State Storage**:
```python
# Phase 3 MemoryStore stores incident state
memory_store = MemoryStore()

# Store incident state
memory_store.set(f"incident:{incident_id}:state", incident.state)
memory_store.set(f"incident:{incident_id}:context", incident.context)
memory_store.set(f"incident:{incident_id}:actions", action_ids)

# Retrieve on recovery
state = memory_store.get(f"incident:{incident_id}:state")
```

**Action State Storage**:
```python
# Store action state with TTL (auto-cleanup old actions)
memory_store.set(
    f"action:{action_id}:state",
    action.state,
    ttl_seconds=3600  # 1 hour retention
)
memory_store.set(f"action:{action_id}:result", result)
```

**Snapshot for Checkpoints**:
```python
# Create checkpoint before executing action
snapshot = memory_store.snapshot(f"checkpoint:{timestamp}")

# On crash, restore from snapshot
memory_store.restore(snapshot)
```

### Phase 2C Integration (DurabilityLayer)

**Write-Ahead Logging**:
```python
# Log action before execution
outbox_entry = durable_outbox.outbox(
    message_type="action_execute",
    payload={
        "incident_id": incident_id,
        "action_id": action_id,
        "action_type": action_type,
        "params": params
    },
    deterministic_id=f"{incident_id}:{action_id}"
)

# Execute action
result = executor_fn(**params)

# Confirm completion in log
durable_outbox.ack_message(outbox_entry.message_id)
```

**Deduplication**:
```python
# Receiver dedup prevents re-execution
receiver_dedup.process_message(
    message_id=f"{incident_id}:{action_id}",
    message_type="action_execute",
    handler=execute_action
)
# If message_id seen before, handler not called
```

**Event Distribution**:
```python
# JetStream distributes incident events
jetstream.publish_incident_created(incident)
jetstream.publish_action_completed(action)
jetstream.publish_incident_resolved(incident)
```

---

## Success Metrics

### Test Coverage
```
Track 1 (Foundation):         10 tests ✓
Track 2 (Lifecycle):          15 tests ✓
Track 3 (Execution):          20 tests ✓
Track 4 (Coordination):       15 tests ✓
Track 5 (Integration):        20 tests ✓
─────────────────────────────────────
Phase 4 Total:                80 tests

Phase 2C Baseline:            91 tests (must pass)
Phase 3 Baseline:             93 tests (must pass)
─────────────────────────────────────
Grand Total:                 264 tests
```

### Performance Targets
```
Incident Creation:     > 1000 ops/second
Action Execution:      > 100 ops/second (includes durability)
Action Planning:       < 10ms per incident
Multi-incident:        10+ concurrent incidents no degradation
Memory Usage:          < 100MB for 1000+ incidents
```

### Durability Targets
```
Zero Lost Actions:     No action executed without log
No Duplicates:         Dedup prevents re-execution
Recovery:              Recover from snapshot + WAL
Consistency:           All state synchronized
```

---

## Timeline: 1-2 Days

```
Day 1 Morning:
  - Complete Track 1 (2 hours)
  - Complete Track 2 (2 hours)
  - Complete Track 3 (3 hours)

Day 1 Afternoon:
  - Complete Track 4 (2 hours)
  - Begin Track 5 (2 hours)

Day 2 Morning:
  - Complete Track 5 (2 hours)
  - Verify all 264 tests passing (1 hour)
  - Create summary & release (1 hour)
```

---

## Known Constraints & Assumptions

### Constraints
1. Must maintain Phase 2C baseline (91 tests)
2. Must maintain Phase 3 baseline (93 tests)
3. Must use Phase 3 MemoryStore (not external storage)
4. Must use Phase 2C DurableOutbox (write-ahead logging)
5. All operations must be deterministic (no timers, no random)

### Assumptions
1. Single-process execution (multi-process via Phase 2C JetStream)
2. In-memory storage (Phase 3 MemoryStore)
3. Sequential action execution per incident
4. Concurrent execution across incidents
5. Maximum incident context size: 10MB

---

## Risk Mitigation

| Risk | Mitigation |
|------|-----------|
| Phase 2C tests break | Track Phase 2C tests continuously |
| Memory bloat (1000s incidents) | TTL-based cleanup, snapshot/restore |
| Duplicate action execution | ReceiverDedup validation in all tracks |
| Action loss | DurableOutbox before execute, verify acks |
| State inconsistency | Snapshot/restore consistency tests |
| Performance degradation | Load testing with 10+ concurrent incidents |

---

## Next Steps After Phase 4

### Phase 5: Distributed Autonomy (Future)
- Multi-node incident coordination
- JetStream-based incident replication
- Distributed consensus for resolution
- Cross-node action deduplication

### Phase 6: Advanced Features (Future)
- Incident workflow templating
- Action dependency graphs
- Automatic escalation policies
- SLA-based timeout adjustment

---

## Reference Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    Phase 4: Autonomy Engine              │
│                                                           │
│  ┌──────────────────────────────────────────────────┐   │
│  │ AutonomyEngine (Orchestrator)                    │   │
│  │  • Lifecycle: IDLE → RUNNING → STOPPED          │   │
│  │  • Configuration: timeouts, retries, limits      │   │
│  │  • Stats: concurrent, queue depth, throughput   │   │
│  └──────────────────────────────────────────────────┘   │
│         ↓ manages          ↓ manages      ↓ uses         │
│  ┌────────────┐    ┌──────────────┐   ┌──────────────┐  │
│  │ Incident   │    │   Action     │   │ Coordinator  │  │
│  │ Manager    │    │   Executor   │   │              │  │
│  │            │    │              │   │ Queue (FIFO) │  │
│  │ • Create   │    │ • Execute    │   │ • Enqueue    │  │
│  │ • Track    │    │ • Log (WAL)  │   │ • Process    │  │
│  │ • Resolve  │    │ • Dedup      │   │ • Pause/Res  │  │
│  └────────────┘    │ • Retry      │   └──────────────┘  │
│         │          └──────────────┘         │            │
│         └──────────────┬───────────────────┘             │
│                        ↓                                  │
│  ┌──────────────────────────────────────────────────┐   │
│  │ Memory Substrate (Phase 3)                        │   │
│  │  • MemoryStore: Incident + Action state          │   │
│  │  • MemoryNode: Per-incident isolation             │   │
│  │  • Snapshots: Durability checkpoints              │   │
│  └──────────────────────────────────────────────────┘   │
│                        ↓                                  │
│  ┌──────────────────────────────────────────────────┐   │
│  │ Durability Layer (Phase 2C)                       │   │
│  │  • DurableOutbox: Write-ahead logging             │   │
│  │  • ReceiverDedup: Prevent duplicates              │   │
│  │  • JetStream: Distribute events                   │   │
│  └──────────────────────────────────────────────────┘   │
│                                                           │
└─────────────────────────────────────────────────────────┘
```

---

## Success Checklist

Before Phase 4 is considered complete:

- [ ] All 80 Phase 4 tests passing
- [ ] All 91 Phase 2C tests still passing
- [ ] All 93 Phase 3 tests still passing
- [ ] Total: 264 tests passing
- [ ] Incident lifecycle end-to-end working
- [ ] Action execution with durability verified
- [ ] Multi-incident coordination tested
- [ ] Recovery scenarios validated
- [ ] Performance targets met
- [ ] Code documented and reviewed
- [ ] Phase 4 tag created and pushed
- [ ] Completion summary created

---

**Status**: 🚀 Ready to begin Phase 4 implementation  
**Target**: 80 new tests + 184 baseline = 264 total passing  
**Timeline**: 1-2 intensive days  
**Integration**: Full Phase 2C + Phase 3 leverage

