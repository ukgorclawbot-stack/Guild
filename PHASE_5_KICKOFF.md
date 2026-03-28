# Phase 5 Kickoff: Distributed Autonomy with JetStream

> **Navigation**: [← Phase 4](PHASE_4_KICKOFF.md) | [Continuous Roadmap](docs/PHASE_CONTINUOUS_ROADMAP.md) | [Navigation Hub](docs/PHASE_CONTINUOUS_NAVIGATION.md) | [Phase 6 →](PHASE_6_KICKOFF.md)

**Status**: ✅ Complete  
**Lane**: Lane C (Runtime & Orchestration) + Lane D (Reliability)  
**Depends On**: Phases 2C, 3, 4  
**Authority**: [PHASE_X](docs/planning/PHASE_X_LONG_TERM_DEVELOPMENT_ROADMAP_2026_2027.md) → [Lane C Plan](docs/planning/LANE_C_RUNTIME_CONVERGENCE_PLAN_2026-03-07.md)

**Date**: March 28, 2026  
**Duration**: 1-2 days (intensive sprint)  
**Goal**: Build distributed multi-node autonomy system with JetStream-based coordination

---

## Phase 5 Overview

### Vision

Extend Phase 4's single-node AutonomyEngine into a **distributed multi-node autonomy platform** where:
1. Nodes discover and form clusters dynamically
2. JetStream enables leader election and incident distribution
3. Incidents delegate across nodes without losing durability
4. Cross-cluster deduplication prevents duplicates across network
5. Consensus-based resolution coordinates multi-node action

### Success Criteria

```
✅ Track 1: Node discovery & cluster formation (12 tests)
   - Dynamic node registration, heartbeat detection
   
✅ Track 2: JetStream-based leader election (15 tests)
   - NATS JetStream KV store for consensus
   
✅ Track 3: Distributed incident delegation (18 tests)
   - Route incidents to nodes, no loss on network failure
   
✅ Track 4: Cross-cluster deduplication (15 tests)
   - Prevent duplicate execution across cluster
   
✅ Track 5: Distributed integration & recovery (20 tests)
   - End-to-end multi-node workflows, crash recovery

Target: 80 new tests
Baseline: 286 tests (Phase 2C + Phase 3 + Phase 4) must still pass
Total: 366 tests passing
```

---

## Architecture Overview

### Multi-Node Architecture

```
┌─────────────────────────────────────────────────┐
│          Distributed Autonomy Cluster            │
│                                                   │
│  ┌────────────┐  ┌────────────┐  ┌────────────┐ │
│  │  Node 1    │  │  Node 2    │  │  Node 3    │ │
│  │ (LEADER)   │  │ (FOLLOWER) │  │ (FOLLOWER) │ │
│  │            │  │            │  │            │ │
│  │ ┌────────┐ │  │ ┌────────┐ │  │ ┌────────┐ │ │
│  │ │ Engine │ │  │ │ Engine │ │  │ │ Engine │ │ │
│  │ │ Manager│ │  │ │ Manager│ │  │ │ Manager│ │ │
│  │ └────────┘ │  │ └────────┘ │  │ └────────┘ │ │
│  │            │  │            │  │            │ │
│  │ ┌────────┐ │  │ ┌────────┐ │  │ ┌────────┐ │ │
│  │ │ Coord  │ │  │ │ Coord  │ │  │ │ Coord  │ │ │
│  │ └────────┘ │  │ └────────┘ │  │ └────────┘ │ │
│  └────────────┘  └────────────┘  └────────────┘ │
│         ↓              ↓              ↓          │
│  ┌──────────────────────────────────────────┐   │
│  │    JetStream Cluster Coordination        │   │
│  │  • Leader election KV store              │   │
│  │  • Incident distribution topic           │   │
│  │  • Dedup consumer group                  │   │
│  └──────────────────────────────────────────┘   │
│                                                   │
│  ┌──────────────────────────────────────────┐   │
│  │  NATS JetStream Infrastructure           │   │
│  │  • High availability key-value store      │   │
│  │  • Message ordering and persistence       │   │
│  │  • Consumer group for distributed work   │   │
│  └──────────────────────────────────────────┘   │
│                                                   │
└─────────────────────────────────────────────────┘
```

