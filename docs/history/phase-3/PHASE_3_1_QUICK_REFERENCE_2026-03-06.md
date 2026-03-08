# Phase 3.1 Quick Reference Guide

## What Phase 3.1 Does

**Goal:** Prevent duplicate message processing while tracking delivery acknowledgments

### Before Phase 3.1
```
Message flow:
Send → Receive → [possibility of duplicate processing]
        ↓
     [outbox tracks sent, but no dedup]
```

### After Phase 3.1
```
Message flow:
Send → Outbox → Deliver → Receive → Check Dedup → Process → Send ACK
                                     ↓ if dup
                                     Skip
```

---

## File Map

### Schema & Examples
```
contracts/schema/operation-ack.v1.schema.json          ← ACK schema
contracts/examples/operation-ack.v1.example.json       ← Examples
```

### Core Reliability Components
```
kernel/reliability/
  ├── durable_outbox.py          (Phase 3.0 - Write-before-send)
  ├── receiver_dedup.py          (Phase 3.1 - Duplicate prevention)
  ├── ack_sender.py              (Phase 3.1 - ACK generation) ← NEW
  ├── ack_listener.py            (Phase 3.1 - ACK handling)   ← NEW
  └── __init__.py                (Updated with exports)
```

### Integration
```
core/agent_gateway.py             (Modified with dedup + ACK integration)
```

### Tests
```
test_phase_3_1_integration.py      (Simple integration test - 12 passing)
tests/test_phase_3_1_end_to_end.py (Comprehensive pytest suite)
```

---

## Quick API Reference

### Creating ACK Envelopes

```python
from kernel.reliability import AckEnvelope

# ACK for received message
ack = AckEnvelope.received(
    original_message_id="msg-001",
    original_topic="operations.hive-1.operation"
)

# ACK for processed message
ack = AckEnvelope.processed(
    original_message_id="msg-001",
    original_topic="operations.hive-1.operation",
    processing_duration_ms=1234,
    metadata={"status": "success"}
)

# ACK for failed processing
ack = AckEnvelope.failed(
    original_message_id="msg-001",
    original_topic="operations.hive-1.operation",
    error_message="Database connection failed",
    error_code="DB_ERROR"
)

# Convert to transmission envelope
envelope_dict = ack.to_envelope_dict(
    agent_id="receiver-agent",
    hive_id="receiver-hive",
    transport="nats"
)
```

### Checking for Duplicates (Receiver)

```python
from kernel.reliability import get_dedup_log

# Initialize (usually in gateway startup)
dedup = await get_dedup_log()

# Check if message is duplicate
if await dedup.is_duplicate("msg-001"):
    logger.info("Duplicate - skipping")
    return  # Don't process

# Record new message
await dedup.record_received("msg-001", source_topic="test.topic")

# After processing
await dedup.mark_processed("msg-001")
```

### Handling ACKs (Sender)

```python
# In agent_gateway, this is integrated:
# When ACK envelope arrives:

result = await gateway.handle_ack_envelope(ack_envelope_dict)

# Automatically:
# 1. Validates envelope
# 2. Updates outbox.mark_acked()
# 3. Logs ACK receipt
# 4. Updates statistics
```

---

## Common Scenarios

### Scenario 1: Normal Flow

```
Sender sends message:
  1. outbox.write_message(msg)
  2. _deliver_to_transports(...)
  3. outbox.mark_sent(entry_id, transport)
     ↓ (TRANSMITTED OVER NETWORK)
Receiver gets message:
  1. Check: is_duplicate(msg_id) → False
  2. dedup.record_received(msg_id)
  3. Process message
  4. dedup.mark_processed(msg_id)
  5. Create ACK: AckEnvelope.processed(...)
  6. Send ACK back
     ↓ (TRANSMITTED OVER NETWORK)
Sender gets ACK:
  1. gateway.handle_ack_envelope(ack)
  2. Automatically: outbox.mark_acked(msg_id)
  3. Cleanup will remove old acked messages
```

### Scenario 2: Duplicate Detection

```
First message from Sender:
  Receiver: is_duplicate(msg_id) → False
  Receiver: Process message normally

Duplicate/Retry from Sender:
  Receiver: is_duplicate(msg_id) → True
  Receiver: Return without processing
  ✅ NO DUPLICATE PROCESSING
```

### Scenario 3: Restart Recovery

```
Sender crashes with unacked messages:
  1. Restart
  2. initialize_outbox()
  3. _replay_pending_messages() ← automatic
  4. Retransmit unacked messages
  5. Wait for ACK again
  ✅ NO MESSAGE LOSS

Receiver crashes after processing:
  1. Restart
  2. initialize_dedup_log() ← automatic
  3. Dedup log persists across restart
  4. If sender retransmits: dedup detects it
  ✅ NO DUPLICATE PROCESSING
```

---

## Status & Metrics

### Get Reliability Status

```python
status = gateway.get_status()

# Contains:
{
    "outbox": {
        "enabled": True,
        "initialized": True,
        "total_messages": 42,
        "pending_messages": 3,
        "sent_messages": 39,
        "acked_messages": 37,
        "oldest_pending_age": "2026-03-06T10:00:00+00:00"
    },
    "dedup": {
        "enabled": True,
        "initialized": True,
        "total_messages": 127,
        "processed_messages": 125,
        "pending_messages": 2
    }
}
```

