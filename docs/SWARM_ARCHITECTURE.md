# Swarm Membership Architecture (Phase 5A)

## Overview

The Swarm Membership Coordinator implements **Phase 5A** of the AAS (Aaroneously Autonomous System) protocol architecture. It provides deterministic provider failover coordination and answers the critical question:

> **"Who is primary for capability X right now?"**

This enables the AAS system to operate autonomously without a single point of failure, allowing any node in the swarm to make consistent routing decisions without centralized coordination.

## Architecture

### Core Components

#### 1. SwarmMembershipCoordinator

**File**: `core/swarm_membership_coordinator.py`

The central coordinator that tracks member health and assigns providers deterministically.

**Key Responsibilities**:
- **Liveness Tracking**: Maintains member state via heartbeat updates with TTL
- **Provider Assignment**: Computes deterministic primary/secondary assignments
- **Cache Management**: Caches assignments with epoch tracking for consistency
- **Failover Support**: Automatically removes TTL-expired members and re-assigns

**Key Methods**:
```python
# Process membership heartbeat
process_heartbeat(heartbeat: Dict[str, Any]) -> MemberState

# Get all live providers for a capability (sorted)
get_providers_for_capability(capability_id: str) -> List[MemberState]

# Get or compute assignment for capability
assign_provider(capability_id: str, use_cache: bool = True) -> Optional[ProviderAssignment]

# Remove expired members
clean_expired() -> int

# Get current state
list_members() -> Dict[str, MemberState]
get_stats() -> Dict[str, Any]
```

#### 2. Data Classes

**MemberState**: Tracks a member's health, capabilities, and liveness
- `node_id`: Stable identity across restarts
- `instance_id`: Process/run identity (changes on restart)
- `health_status`: "ok", "degraded", or "down"
- `capabilities`: Set of supported capability IDs
- `weights`: Per-capability preference weights (0-100)
- `last_heartbeat`: Last update timestamp
- `ttl_sec`: Heartbeat validity period

**ProviderRef**: References a provider for assignment
- `hive_id`: Hive/cluster identifier
- `instance_id`: Provider instance
- `component_id`: Component within provider
- `node_id`: Node hosting provider

**ProviderAssignment**: Result of capability assignment
- `capability_id`: Assigned capability
- `epoch`: Epoch counter for ordering
- `primary`: Primary provider (ProviderRef)
- `secondaries`: Secondary providers for failover
- `computed_utc`: Timestamp of computation

### Deterministic Sorting

Provider selection is **entirely deterministic**, ensuring all nodes make the same choice given the same membership state:

```
Sort by (in order):
1. Health status: ok (0) < degraded (1) < down (2)
2. Weight: -weight[capability] (higher weight = lower sort key = comes first)
3. Last seen: -timestamp (more recent = comes first)
4. Provider key: lexicographic (tiebreaker)
```

**Provider Key Format**: `{hive_id}/{instance_id}/{node_id}`

Example:
```
local/instance-1/node-a  <  local/instance-2/node-b
```

### CapabilityRouter Integration

**File**: `core/capability_router.py`

The router now accepts an optional `swarm_coordinator` parameter and checks swarm assignments before falling back to local providers.

**Integration Flow**:

```
invoke(capability, args, provider=None)
  ↓
[Module Registry Check]  ← Check module_registry first
  ↓ (if not found)
[Module Hives Discovery] ← Check module_hives discovery
  ↓ (if not found)
[Plugin Manager Check]   ← Discover and cache plugins
  ↓ (if not found)
[Provider Selection]
  ├─ If provider specified: Use that provider
  └─ If not specified:
     ├─ Consult swarm assignment (if coordinator available)
     └─ Fallback to first provider in list
  ↓
[Execute via runtime or in-process]
```

**Swarm-Aware Selection**:
```python
if not provider:
    # Check swarm assignment first
    swarm_provider = router._get_swarm_provider(capability)
    if swarm_provider:
        # Use swarm-assigned provider if found
        selected = find_provider_by_instance_id(swarm_provider)
    if not selected:
        # Fallback to first provider
        selected = providers[0]
```

## Heartbeat Contract