### Component Hierarchy

```
DistributedAutonomyNode (Top-level wrapper)
├── LocalAutonomyEngine (from Phase 4)
├── ClusterMembership (Node discovery & health)
│   ├── NodeRegistry: Node registration
│   ├── HeartbeatMonitor: Liveness detection
│   └── ClusterClient: NATS connectivity
├── LeaderElection (JetStream-based)
│   ├── LeaderCandidate: Candidate state
│   └── LeaderElectionService: Election orchestration
├── IncidentDistributor (Incident routing)
│   ├── DistributionPolicy: Routing strategy
│   └── IncidentRouter: Route incidents
├── ClusterDeduplicator (Cross-cluster dedup)
│   └── DistributedDedup: Cluster-wide dedup
└── DistributedCoordinator (Multi-node coordination)
    ├── GlobalIncidentTracker: Cluster-wide incident state
    └── ConsensusResolver: Multi-node resolution
```

---

## Implementation Plan: 5 Tracks

### Track 1: Node Discovery & Cluster Formation (12 tests)

**Goal**: Dynamic node registration, heartbeat, cluster topology

**Components**:
```
kernel/distributed/
├── __init__.py
├── cluster.py (ClusterMembership, NodeRegistry)
├── health.py (HeartbeatMonitor, HealthChecker)
├── node_config.py (NodeConfiguration)
└── discovery.py (ServiceDiscovery)

Tests:
- TestNodeRegistration (3 tests)
  ✓ Node registers itself
  ✓ Node gets unique cluster ID
  ✓ Multiple nodes form cluster
  
- TestHeartbeat (3 tests)
  ✓ Heartbeat detection
  ✓ Node marked down on timeout
  ✓ Node rejoins after restart
  
- TestClusterMembership (3 tests)
  ✓ Get all cluster members
  ✓ Detect member joins
  ✓ Detect member leaves
  
- TestClusterStats (3 tests)
  ✓ Cluster size tracking
  ✓ Health status stats
  ✓ Cluster topology
```

**API**:
```python
class ClusterMembership:
    def register_node(self, node_id: str, node_info: Dict) → None
    def heartbeat(self, node_id: str) → None
    def get_cluster_nodes(self) → List[str]
    def is_node_healthy(self, node_id: str) → bool
    def get_stats(self) → Dict

class NodeRegistry:
    def register(self, node_id: str, address: str, port: int) → None
    def get_node(self, node_id: str) → NodeInfo
    def list_nodes(self) → List[NodeInfo]
    def unregister(self, node_id: str) → None
```

**Success Criteria**:
- Nodes can join/leave cluster
- Heartbeat detection working
- Cluster topology tracked
- 12 tests passing

---

### Track 2: JetStream-Based Leader Election (15 tests)

**Goal**: NATS JetStream KV store for distributed leader election

**Components**:
```
kernel/distributed/
├── leader_election.py (LeaderElection, LeaderCandidate)
├── jetstream_integration.py (JetStreamClient)

Tests:
- TestLeaderElection (5 tests)
  ✓ Single node becomes leader
  ✓ Multiple nodes elect single leader
  ✓ Leader change on failure
  ✓ Follower knows current leader
  ✓ Election metadata stored
  
- TestLeaderElectionStorage (3 tests)
  ✓ Leader election state in KV
  ✓ Recover leader from KV
  ✓ Lease-based leadership
  
- TestFollowerTransitions (4 tests)
  ✓ Follower → Leader
  ✓ Leader → Follower
  ✓ Follower → Follower
  ✓ Know current leader
  
- TestLeaderHeartbeat (3 tests)
  ✓ Leader renews lease
  ✓ Lease expiry → new election
  ✓ Follower detects failure
```