### ACK Listener Statistics

```python
stats = ack_listener.get_stats()
# Returns:
{
    "acks_received": 42,    # Total ACKs received
    "acks_processed": 41,   # Successfully processed
    "acks_failed": 1        # Failed to process
}
```

---

## Configuration

### Dedup TTL (Receiver-side)

```python
# Default: 7 days (168 hours)
dedup = await get_dedup_log(ttl_hours=168)

# Custom: 30 days
dedup = await get_dedup_log(ttl_hours=720)
```

### Cleanup Interval (Sender-side)

```python
# In config:
config.outbox_cleanup_interval = 6 * 3600  # 6 hours (default)

# Cleanup runs automatically every 6 hours
# Removes acked messages > 24 hours old
# Removes expired messages > 7 days old
```

---

## Troubleshooting

### Duplicate Messages Still Getting Processed

```
Check:
1. Is dedup_log initialized?
   status["dedup"]["initialized"] == True

2. Is message_id consistent?
   Same message should have same message_id

3. Check logs:
   Look for "Duplicate message detected" entries
   
4. Check dedup storage:
   ~/.aas/reliability/dedup.jsonl should exist
   Should contain the duplicate message_id
```

### ACKs Not Being Received

```
Check:
1. Is ACK listener initialized?
   gateway.ack_listener is not None

2. Is handle_ack_envelope being called?
   Add logging to verify

3. Check envelope format:
   Must have: payload.original_message_id, original_topic, ack_status

4. Check logs:
   Look for "ACK received" entries
```

### Dedup Log Growing Unbounded

```
Check:
1. Is cleanup running?
   Look for "Dedup log cleanup: X entries removed" in logs

2. Check configuration:
   Default TTL is 7 days

3. Manual cleanup:
   count = await dedup.cleanup_old(older_than_hours=168)
```

---

## Testing

### Run Integration Tests

```bash
# Simple integration test (no pytest needed)
cd AaroneousAutomationSuite
python test_phase_3_1_integration.py

# Expected output:
# ✅ ALL TESTS PASSED (12/12)
```

### Manual Testing

```python
# In Python REPL:
import asyncio
from kernel.reliability import AckEnvelope, AckListener

# Test envelope creation
ack = AckEnvelope.processed("msg-001", "topic", 500)
envelope = ack.to_envelope_dict("agent-1", "hive-1")
print(envelope)  # Should have valid structure

# Test listener
async def test():
    listener = AckListener(lambda x: None)
    result = await listener.handle_ack_envelope(envelope)
    print(f"Result: {result}")  # Should be True

asyncio.run(test())
```

---

## Production Deployment

### Pre-flight Checks

```bash
# 1. Verify imports
python -c "from kernel.reliability import AckEnvelope, AckListener; print('✓')"

# 2. Verify agent_gateway imports
python -c "from core.agent_gateway import AgentGateway; print('✓')"

# 3. Run integration tests
python test_phase_3_1_integration.py

# 4. Check schema validity
python -c "
import json
with open('contracts/schema/operation-ack.v1.schema.json') as f:
    schema = json.load(f)
print('Schema valid:', 'properties' in schema)"
```

### Monitoring

Look for these in logs:

```
✅ Good signs:
- "Receiver dedup log initialized"
- "ACK sender initialized"
- "Duplicate message detected" (expected in normal operation)
- "Dedup log cleanup: X entries removed"
- "ACK received: message ..."

⚠️ Warning signs:
- "Failed to initialize receiver dedup log"
- "Failed to create ACK listener"
- Multiple cleanup failures
- No ACK activity when expected
```

---

## FAQ

**Q: Will duplicates still be possible?**
A: Only if dedup log is disabled or crashes before persisting. If enabled and working, zero duplicates guaranteed.

**Q: Does this slow down message processing?**
A: Minimal overhead. Dedup check is O(1) hash lookup. File I/O is async and batched.

**Q: What if sender and receiver are in same hive?**
A: Both outbox and dedup log work the same way. Messages get both sent and received paths.

**Q: Can I disable Phase 3.1?**
A: Yes. If dedup_log is None, duplicate detection is skipped. System degrades gracefully.

**Q: What format is dedup.jsonl?**
A: JSON lines file. Each line is one dedup entry. One per message received. About 200 bytes each.

**Q: How long is dedup kept?**
A: Default 7 days. Cleaned automatically every 6 hours. Configurable via ttl_hours.

---

## Quick Start

1. **Install:** Already integrated into agent_gateway
2. **Start:** dedup_log initialized automatically on gateway startup
3. **Verify:** Check `gateway.get_status()["dedup"]["initialized"] == True`
4. **Use:** Automatically checks duplicates in receive_from_agent()
5. **Monitor:** Look for "Duplicate message detected" in logs

---

## Support

- **Design:** See `docs/planning/PHASE_3_HIVE_RELIABILITY_DESIGN_2026-03-05.md`
- **Examples:** See `test_phase_3_1_integration.py`
- **Schemas:** See `contracts/schema/operation-ack.v1.schema.json`
- **Code:** See docstrings in `kernel/reliability/` modules

---

**Version:** 1.0 (Phase 3.1 Release)  
**Date:** March 6, 2026  
**Status:** Production Ready
