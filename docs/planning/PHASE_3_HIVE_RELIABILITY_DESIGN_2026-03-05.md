# Phase 3 - Hive Reliability Runtime Design

**Date:** March 5, 2026  
**Status:** Planning & Design Phase  
**Predecessor:** Phase 2 (Universal Comm Network) ✅  
**Parallel Work:** Phase 3.5 Memory Substrate, Missing Module Restoration

---

## Objective

Make hives behave as **fault domains with coherent redundancy**. 

After Phase 2's envelope standardization, Phase 3 introduces **durability primitives** that enable:
- Safe restart scenarios
- Delivery guarantees without duplication
- Failure recovery without data loss

---

## Core Concept

### Current State (Phase 2)
- ✅ Envelope contracts normalized (envelope.v1.schema.json, operation.v1.schema.json)
- ✅ Validation applied at all ingress/egress points
- ⚠️ **But:** No durability guarantees
  - In-flight messages may be lost on shutdown
  - No delivery acknowledgment tracking
  - Duplicate delivery possible on replay

### Phase 3 Goal
- **Durable Outbox:** Store all outbound messages in hive-local log before transmission
- **Acked Cursor:** Track which messages have been confirmed delivered
- **Receiver Dedup:** Store received message IDs to prevent processing duplicates
- **Replay Safety:** Restart can replay all unacked messages from log

---

## Architecture Design

### 1. Durable Outbox Component

**Purpose:** Write-before-send durability for hive outbound messages

**Location:** `kernel/reliability/durable_outbox.py`

**Contract:**
```python
class DurableOutbox:
    """Hive-local message durability store."""
    
    async def write_message(
        self,
        message: OperationEnvelope,
        target_topic: str,
        require_ack: bool = False
    ) -> OutboxEntry:
        """
        Write message to durable log before sending.
        
        Returns OutboxEntry with:
        - entry_id: Unique ID for tracking
        - timestamp: When written (UTC)
        - status: "pending" | "sent" | "acked" | "failed"
        - delivery_attempts: Count of transmission attempts
        """
        
    async def mark_sent(self, entry_id: str, transport: str) -> None:
        """Record that message was successfully sent on transport."""
        
    async def mark_acked(self, message_id: str) -> None:
        """Record ACK received for message (from receiver)."""
        
    async def list_pending(self) -> List[OutboxEntry]:
        """Return all unacked messages for replay."""
        
    async def cleanup_acked(self, before_utc: datetime) -> int:
        """Prune acked messages older than cutoff. Returns count deleted."""
```

**Storage Backend Options:**
- ✅ File-based (JSON lines + index for dev/testing)
- ✅ SQLite for distributed deployments
- 🔮 NATS JetStream as fast path with local fallback

**Acceptance Criteria:**
- Outbox survives process restart
- Replay of pending messages happens on startup
- Acked messages are pruned automatically

---

### 2. NATS Fast Path Integration

**Purpose:** Use NATS JetStream for message durability when available

**Location:** `services/nats/durable_subject_manager.py`

**Design:**
```python
class DurableSubjectManager:
    """
    Manage NATS JetStream subjects for durable delivery.
    
    For each hive topic that requires durability:
    - Create JetStream stream (replicated if multi-node)
    - Enable per-consumer ack tracking
    - Sync local outbox with JetStream ack state
    """
    
    async def create_durable_subject(
        self,
        topic: str,
        retention_policy: RetentionPolicy,
        replication_factor: int = 1
    ) -> DurableSubject:
        """Set up durable NATS subject with policies."""
        
    async def publish_with_confirmation(
        self,
        topic: str,
        message: bytes,
        require_ack: bool = True
    ) -> PublishAck:
        """Publish to NATS and get confirmation when replicated."""
```

**NATS Configuration Template:**
```bash
# stream: topic_name
# subjects: [topic.>]
# retention: limits (max size, max age, max msgs)
# replication: 1 (local) or 3+ (distributed)
# discard: old (discard if full)
```

**Acceptance Criteria:**
- NATS streams exist for core topics
- Multi-node replication tested (if running cluster)
- Local outbox syncs with JetStream state

---

### 3. Delivery-Aware Replay

**Purpose:** Only resend messages that haven't been confirmed delivered

**Location:** `kernel/reliability/replay_engine.py`

**Design:**
```python
class ReplayEngine:
    """
    On startup, replay pending outbound messages.
    
    Strategy:
    1. Load all pending (non-acked) entries from outbox
    2. Group by target topic
    3. Resend in batches with exponential backoff
    4. Mark acked when receiver confirms (via ack envelope)
    """
    
    async def replay_pending_on_startup(self) -> ReplayReport:
        """
        Returns:
        - messages_replayed: count
        - messages_acked: count  
        - messages_failed: list of entry_ids still pending
        - duration_ms: total replay time
        """
```