**API**:
```python
class LeaderElection:
    def start_election(self) → bool  # Returns True if became leader
    def is_leader(self) → bool
    def get_current_leader(self) → Optional[str]
    def renew_lease(self) → None
    def step_down(self) → None
    def get_election_stats(self) → Dict

class JetStreamClient:
    def put_kv(self, key: str, value: bytes) → None
    def get_kv(self, key: str) → Optional[bytes]
    def watch_kv(self, key: str, callback: Callable) → None
    def publish(self, subject: str, message: bytes) → None
    def subscribe(self, subject: str, callback: Callable) → None
```

**Success Criteria**:
- Leader election via JetStream KV
- Leader lease renewal
- Follower failover
- 15 tests passing

---

### Track 3: Distributed Incident Delegation (18 tests)

**Goal**: Route incidents to nodes based on load/capability

**Components**:
```
kernel/distributed/
├── incident_distributor.py (IncidentDistributor, DistributionPolicy)
├── routing_policy.py (LoadBalance, RoundRobin, Affinity)

Tests:
- TestIncidentRouting (5 tests)
  ✓ Route incident to node
  ✓ Round-robin distribution
  ✓ Load-based routing
  ✓ Affinity-based routing
  ✓ Route to leader
  
- TestIncidentPropagation (4 tests)
  ✓ Incident propagates via JetStream
  ✓ Node receives incident
  ✓ Multiple nodes get incident
  ✓ Order preserved
  
- TestNetworkFailures (4 tests)
  ✓ Incident survives network partition
  ✓ Retry on node failure
  ✓ Route to healthy node
  ✓ No lost incidents
  
- TestDistributionStats (5 tests)
  ✓ Track incident location
  ✓ Node load stats
  ✓ Distribution fairness
  ✓ Route changes
  ✓ Failover count
```

**API**:
```python
class IncidentDistributor:
    def distribute_incident(self, incident: Incident) → str  # Returns assigned node_id
    def get_node_load(self, node_id: str) → float
    def set_policy(self, policy: DistributionPolicy) → None
    def get_assigned_node(self, incident_id: str) → str
    def get_stats(self) → Dict

class DistributionPolicy:
    def select_node(self, incident: Incident, available_nodes: List[str]) → str
```

**Success Criteria**:
- Incidents routed to nodes
- Survive network failures
- Load-balanced distribution
- 18 tests passing

---

### Track 4: Cross-Cluster Deduplication (15 tests)

**Goal**: Prevent duplicate execution across cluster

**Components**:
```
kernel/distributed/
├── cluster_dedup.py (ClusterDeduplicator, DistributedDedup)

Tests:
- TestClusterWideDedup (5 tests)
  ✓ Dedup across multiple nodes
  ✓ Prevent duplicate on replay
  ✓ Dedup state in KV
  ✓ Recover dedup state
  ✓ TTL-based cleanup
  
- TestNetworkPartition (3 tests)
  ✓ Dedup works across partition
  ✓ Partition heals without duplicates
  ✓ Dedup recovers from timeout
  
- TestHighVolume (4 tests)
  ✓ 1000 incidents, 0 duplicates
  ✓ Dedup latency < 10ms
  ✓ KV store scalability
  ✓ Cleanup efficiency
  
- TestComplexScenarios (3 tests)
  ✓ Incident routed twice (one dedup'd)
  ✓ Action retried, dedup'd on second attempt
  ✓ Node crash recovery no duplicates
```

**API**:
```python
class ClusterDeduplicator:
    def should_process(self, action_id: str) → bool
    def mark_processed(self, action_id: str, ttl_seconds: int = 3600) → None
    def get_dedup_stats(self) → Dict
    def check_processed(self, action_id: str) → bool
    def cleanup_expired(self) → int  # Returns count removed

class DistributedDedup:
    def register_executor(self, executor_fn: Callable) → None
    def execute_with_dedup(self, action: Action) → Any
    def get_cluster_dedup_stats(self) → Dict
```