**Schema**: `contracts/schema/swarm-membership-heartbeat.v1.schema.json`

```json
{
  "schemaName": "SwarmMembershipHeartbeat",
  "schemaVersion": "1.0.0",
  "nodeId": "node-a",
  "instanceId": "dev-01",
  "emittedUtc": "2026-02-06T12:00:00Z",
  "ttlSec": 30,
  "health": {
    "status": "ok",
    "details": "...optional..."
  },
  "capabilities": ["cap1@1.0.0", "cap2@1.0.0"],
  "weights": {
    "cap1@1.0.0": 10,
    "cap2@1.0.0": 5
  },
  "labels": {
    "region": "us-west-2",
    "tier": "premium"
  }
}
```

**Emitter Pattern**:
1. Member generates heartbeat periodically
2. Publishes to NATS subject: `aas.swarm.heartbeat`
3. All coordinators receive and process
4. If TTL expires without new heartbeat, member marked expired

## Assignment Contract

**Schema**: `contracts/schema/swarm-provider-assignment.v1.schema.json`

```json
{
  "schemaName": "SwarmProviderAssignment",
  "schemaVersion": "1.0.0",
  "capabilityId": "cap1@1.0.0",
  "epoch": "epoch-123",
  "primary": {
    "hiveId": "local",
    "instanceId": "instance-1",
    "componentId": "component",
    "nodeId": "node-a"
  },
  "secondaries": [
    {
      "hiveId": "local",
      "instanceId": "instance-2",
      "componentId": "component",
      "nodeId": "node-b"
    }
  ],
  "computedUtc": "2026-02-06T12:00:00Z"
}
```

## Failure Modes and Recovery

### Mode 1: Primary Member Failure

**Scenario**: Primary provider for `cap1` stops sending heartbeats

**Timeline**:
1. Member last seen at T
2. Heartbeat TTL expires at T + ttl_sec
3. clean_expired() removes member
4. Next assign_provider() query:
   - Primary no longer in live members
   - First secondary promoted to primary
   - Assignment re-computed and cached

**Recovery Time**: TTL seconds (default 30s for typical setup)

### Mode 2: Cascading Failover

**Scenario**: Multiple providers fail in sequence

**Behavior**:
- When primary fails: Secondary 1 → Primary
- When Secondary 1 fails: Secondary 2 → Primary
- Continues until at least one provider remains

### Mode 3: Network Partition

**Scenario**: Partition between coordinator and member

**Behavior**:
- Member still sending heartbeats on other side of partition
- Coordinator side sees TTL expiry, removes from live members
- After network heals, member sends heartbeat → re-registers
- No split-brain: Each side operates with its view of members

### Mode 4: Stale Cache

**Scenario**: Assignment cache doesn't reflect latest membership

**Prevention**:
- Cache invalidated on every heartbeat update
- Assignments include epoch for freshness tracking
- Manual cache.clear() forces recomputation

## Usage Examples

### Basic Setup

```python
from core.swarm_membership_coordinator import SwarmMembershipCoordinator
from core.capability_router import CapabilityRouter
from datetime import datetime, timezone

# Create coordinator
coordinator = SwarmMembershipCoordinator(
    node_id="node-a",
    instance_id="instance-1"  # Optional; auto-generated if not provided
)

# Inject into router
router = CapabilityRouter(hub, swarm_coordinator=coordinator)

# Members send heartbeats
heartbeat = {
    "nodeId": "node-a",
    "instanceId": "dev-01",
    "emittedUtc": datetime.now(timezone.utc).isoformat(),
    "ttlSec": 30,
    "health": {"status": "ok"},
    "capabilities": ["auth@1.0.0", "storage@1.0.0"],
    "weights": {"auth@1.0.0": 10}  # Prefer this provider for auth
}
coordinator.process_heartbeat(heartbeat)

# Get assignment
assignment = coordinator.assign_provider("auth@1.0.0")
print(f"Primary: {assignment.primary.instance_id}")
print(f"Secondaries: {[s.instance_id for s in assignment.secondaries]}")
```

### Periodic Cleanup