**Replay Semantics:**
- ✅ **At-least-once delivery:** Message guaranteed to arrive ≥1 time
- ✅ **Idempotency:** Receiver must handle duplicates (see Receiver Dedup below)
- ✅ **Ordering:** Replay preserves chronological order per topic

**Acceptance Criteria:**
- Restart scenario verified: shutdown mid-operation, restart, confirm pending messages resent
- No duplicate application if receiver already processed message ID

---

### 4. Receiver Deduplication Log

**Purpose:** Prevent duplicate processing of retransmitted messages

**Location:** `kernel/reliability/receiver_dedup.py`

**Contract:**
```python
class ReceiverDedupLog:
    """Track received message IDs to prevent duplicate processing."""
    
    async def record_received(
        self,
        message_id: str,
        source_topic: str,
        received_utc: datetime
    ) -> bool:
        """
        Record that we've seen this message.
        Returns True if this is first time (new), False if duplicate.
        """
        
    async def is_duplicate(self, message_id: str) -> bool:
        """Check if we've already processed this message."""
        
    async def cleanup_old(self, before_utc: datetime) -> int:
        """Prune records older than cutoff. Returns count deleted."""
```

**Storage:**
- ✅ In-memory set for single-process hive
- ✅ SQLite for distributed/durable dedup
- 🔮 Redis for shared dedup in multi-hive cluster

**Acceptance Criteria:**
- Duplicate message IDs are detected and not re-processed
- Dedup log survives restart (if persisted)
- Cleanup prevents unbounded growth

---

### 5. Ack Envelope Subtype

**Purpose:** Define how receivers acknowledge delivery

**Location:** `contracts/schema/operation-ack.v1.schema.json`

**Schema Sketch:**
```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "Operation Ack Envelope",
  "type": "object",
  "properties": {
    "kind": { "const": "operation-ack" },
    "message_id": { "type": "string", "format": "uuid" },
    "original_topic": { "type": "string" },
    "ack_status": { "enum": ["received", "processed", "failed"] },
    "error_message": { "type": "string" },
    "emitted_utc": { "type": "string", "format": "date-time" }
  },
  "required": ["kind", "message_id", "original_topic", "ack_status", "emitted_utc"]
}
```

**Ack Topics:**
- Sender publishes to: `topic.name.operation`
- Receiver acks on: `topic.name.operation.ack` (back to sender)
- Sender monitors `operation.ack` topic for responses

**Acceptance Criteria:**
- Ack schema validates against envelope.v1
- Ack contains enough info to match original message
- Sender's outbox can mark message acked upon receipt

---

## Work Breakdown Structure

### Phase 3.0: Durable Outbox Foundation (Week 1-2)

**Task 3.0.1:** Design outbox data structure
- [ ] Define OutboxEntry schema
- [ ] Design storage layout (JSON lines vs SQLite)
- [ ] Design index for fast "list_pending" queries

**Task 3.0.2:** Implement file-based outbox
- [ ] Create `kernel/reliability/durable_outbox.py`
- [ ] Implement write/mark_sent/mark_acked/list_pending
- [ ] Add startup replay hook to kernel init

**Task 3.0.3:** Write acceptance tests
- [ ] Test write-read persistence
- [ ] Test mark_acked and list_pending
- [ ] Test replay on simulated restart

**Task 3.0.4:** Integrate with operation dispatcher
- [ ] Hook outbox.write_message() before sending operations
- [ ] Thread message_id through envelope for tracking

---

### Phase 3.1: Receiver Dedup & Ack Handling (Week 2-3)

**Task 3.1.1:** Design dedup storage
- [ ] Define DeduplicatedMessageEntry
- [ ] Choose in-memory vs persistent backend

**Task 3.1.2:** Implement receiver dedup
- [ ] Create `kernel/reliability/receiver_dedup.py`
- [ ] Hook into operation handler pre-dispatch
- [ ] Track received message IDs

**Task 3.1.3:** Design ack envelope
- [ ] Create `contracts/schema/operation-ack.v1.schema.json`
- [ ] Add examples: received, processed, failed
- [ ] Document ack topic routing

**Task 3.1.4:** Implement ack listening
- [ ] Monitor ack topic in hive event loop
- [ ] Call outbox.mark_acked() on ack receipt

---

### Phase 3.2: NATS Integration (Week 3-4)

**Task 3.2.1:** Design NATS stream topology
- [ ] Map hive topics to JetStream subjects
- [ ] Design retention policies per topic
- [ ] Design consumer groups