**Success Criteria**:
- No duplicates across cluster
- Dedup via JetStream KV
- TTL-based cleanup
- 15 tests passing

---

### Track 5: Distributed Integration & Recovery (20 tests)

**Goal**: End-to-end multi-node workflows and failure recovery

**Components**:
```
Tests:
- TestMultiNodeIncidents (5 tests)
  ✓ 3-node cluster processes incident
  ✓ Leader coordinates resolution
  ✓ Node failure → failover
  ✓ Network partition → recovery
  ✓ Incident state consistent

- TestLeaderFailover (4 tests)
  ✓ Leader dies → new leader elected
  ✓ Incidents continue processing
  ✓ No lost incidents
  ✓ State recovered on new leader

- TestNetworkRecovery (3 tests)
  ✓ Cluster partition heals
  ✓ Dual-brain prevention
  ✓ Merge without conflicts

- TestPerformanceAtScale (4 tests)
  ✓ 5 nodes, 100 concurrent incidents
  ✓ Throughput: 1000 incidents/sec
  ✓ Latency: < 100ms per incident
  ✓ Memory usage scales linearly

- TestCrashRecovery (4 tests)
  ✓ Node crash → rejoin cluster
  ✓ Recover pending incidents
  ✓ Catch up on incident log
  ✓ Rejoin without duplicates
```

**Success Criteria**:
- Multi-node workflows working
- Leader failover automatic
- Network partition recovery
- Performance targets met
- 20 tests passing

---

## Key Concepts

### JetStream Integration

**Key-Value Store** (Leader Election):
- Store current leader: `election:leader = node_id`
- Lease timestamp: `election:lease_expires = timestamp`
- Automatically reverted on timeout

**Message Topics** (Incident Distribution):
- Topic: `incidents.distributed`
- Publish incident to all nodes
- Consumer group: `incident_processors`
- Automatic load balancing

**Deduplication** (Cross-Cluster):
- KV store: `dedup:{action_id} = processed`
- Check before process: `if dedup[action_id] exists: skip`
- TTL: auto-delete after 1 hour

### Consensus Model

**Leader Election**:
- Candidates publish lease to KV
- Highest priority wins (or earliest timestamp)
- Follower acknowledges leader
- Lease renewal keeps leadership

**Incident Resolution**:
- Leader coordinates resolution
- Followers report completion
- Leader commits resolution
- All nodes acknowledge

**Network Partition**:
- Minority partition stops accepting writes
- Majority partition continues
- Automatic merge on heal

---

## Success Metrics

### Test Coverage
```
Track 1 (Discovery):      12 tests ✓
Track 2 (Leadership):     15 tests ✓
Track 3 (Delegation):     18 tests ✓
Track 4 (Dedup):          15 tests ✓
Track 5 (Integration):    20 tests ✓
─────────────────────────────────
Phase 5 Total:            80 tests

Phase 2C Baseline:        91 tests (must pass)
Phase 3 Baseline:         93 tests (must pass)
Phase 4 Baseline:        102 tests (must pass)
─────────────────────────────────
Grand Total:             366 tests
```

### Performance Targets
```
Incident Distribution:    < 50ms latency
Cross-Cluster Dedup:      < 10ms check
Leader Election:          < 1s failover
Multi-Node Throughput:    1000 incidents/sec
Memory per Node:          < 500MB for 1000 incidents
```

### Durability Targets
```
Zero Lost Incidents:      No incident lost on network failure
Zero Duplicates:          No duplicate execution cluster-wide
Consensus:                Multi-node resolution coordination
Recovery:                 Rejoin cluster without corruption
```

---

## Timeline: 1-2 Days

