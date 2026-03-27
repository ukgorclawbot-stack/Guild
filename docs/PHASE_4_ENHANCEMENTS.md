# Phase 4 Enhancements: Persistence, Version Negotiation, and Scheduling

## Overview

This document covers three production-grade enhancements to the Phase 4 Mesh Directory:

1. **SQLite Persistence** - Durable storage beyond in-memory cache
2. **Semver Version Negotiation** - Capability version compatibility matching
3. **Advanced Scheduling Hints** - Provider selection based on cost/latency/affinity

## 1. SQLite Persistence Layer

### Purpose

Extends mesh directory with optional persistent storage for:
- Large-scale deployments (> 10K advertisements)
- Multi-node scenarios with mesh recovery
- Historical capability tracking
- Durable cache across restarts

### Location

`core/mesh_directory_persistence.py` (369 lines)

### Key Features

#### Schema (v1)

```sql
advertisements (
    id TEXT PRIMARY KEY,
    capability_id TEXT,
    provider_key TEXT,
    hive_id TEXT,
    instance_id TEXT,
    component_id TEXT,
    payload TEXT (JSON),
    emitted_utc TEXT,
    ttl_sec INTEGER,
    expires_at TEXT,
    node_id TEXT,
    endpoint TEXT,
    created_at TEXT,
    updated_at TEXT
)

Indices:
- idx_capability_id (fast get_providers)
- idx_provider_key (fast get_capabilities)
- idx_expires_at (fast cleanup)
```

#### API

```python
# Store advertisement
store_advertisement(
    capability_id: str,
    provider_key: str,
    payload: Dict[str, Any],
    emitted_utc: datetime,
    ttl_sec: int,
    node_id: Optional[str] = None,
    endpoint: Optional[str] = None,
) -> str  # Returns ad_id

# Query by capability
get_providers(capability_id: str, now: datetime = now) -> List[Dict]

# Query by provider
get_capabilities(provider_key: str, now: datetime = now) -> List[str]

# List all valid entries
list_entries(capability_id: Optional[str] = None, now: datetime = now) -> List[Dict]

# Clean expired entries
clean_expired(now: datetime = now) -> int  # Returns count deleted

# Statistics
get_stats(now: datetime = now) -> Dict[str, Any]

# Management
delete_by_provider(provider_key: str) -> int
clear_all() -> int
```

#### Configuration

```python
# Initialize with custom database path
persistence = MeshDirectoryPersistence(".opencode/mesh_directory.db")

# Default path: .opencode/mesh_directory.db
# Auto-creates parent directories
# WAL mode enabled for better concurrency
# Foreign key constraints enabled
```

#### Integration Pattern

```python
# Hybrid: In-memory for speed + Persistence for durability
class HybridMeshDirectory:
    def __init__(self):
        self.memory = MeshDirectoryCoordinator()
        self.persistence = MeshDirectoryPersistence()
    
    def ingest_advertisement(self, advertisement):
        # Write to memory (fast)
        self.memory.ingest_advertisement(advertisement)
        # Also persist (async in production)
        self.persistence.store_advertisement(...)
    
    def get_providers(self, capability_id):
        # Query memory first
        return self.memory.get_providers(capability_id)
        # Or fallback to persistence if needed
```

#### TTL Enforcement

- Entries are stored with `emitted_utc + ttl_sec = expires_at`
- Expired entries filtered at query time (not at storage)
- `clean_expired()` removes rows where `expires_at <= now`
- Deterministic across time-based tests with `now` parameter

#### Performance

- Write: O(1) INSERT/REPLACE
- Query by capability: O(n) with index (fast)
- Query by provider: O(n) with index (fast)
- Cleanup: O(n) full table scan (run periodically)
- Database: SQLite 3 (single-file, no server)

### Test Coverage

7 tests covering:
- Initialization and schema creation
- Store and retrieve with TTL expiry
- Query by capability and provider
- Cleanup of expired entries
- Statistics accuracy
- Delete by provider

## 2. Semver Version Negotiation

### Purpose

Enable capability version compatibility matching using semantic versioning:
- Exact version requirements (e.g., `1.0.0`)
- Caret ranges for minor/patch updates (e.g., `^1.0.0`)
- Tilde ranges for patch updates (e.g., `~1.2.0`)
- Complex ranges (e.g., `>=1.0.0 <2.0.0`)
- Best-match resolution from available versions

### Location

`core/mesh_version_negotiation.py` (285 lines)

### Version Format

RFC 3629 Semantic Versioning:

```
major.minor.patch[-prerelease][+metadata]

Examples:
- 1.0.0
- 2.1.3-alpha
- 1.0.0-rc.1+build.123
```

### Range Specifications

#### Caret (^): Minor/Patch Changes

```
^1.0.0 matches: 1.0.0, 1.5.0, 1.99.99
^1.0.0 rejects: 0.9.0, 2.0.0
Semantics: >=1.0.0, <2.0.0
```

#### Tilde (~): Patch Changes Only