```python
# Run periodically (e.g., every 10 seconds)
removed_count = coordinator.clean_expired()
if removed_count > 0:
    logger.info(f"Cleaned up {removed_count} expired members")

# Check health
stats = coordinator.get_stats()
print(f"Live members: {stats['live_members']}")
print(f"Assignments cached: {stats['cached_assignments']}")
```

### Router Usage

```python
# Router automatically consults swarm for provider selection
result = await router.invoke("auth@1.0.0", args={"user_id": "123"})

# Or, explicitly specify a provider (bypasses swarm)
result = await router.invoke(
    "auth@1.0.0",
    args={"user_id": "123"},
    provider="dev-02"  # Use specific instance
)
```

### Monitoring

```python
members = coordinator.list_members()
for node_id, member in members.items():
    print(f"{node_id}:")
    print(f"  Instance: {member.instance_id}")
    print(f"  Health: {member.health_status.value}")
    print(f"  Capabilities: {member.capabilities}")
    print(f"  Is live: {member.is_live(datetime.now(timezone.utc))}")
```

## Integration with Federation

The SwarmMembershipCoordinator is designed to work across the AAS federation:

- **Guild**: Local cluster coordination
- **Library**: Capability discovery + swarm assignments
- **Maelstrom**: Mesh network transport (NATS)
- **Workbench**: Dashboard visibility into swarm state
- **Merlin**: Policy engine for weight/health decisions
- **MyFortress**: Security context for heartbeat validation

### Heartbeat Flow

```
Guild Node A → NATS pub (aas.swarm.heartbeat)
              ↓
[Guild, Library, Maelstrom, Workbench, Merlin, MyFortress]
              ↓
All coordinators process and update member state
              ↓
CapabilityRouter uses assignments for provider selection
```

## Testing

The implementation includes 15 comprehensive tests:

```bash
python -m pytest tests/test_phase5_swarm_membership.py -v
```

**Test Coverage**:
- ✅ Initialization and heartbeat processing
- ✅ TTL expiry and member cleanup
- ✅ Deterministic assignment consistency
- ✅ Health-based sorting
- ✅ Failover scenarios
- ✅ Multi-capability coordination
- ✅ Cache invalidation
- ✅ Contract roundtrip conversion
- ✅ Statistics reporting
- ✅ Concurrent assignment handling
- ✅ Weight-based selection

## Performance Characteristics

- **Heartbeat Processing**: O(1) per member update
- **Provider Selection**: O(n log n) per assignment (n = providers for capability)
- **TTL Cleanup**: O(m) where m = all members
- **Memory**: O(n * m) where n = members, m = avg capabilities per member

**Typical Numbers**:
- 10-20 nodes (members)
- 50-100 capabilities per system
- ~1KB per member state
- ~100 bytes per assignment cache entry

## Next Steps (Phase 5B-C)

1. **Phase 5B: Go/No-Go Validation**
   - Run orchestration director with telemetry collection
   - Validate KPI gates (routing efficacy, claim rate, autopilot success)
   - Document evidence of readiness

2. **Phase 5C: Windows Scheduled Task Registration**
   - Register Orchestration Director for autonomous operation
   - Register heartbeat emission for swarm members
   - Enable 24/7 autonomous operation

3. **Phase 4: Mesh Directory** (after Phase 5A complete)
   - Implement capability advertisement discovery
   - Support provider lookup by capability_id
   - Integrate with swarm for federation-wide directory

## References

- **Coordinator**: `core/swarm_membership_coordinator.py` (623 lines)
- **Tests**: `tests/test_phase5_swarm_membership.py` (512 lines)
- **Heartbeat Schema**: `contracts/schema/swarm-membership-heartbeat.v1.schema.json`
- **Assignment Schema**: `contracts/schema/swarm-provider-assignment.v1.schema.json`
- **Router Integration**: `core/capability_router.py` (lines 90-130 for swarm hooks)

## Governance

- **Version**: v1.0.0 (Phase 5A complete)
- **Status**: Production-ready (all tests passing)
- **Contracts**: Fully compliant with federation schemas
- **Dependencies**: Python 3.10+, loguru, pydantic (implicit)

---

**Last Updated**: 2026-03-27
**Implemented by**: OpenCode Agent
**Status**: Phase 5A Complete, Ready for Phase 5B Validation