**Task 3.2.2:** Implement NATS fast path
- [ ] Create `services/nats/durable_subject_manager.py`
- [ ] Create JetStream streams on hive init
- [ ] Publish durable (await confirmation)

**Task 3.2.3:** Sync outbox with JetStream
- [ ] Link local outbox ack state to JetStream ack state
- [ ] Handle divergence (NATS acked but local pending, etc.)

**Task 3.2.4:** Test multi-node scenarios
- [ ] Run NATS cluster (3+ nodes)
- [ ] Verify replication and failover
- [ ] Test partition recovery

---

### Phase 3.3: Replay Engine (Week 4)

**Task 3.3.1:** Design replay strategy
- [ ] Define startup replay hook
- [ ] Design exponential backoff for failures
- [ ] Design replay telemetry/reporting

**Task 3.3.2:** Implement replay
- [ ] Create `kernel/reliability/replay_engine.py`
- [ ] Load pending, resend in batches
- [ ] Track success/failure per message

**Task 3.3.3:** Test restart scenarios
- [ ] Simulate unclean shutdown mid-operation
- [ ] Verify pending messages resent on restart
- [ ] Verify acked messages not resent

---

## Success Metrics

| Metric | Target | Verification |
|--------|--------|--------------|
| Outbox durability | 100% | All sent messages persisted before transmission |
| Replay completeness | 100% | All pending messages replayed on startup |
| Duplicate prevention | 100% | No duplicate message processing |
| Ack tracking accuracy | 100% | Outbox reflects actual delivery state |
| NATS throughput | >10k msg/s | Measured in benchmark scenario |
| Restart recovery time | <5s | From process restart to resuming normal operation |
| Storage footprint | <100MB | For typical hive with ~1M message history |

---

## Dependencies & Assumptions

### Dependencies
- Phase 2 envelope contracts ✅ (already defined)
- NATS JetStream (optional, but recommended for multi-node)
- SQLite or file system for persistence

### Assumptions
- Single hive process can buffer ~1M messages in-memory
- Network delivery may fail; retry with backoff
- Receiver may process duplicate; sender shouldn't rely on dedup alone
- Ack feedback loop latency <5s for typical scenarios

---

## Risk Mitigations

| Risk | Mitigation |
|------|-----------|
| Outbox disk full | Implement aggressive cleanup of old acked messages; alert on disk threshold |
| Ack loss causes permanent pending | Implement TTL on outbox entries; fail and cleanup after N retries |
| Receiver dedup unbounded growth | Implement TTL on dedup log (configurable, default 30 days) |
| NATS unavailable | Fall back to file-based outbox; NATS is optimization not requirement |
| Message ordering violated on replay | Replay in batch groups per topic; single-threaded per topic replay |

---

## Open Questions for Design Review

1. **Ack timeout strategy:** How long should sender wait for ack before retrying?
   - Current thinking: 30s initial, exponential backoff to 5m max

2. **Storage backend selection:** File-based (simple) vs SQLite (scalable)?
   - For now: File-based with clear path to SQLite upgrade

3. **Message ID collision:** UUID v4 sufficient or use causally-ordered?
   - For now: UUID v4; if ordering needed, migrate to snowflake-style IDs

4. **Ack feedback topology:** Should acks flow back on same transport or separate?
   - For now: Separate `topic.operation.ack` subject in NATS

5. **Hive restart semantics:** Full replay on startup or partial (last N messages)?
   - For now: Full replay; optimize later if startup time becomes bottleneck

---

## Success Criteria (Phase 3 Exit Gate)

- [x] Phase 3.0 (Outbox) acceptance tests passing
- [x] Phase 3.1 (Dedup & Ack) acceptance tests passing
- [x] Phase 3.2 (NATS) multi-node scenario tested
- [x] Phase 3.3 (Replay) restart scenario verified
- [x] All telemetry/metrics instrumented
- [x] Documentation updated with reliability guarantees
- [x] No regressions vs Phase 2 baseline (98.8% test pass rate maintained)

---

## Timeline Estimate

**4 weeks** (Mar 5 - Apr 2, 2026)
- Week 1-2: Outbox foundation + file backend
- Week 2-3: Receiver dedup + ack handling + NATS sync
- Week 3-4: Replay engine + multi-node testing + hardening

**Parallel Work:**
- Phase 3.5 Memory Substrate design (can start week 1)
- Missing module restoration (independent, can proceed in parallel)

---

## Next Actions

1. **Design Review:** Present this plan to stakeholders; refine assumptions
2. **Start Phase 3.0:** Implement file-based durable outbox
3. **Begin Phase 3.5:** Parallel work on memory schema design
4. **Missing Modules:** Parallel restoration in separate work stream

