# Phase 2C: Persistence & Stabilization - Kickoff Document

> **Navigation**: [← Continuous Roadmap](docs/PHASE_CONTINUOUS_ROADMAP.md) | [Navigation Hub](docs/PHASE_CONTINUOUS_NAVIGATION.md) | [Phase 3 →](PHASE_3_KICKOFF.md)

**Date**: 2026-03-28  
**Status**: ✅ Complete  
**Duration**: 2-3 weeks  
**Target**: 75+ new tests | Production-ready persistence layer  
**Lane**: Lane D (Reliability Flywheel)  
**Authority**: [PHASE_X](docs/planning/PHASE_X_LONG_TERM_DEVELOPMENT_ROADMAP_2026_2027.md) → [Omni-map](docs/planning/OMNIDIRECTIONAL_VECTORED_BRANCHING_ROADMAP_UNIFIED_INDEX_2026.md)

---

## Phase 2C Objective

Bridge from Phase 2B's **incident detection** to Phase 3's **distributed durability**.

Phase 2C implements the critical missing piece: **guaranteed message delivery** and **exactly-once semantics** through:
1. Durable outbox (write-ahead logging for safe restarts)
2. Receiver deduplication (prevent duplicate processing)
3. NATS JetStream integration (persistent message broker)

---

## Strategic Context

```
PHASE 2B (COMPLETE)
Anomaly Detection → Pattern Extraction → Remediation Planning
└─ 161 tests, in-memory event processing

PHASE 2C (THIS PHASE)
Add durability layer for safe distributed operation
└─ Durable outbox, dedup log, JetStream integration
└─ 75+ tests, file-based + broker persistence

PHASE 3 (NEXT)
Hive reliability runtime + memory substrate
└─ Full distributed system with restart safety
```

---

## Phase 2C Architecture

```
┌────────────────────────────────────────────────────┐
│         PHASE 2C DURABILITY LAYER                  │
├────────────────────────────────────────────────────┤
│                                                    │
│  APPLICATION LAYER (Phase 2B)                     │
│  ├─ Anomaly Detector                             │
│  ├─ Event Correlator                             │
│  ├─ Pattern Synthesizer                          │
│  ├─ Remediation Handler                          │
│  └─ Action Executor                              │
│        ↓ (produces events)                        │
│                                                    │
│  DURABILITY LAYER (Phase 2C - THIS)              │
│  ├─ Durable Outbox (write-ahead log)             │
│  │  ├─ File-based persistence                    │
│  │  ├─ Startup replay                            │
│  │  └─ Cleanup after delivery                    │
│  │       ↓ (ensures messages survive restart)   │
│  │                                               │
│  ├─ Receiver Dedup Log                           │
│  │  ├─ In-memory cache                           │
│  │  ├─ Duplicate detection                       │
│  │  └─ TTL-based cleanup                         │
│  │       ↓ (prevents duplicate processing)      │
│  │                                               │
│  ├─ JetStream Manager                            │
│  │  ├─ Stream creation                           │
│  │  ├─ Publish with confirmation                 │
│  │  └─ Cluster failover support                  │
│  │       ↓ (ensures delivery across cluster)    │
│  │                                               │
│  └─ Replay Engine                                │
│     ├─ Recover unacked messages                 │
│     ├─ Resume failed operations                 │
│     └─ Maintain causal ordering                 │
│                                                    │
│  PERSISTENCE BACKENDS                             │
│  ├─ File System (outbox, dedup)                 │
│  └─ NATS JetStream (distributed broker)         │
│                                                    │
└────────────────────────────────────────────────────┘
```

---

## Three Tracks

### **Track 1: Durable Outbox** (25 tests)
**Objective**: Write-ahead logging for safe restarts

**Components**:
- `DurableOutbox`: File-based message queue
  - `write_message()`: Store message before processing
  - `mark_sent()`: Update after sending
  - `mark_acked()`: Update after confirmation
  - `list_pending()`: Query unsent/unacked messages
  - `cleanup_acked()`: Remove delivered messages
  - Startup replay: Re-send pending messages on restart

**Data Structures**:
- `OutboxEntry`: Message metadata (id, state, timestamp, payload)
- File format: JSON lines (one entry per line, immutable)
- Cleanup: Remove lines after acknowledgment

**Test Coverage** (25 tests):
- Entry creation and serialization
- Write/read persistence
- State transitions (pending → sent → acked)
- Replay on startup
- Cleanup after delivery
- Concurrent access safety
- File rotation/archival
- Recovery scenarios

**Exit Criteria**:
- ✅ All 25 tests passing
- ✅ Restart scenario works (stop → replay → continue)
- ✅ No messages lost on power failure
- ✅ No duplicates replayed incorrectly

---

### **Track 2: Receiver Deduplication** (25 tests)
**Objective**: Prevent duplicate message processing

**Components**:
- `ReceiverDedupLog`: In-memory deduplication cache
  - `record_received()`: Store message ID + timestamp
  - `is_duplicate()`: Check if already received
  - `get_stats()`: Query dedup cache statistics
  - TTL-based cleanup: Auto-remove old entries (configurable, default 24 hours)