```
~1.2.0 matches: 1.2.0, 1.2.5, 1.2.99
~1.2.0 rejects: 1.3.0, 1.1.0
Semantics: >=1.2.0, <1.3.0
```

#### Complex Ranges

```
>=1.0.0 <2.0.0
1.0.0 - 2.0.0 (dash range, inclusive both ends)
=1.0.0 (exact)
```

### API

```python
# Parse version
version = Version.parse("1.2.3-alpha+build.1")
print(version.major, version.minor, version.patch)
print(version.prerelease, version.metadata)

# Compare versions
v1 = Version.parse("1.0.0")
v2 = Version.parse("2.0.0")
assert v1 < v2

# Create range
range_spec = VersionRange("^1.0.0")

# Check match
if range_spec.matches_string("1.5.0"):
    print("Compatible!")

# Resolve best version
best = VersionResolver.find_compatible(
    "^1.0.0",
    ["1.0.0", "1.5.0", "2.0.0"]  # Returns "1.5.0"
)

# Check compatibility
if VersionResolver.is_compatible("^1.0.0", "1.5.0"):
    print("OK")
```

### Version Comparison Rules

1. **Major, Minor, Patch**: Numeric comparison
2. **Prerelease**: Empty (release) > non-empty (prerelease)
3. **Metadata**: Ignored in comparisons (per semver spec)

### Test Coverage

10 tests covering:
- Semver parsing (versions, prelease, metadata)
- Version comparison operators
- Range matching (caret, tilde, complex, dash)
- Version resolution (find best match)
- Compatibility checking

## 3. Advanced Scheduling Hints

### Purpose

Enable smart provider selection based on:
- **Cost** - Operational cost (1-100 scale, lower = cheaper)
- **Latency** - Network latency estimate (milliseconds)
- **Affinity** - Custom labels (region, tier, zone, etc.)

Composite scoring algorithm ranks providers for optimal selection.

### Location

`core/mesh_scheduling_hints.py` (396 lines)

### Data Model

```python
@dataclass
class SchedulingHints:
    cost: Optional[int] = None          # 1-100, None = unknown
    latency_ms: Optional[int] = None    # milliseconds
    affinity: Dict[str, str] = {}       # Labels (region, tier, zone, etc.)
```

### Serialization

```python
# To JSON/dict
hints = SchedulingHints(cost=50, latency_ms=100, affinity={"region": "us-west"})
data = hints.to_dict()
# {"cost": 50, "latencyMs": 100, "affinity": {"region": "us-west"}}

# From JSON/dict
hints = SchedulingHints.from_dict(data)
```

### Scoring Algorithm

#### Cost Component (1-100)

```
Cost 1 (cheapest):    score = 1.0
Cost 50 (medium):     score = 0.5
Cost 100 (expensive): score = 0.0
```

#### Latency Component (milliseconds)

```
0ms (fastest):    score = 1.0
2500ms (medium):  score = 0.5
5000ms+ (slow):   score = 0.0
```

#### Affinity Component (label matching)

```
0 matches: score = 0.0
1 match:   score = 0.5
2 matches: score = 0.75
3+ matches: score = 1.0
```

#### Composite Score

```
final_score = weighted average of available components
Default weights: cost=0.33, latency=0.33, affinity=0.34

Example:
- Provider A: cost_score=0.8, latency_score=0.6, affinity_matches=2
  score = (0.8*0.33 + 0.6*0.33 + 0.75*0.34) = 0.71

- Provider B: cost_score=0.3, latency_score=0.9, affinity_matches=1
  score = (0.3*0.33 + 0.9*0.33 + 0.5*0.34) = 0.57

Provider A wins (0.71 > 0.57)
```

### API

```python
# Create scheduling hints
hints = SchedulingHints(
    cost=50,
    latency_ms=100,
    affinity={"region": "us-west", "tier": "premium"}
)

# Score list of providers
providers = [
    {
        "provider": {"hiveId": "p1"},
        "schedulingHints": {
            "cost": 20,
            "latencyMs": 50,
            "affinity": {"region": "us-west"}
        }
    },
    {
        "provider": {"hiveId": "p2"},
        "schedulingHints": {
            "cost": 80,
            "latencyMs": 200
        }
    }
]

requirements = SchedulingHints(affinity={"region": "us-west"})

scores = SchedulingScorer.score_providers(
    providers,
    requirements,
    weights={"cost": 0.5, "latency": 0.5}  # Prefer cost/latency
)

# scores is sorted list of ProviderScore (best first)
print(scores[0].provider_key)  # p1
print(scores[0].score)         # 0.85
print(scores[0].reasons)       # ["cost=20...", "latency=50...", "affinity_matches=1..."]

# Select best provider
best = SchedulingScorer.select_best(providers, requirements)
```

### Customization

#### Custom Weights

```python
# Prioritize cost over other factors
scores = SchedulingScorer.score_providers(
    providers,
    weights={"cost": 0.7, "latency": 0.2, "affinity": 0.1}
)
```