```
Day 1 Morning:
  - Complete Track 1 (2 hours)
  - Complete Track 2 (3 hours)

Day 1 Afternoon:
  - Complete Track 3 (2 hours)
  - Complete Track 4 (2 hours)

Day 2 Morning:
  - Complete Track 5 (3 hours)
  - Verify all 366 tests passing (1 hour)
  - Create summary & release (1 hour)
```

---

## Integration Strategy

### NATS JetStream Setup

**Assumptions**:
- NATS JetStream available (or mocked for testing)
- KV store accessible
- Pub/sub messaging working

**Implementation**:
- Mock JetStream for unit tests
- Real JetStream for integration tests
- Graceful fallback if unavailable

### Backward Compatibility

**Phase 4 Changes**: None required
- DistributedAutonomyNode wraps AutonomyEngine
- Local functionality unchanged
- Opt-in distributed mode

**Phase 3 & 2C**: No changes
- Memory and durability layers untouched
- Used transparently by distributed layer

---

## Risk Mitigation

| Risk | Mitigation |
|------|-----------|
| Network partition | Majority-wins consensus |
| Leader crash | Automatic re-election via lease expiry |
| Duplicate processing | Cluster-wide dedup via KV |
| Lost incidents | JetStream message persistence |
| Scale issues | KV store horizontal partitioning |
| State divergence | Leader-based consensus |

---

## Known Constraints & Future

### Phase 5 Constraints

1. **Leader-Based Model** (not consensus-based)
   - Single leader makes all decisions
   - Simpler than Raft/Paxos
   - Suitable for autonomy workloads

2. **JetStream Dependency**
   - Requires NATS with JetStream
   - Not available in minimal setup
   - Fallback to single-node (Phase 4)

3. **Synchronous Coordination**
   - Leader waits for majority acknowledgement
   - Trade-off: consistency over latency
   - Suitable for incident response

### Phase 6+ Opportunities

1. **Cross-Datacenter Replication**
   - Geo-distributed clusters
   - Eventually consistent incidents
   - RPO/RTO SLAs

2. **Advanced Routing**
   - ML-based incident routing
   - Domain-specific affinity
   - Cost-based optimization

3. **Observability**
   - Distributed tracing
   - Cluster metrics
   - Leader election telemetry

---

## Reference Implementation

```
kernel/distributed/
├── cluster.py           (Cluster membership management)
├── leader_election.py   (JetStream-based leadership)
├── incident_distributor.py (Incident routing & load balancing)
├── cluster_dedup.py     (Cross-cluster deduplication)
├── distributed_node.py  (DistributedAutonomyNode wrapper)
├── jetstream_integration.py (NATS JetStream client)
├── exceptions.py        (Distributed-specific errors)
├── constants.py         (Configuration & enums)
└── __init__.py          (Module exports)

tests/
├── test_cluster_discovery.py (Track 1: 12 tests)
├── test_leader_election.py   (Track 2: 15 tests)
├── test_incident_distribution.py (Track 3: 18 tests)
├── test_cluster_dedup.py     (Track 4: 15 tests)
└── test_distributed_integration.py (Track 5: 20 tests)
```

---

## Success Checklist

Before Phase 5 is considered complete:

- [ ] All 80 Phase 5 tests passing
- [ ] All 102 Phase 4 tests still passing
- [ ] All 93 Phase 3 tests still passing
- [ ] All 91 Phase 2C tests still passing
- [ ] Total: 366 tests passing
- [ ] Node discovery working
- [ ] Leader election functioning
- [ ] Incident distribution verified
- [ ] Cross-cluster dedup tested
- [ ] Multi-node recovery validated
- [ ] Performance targets met
- [ ] Code documented
- [ ] Phase 5 tag created and pushed

---

**Status**: 🚀 Ready to begin Phase 5 implementation  
**Target**: 80 new tests + 286 baseline = 366 total passing  
**Timeline**: 1-2 intensive days  
**Integration**: Full Phase 2C + Phase 3 + Phase 4 leverage with JetStream