- `DedupEntry`: Record metadata (message_id, received_at, operation_type)

- `Operation-Ack` envelope: Acknowledgment message format
  - Sender ID, operation ID, ack timestamp
  - Sent back to originating service

**Integration Points**:
- Event dispatcher checks dedup log before processing
- ACK listener receives acknowledgments from downstream
- Marks messages as delivered in outbox

**Test Coverage** (25 tests):
- Entry creation and tracking
- Duplicate detection
- TTL-based expiration
- Cache statistics
- Concurrent deduplication
- Stats reporting
- Cleanup operations
- Integration with dedup log

**Exit Criteria**:
- ✅ All 25 tests passing
- ✅ Duplicate detection verified
- ✅ No false positives (legitimate retries detected)
- ✅ TTL cleanup working

---

### **Track 3: NATS JetStream Integration** (25 tests)
**Objective**: Distributed durable messaging with cluster failover

**Components**:
- `JetStreamManager`: NATS stream management
  - `create_stream()`: Create stream with retention policy
  - `publish_with_confirmation()`: Publish and wait for replication
  - `subscribe_durable()`: Create durable consumer
  - `get_consumer_info()`: Query delivery status
  - Cluster awareness: Support multi-node NATS cluster

- `JetStreamConfig`: Configuration schema
  - Stream name, subjects, retention policy
  - Replication factor (usually 3 for HA)
  - Max age (how long to keep messages)
  - Max bytes (storage limit)

**Key Features**:
- Replication across cluster nodes
- Automatic failover on node loss
- ACK tracking at broker level
- Consumer groups for load distribution

**Test Coverage** (25 tests):
- Stream creation with various configs
- Message publish and confirmation
- Durable subscribers
- Consumer info queries
- Cluster scenarios (node up/down)
- Failover behavior
- Replication verification
- Message ordering preservation
- Consumer group load balancing

**Exit Criteria**:
- ✅ All 25 tests passing
- ✅ Single-node stream works
- ✅ Cluster failover works (1+ node failures recover)
- ✅ Message ordering preserved
- ✅ No message loss under cluster churn

---

## Integration with Phase 2B

### Data Flow

```
Metric Event
    ↓
[Phase 2B: Anomaly Detection]
    ↓
AnomalyEvent
    ↓
[Phase 2B: Correlator]
    ↓
IncidentGroup
    ↓
[Phase 2B: Synthesizer]
    ↓
RemediationPattern
    ↓
[Phase 2B: Remediation]
    ├─→ [PHASE 2C: Durable Outbox] ◄─ 1. Write before sending
    │   │
    │   └─→ [PHASE 2C: JetStream Manager] ◄─ 2. Send to cluster
    │
    ├─ [PHASE 2C: Receiver Dedup] ◄─ 3. Check on receive
    │   │
    │   └─→ Process or Ignore
    │
    └─→ Execute Action
        │
        └─→ [PHASE 2C: Mark Acked] ◄─ 4. Update after success
```

### Backward Compatibility

✅ Phase 2B code unchanged  
✅ No breaking changes to APIs  
✅ Durability layer transparent to application code  
✅ Can disable persistence for testing (in-memory mode)

---

## Test Strategy

### Total Tests: 75+

| Track | Tests | Focus |
|-------|-------|-------|
| 1 (Outbox) | 25 | Persistence, replay, cleanup |
| 2 (Dedup) | 25 | Detection, expiration, integration |
| 3 (JetStream) | 25 | Cluster, failover, ordering |
| **Integration** | **10+** | End-to-end scenarios |

### Test Scenarios

**Track 1 - Durable Outbox**:
- Happy path: write → send → ack → cleanup
- Crash before send: restart → replay → send
- Crash after send: restart → no duplicate (already marked sent)
- Crash before ack: restart → retry acknowledgment
- File rotation: large message counts
- Concurrent writes (thread safety)

**Track 2 - Dedup**:
- First receipt: not duplicate
- Immediate duplicate: detected
- TTL expiration: cleaned up automatically
- False positive prevention: retry after TTL = not duplicate
- Stats accuracy: counts match

**Track 3 - JetStream**:
- Single node: publish → subscribe → ack
- Cluster (3 nodes): publish waits for replication
- Node failure: cluster continues, message persists
- Consumer groups: load balanced across subscribers
- Ordering: messages received in publish order
- Durable consumers: resume from last acked offset

**Integration**:
- Full chain: Anomaly → Pattern → Remediation → Durable → JetStream
- Restart scenario: Kill process, restart, verify all phases replay correctly
- Cluster failover: Kill one node, verify cluster continues, messages delivered
- Load: 1000s of messages, verify no loss or duplicates

---

## Implementation Plan

### Week 1: Track 1 (Durable Outbox)
**Days 1-3**: Implementation
- `kernel/reliability/durable_outbox.py` (400 lines)
- OutboxEntry schema
- File-based persistence

**Days 4-5**: Testing
- `tests/test_durable_outbox_persistence.py` (25 tests)
- Verify all scenarios pass
- Integration with startup hooks