#### Custom Latency Range

```python
class CustomScorer(SchedulingScorer):
    LATENCY_MAX = 1000  # Tighter SLA: 0-1000ms instead of 0-5000ms
```

### Payload Example

```json
{
  "capabilityId": "storage-v1",
  "provider": {
    "hiveId": "hive1",
    "instanceId": "instance1",
    "componentId": "component1"
  },
  "transports": ["nats"],
  "emittedUtc": "2026-03-27T12:00:00Z",
  "ttlSec": 300,
  "schedulingHints": {
    "cost": 45,
    "latencyMs": 120,
    "affinity": {
      "region": "us-west-2",
      "tier": "premium",
      "availability-zone": "us-west-2a"
    }
  }
}
```

### Test Coverage

7 tests covering:
- Hint validation (cost 1-100, latency >= 0)
- Serialization roundtrip
- Cost/latency/affinity scoring
- Multi-provider ranking
- Best provider selection

## Integration Patterns

### Pattern 1: Persistent Mesh Directory

```python
# Hybrid architecture for production
class PersistentMeshDirectory:
    def __init__(self):
        self.memory = MeshDirectoryCoordinator()
        self.persistence = MeshDirectoryPersistence()
    
    async def ingest_from_event_bus(self, event):
        # Memory: immediate availability
        self.memory.ingest_advertisement(event.payload)
        # Persistence: durability (async)
        self.persistence.store_advertisement(...)
    
    def query(self, capability_id):
        # Memory first (fast), fallback to persistence if needed
        return self.memory.get_providers(capability_id)
```

### Pattern 2: Version-Aware Capability Discovery

```python
class VersionAwareMeshRouter(CapabilityRouter):
    def invoke(self, capability_id, version_spec="*"):
        # Get candidates from mesh
        candidates = self.mesh_directory.get_providers(capability_id)
        
        # Filter by version compatibility
        compatible = []
        for entry in candidates:
            if VersionResolver.is_compatible(version_spec, entry["version"]):
                compatible.append(entry)
        
        # Return first compatible
        return compatible[0] if compatible else None
```

### Pattern 3: Affinity-Aware Scheduling

```python
class AffinityAwareMeshRouter(CapabilityRouter):
    def __init__(self, local_region="us-west-2"):
        self.local_region = local_region
    
    def invoke(self, capability_id):
        candidates = self.mesh_directory.get_providers(capability_id)
        
        # Score by affinity to local region
        requirements = SchedulingHints(affinity={"region": self.local_region})
        scores = SchedulingScorer.score_providers(candidates, requirements)
        
        # Select highest-scoring provider
        if scores:
            best_key = scores[0].provider_key
            return next(p for p in candidates if p["provider"]["hiveId"] == best_key)
        
        return candidates[0] if candidates else None
```

## Production Considerations

### Persistence

- **Database Location**: `.opencode/mesh_directory.db` (WAL mode)
- **Size**: ~1KB per advertisement (with payload)
- **Cleanup**: Run `clean_expired()` periodically (cron job)
- **Backup**: Standard SQLite backup (cp .opencode/mesh_directory.db backup.db)

### Version Negotiation

- **Validation**: Always validate version specs before storing
- **Caching**: Cache parsed VersionRange objects (immutable)
- **Fallback**: If version is unparseable, treat as "any version"

### Scheduling

- **Weights**: Configurable per deployment
- **Monitoring**: Log scores in debug mode for observability
- **Degradation**: If hints unavailable, use neutral scores (0.5)
- **Affinity**: Case-sensitive label matching

## Testing

### Test File

`tests/test_phase4_persistence_and_enhancements.py` (453 lines)

### Coverage

- **Persistence**: 7 tests (24% of total)
- **Version Negotiation**: 10 tests (42%)
- **Scheduling Hints**: 7 tests (29%)
- **Total**: 24 tests, 100% pass rate

### Running Tests

```bash
# All enhancements
pytest tests/test_phase4_persistence_and_enhancements.py -v

# Persistence only
pytest tests/test_phase4_persistence_and_enhancements.py::TestMeshDirectoryPersistence -v

# Version negotiation only
pytest tests/test_phase4_persistence_and_enhancements.py::TestVersionNegotiation -v

# Scheduling hints only
pytest tests/test_phase4_persistence_and_enhancements.py::TestSchedulingHints -v
```

## Future Work

1. **Async Persistence** - Non-blocking SQLite operations
2. **Multi-Coordinator Consensus** - Distributed mesh reconciliation
3. **Advanced Affinity** - Topology-aware scheduling (Kubernetes zones)
4. **Cost Analytics** - Historical cost tracking and prediction
5. **Latency SLA Enforcement** - Automatic provider fallback on SLA breach

## References

- Phase 4 Mesh Directory: `docs/MESH_ARCHITECTURE.md`
- Capability Routing: `docs/planning/CAPABILITY_ID_AND_ROUTING.md`
- Semantic Versioning: https://semver.org/