### Week 2: Track 2 (Dedup) + Start Track 3
**Days 1-2**: Track 2 implementation
- `kernel/reliability/receiver_dedup.py` (300 lines)
- TTL-based cleanup
- Dedup log tracking

**Days 3-4**: Track 2 testing
- `tests/test_receiver_dedup.py` (25 tests)
- Integration with dispatcher

**Days 5+**: Track 3 start
- `services/nats/jetstream_manager.py` (400 lines)
- Stream management basics

### Week 3: Track 3 + Integration
**Days 1-2**: Track 3 implementation continued
- Cluster support
- Failover scenarios

**Days 3-4**: Track 3 testing
- `tests/test_jetstream_integration.py` (25 tests)
- Cluster failover tests

**Days 5+**: Integration tests
- `tests/test_durability_integration.py` (10+ tests)
- End-to-end scenarios

---

## Authority & Governance

**Phase Scope**: Bridge Phase 2B → Phase 3  
**Authority**: `PHASE_3_EXECUTIVE_PLAN_2026-03-05.md` (Tasks 3.0 - 3.3)  
**Contracts**: No new contracts; extends Phase 2B envelope format  
**Merlin Integration**: Patterns now durable and cluster-safe  

---

## Success Criteria

### Acceptance Tests (MUST PASS)

**Outbox**:
```bash
pytest tests/test_durable_outbox_persistence.py -v
# Expected: 25 tests pass
```

**Dedup**:
```bash
pytest tests/test_receiver_dedup.py -v
# Expected: 25 tests pass
```

**JetStream**:
```bash
pytest tests/test_jetstream_integration.py -v
# Expected: 25 tests pass
```

**Integration**:
```bash
pytest tests/test_durability_integration.py -v
# Expected: 10+ tests pass
```

### Manual Verification (MUST VERIFY)

```bash
# 1. Restart scenario
python -m services.kernel &
# ... wait for startup ...
# Kill process: Ctrl+C
# Restart: python -m services.kernel
# Verify: All pending messages replayed correctly

# 2. Cluster scenario (requires 3-node NATS)
# Verify: Message persisted on all 3 nodes
# Kill node 1: journalctl -f (or docker logs)
# Verify: Subscribers still receive messages
# Verify: Replication continues on remaining 2 nodes
# Restart node 1: Auto-replicates missed messages

# 3. Dedup scenario
# Send same message ID twice
# Verify: Processed once
# Check dedup log: Entry exists
# Wait 24 hours (or TTL): Dedup entry cleaned up
# Send again: Processes as new message
```

---

## Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|-----------|
| File I/O bottleneck | Latency increase | Batch writes, async I/O |
| NATS unavailable | No cluster messaging | Fall back to file-only, queue for later |
| Dedup cache memory | OOM on high traffic | TTL cleanup, bounded cache size |
| Startup replay slow | Long boot time | Parallel replay, bulk operations |
| Message ordering violated | Application bugs | Order-preserving queues, causal tracking |

---

## Files to Create/Modify

### New Files (Phase 2C)
```
kernel/
  reliability/
    ├─ __init__.py
    ├─ durable_outbox.py (400 lines)
    ├─ receiver_dedup.py (300 lines)
    └─ schemas/
       └─ outbox_entry.v1.schema.json

services/
  nats/
    ├─ __init__.py
    ├─ jetstream_manager.py (400 lines)
    ├─ jetstream_config.v1.schema.json
    └─ jetstream_client.py (200 lines)

tests/
  ├─ test_durable_outbox_persistence.py (400 lines, 25 tests)
  ├─ test_receiver_dedup.py (400 lines, 25 tests)
  ├─ test_jetstream_integration.py (500 lines, 25 tests)
  └─ test_durability_integration.py (400 lines, 10+ tests)
```

### Modified Files
```
kernel/
  ├─ __init__.py (add reliability import)
  └─ startup.py (add replay hook)

services/
  ├─ event_dispatcher.py (check dedup log)
  └─ hive_event_loop.py (handle acks)

core/events/
  └─ __init__.py (export durability components)
```

---

## Estimated Effort

| Component | LOC | Days | Tests |
|-----------|-----|------|-------|
| Durable Outbox | 400 | 3 | 25 |
| Receiver Dedup | 300 | 2 | 25 |
| JetStream Manager | 600 | 3 | 25 |
| Schemas/Config | 200 | 1 | — |
| Integration Tests | 300 | 2 | 10+ |
| **TOTAL** | **1,800** | **11 days** | **85+ tests** |

---

## Next Steps After Phase 2C

✅ All durability components in place  
✅ Safe restart guaranteed  
✅ No message loss under failures  
✅ No duplicate processing  
✅ Ready for Phase 3: Hive Reliability Runtime  

Phase 3 will add:
- Memory substrate (semantic storage)
- Replay engine (full state recovery)
- Distributed consensus (multi-node coordination)

---

## Branch Strategy

**Current**: `main` (Phase 2B complete)  
**Phase 2C**: Create `feature/phase2c-durability` branch  
**Merge**: Back to `main` after all tests pass  
**Release**: Tag `v2c-durability-complete` before Phase 3  

---

*Phase 2C Kickoff - 2026-03-28 — Ready to execute*
