# Duplication Consolidation Action Plan

**Date:** March 9, 2026  
**Status:** 📋 PLANNED

---

## Quick Summary

Found **~10,000 lines of duplicate code** across the codebase:
- 100+ Manager classes (many duplicates)
- 42+ Engine classes (some consolidated, many remain)
- 31+ Service classes (overlapping functionality)
- Plus Adapters, Gateways, Bridges, etc.

**Already Done:** ✅ Unified Intelligence + Orchestrator (~1,500 lines consolidated)

**Next Priority:** Discovery Engines (3,000+ duplicate lines in 2 massive implementations)

---

## Phase 1: Critical Consolidations (Next 2 Weeks)

### 1. Unified Discovery System 🔥 **P0 - HIGHEST IMPACT**

**Problem:** 2 massive discovery engines with 3,000+ lines of overlap
- `DiscoveryEngine` (Merlin/merlin_discovery_engine.py - 1,171 lines)
- `DiscoveryEngine` (Library/plugins/discovery_engine/plugin.py - 1,750 lines)
- Plus 2 smaller wrappers

**Consolidation:**
```python
# Create: core/unified_discovery.py (~800 lines)
class UnifiedDiscovery:
    """
    Consolidates all discovery implementations:
    - Plugin discovery (capabilities, manifests)
    - External service discovery
    - Capability matching/scoring
    - Summarization for research
    """
    
    async def discover_plugins(...)
    async def discover_services(...)
    async def score_capabilities(...)
    async def summarize_findings(...)
```

**Wiring:**
- Add `hub.unified_discovery` property
- Update Merlin to use unified discovery
- Update Library to use unified discovery
- Deprecate old implementations

**Impact:** 3,000+ lines → 800 lines (73% reduction)

---

### 2. Unified Batch System 🔥 **P0 - HIGH IMPACT**

**Problem:** Batch logic scattered across 7 implementations (1,200+ lines)
- `BatchManager` (core/batch_manager.py)
- `BatchProcessingEngine` (core/optimization/batch_processor.py - 309 lines)
- `batch_workflow.py`, `batch_implementer.py`, `batch_monitor.py`, etc. (scripts/)
- `BatchPollingService` (core/automation/batch_polling_service.py)

**Consolidation:**
```python
# Create: core/unified_batch.py (~400 lines)
class UnifiedBatch:
    """
    Consolidates all batch processing:
    - Task batching and bundling
    - Batch execution with monitoring
    - Result parsing and aggregation
    - Auto-recycling and cleanup
    - Polling for batch status
    """
    
    async def create_batch(...)
    async def execute_batch(...)
    async def monitor_batch(...)
    async def parse_results(...)
    async def auto_cleanup(...)
```

**Wiring:**
- Add `hub.unified_batch` property
- Update BatchManager to thin wrapper
- Consolidate scripts into CLI commands
- Deprecate scattered implementations

**Impact:** 1,200+ lines → 400 lines (67% reduction)

---

## Phase 2: Core Infrastructure (Weeks 3-4)

### 3. Unified Plugin Management 📦 **P1**

**Problem:** 5 plugin management implementations (1,500+ lines)
- `PluginManager` (core/plugin_manager.py)
- `MerlinPluginManager` (Merlin/merlin_plugin_manager.py - 337 lines)
- `PluginVersionManager` (Workbench/plugins/versioning.py)
- `PluginInventoryService` (core/plugin_inventory.py)
- `PluginEnhancementManager` (core/enhanced_plugin_system.py - 559 lines)

**Consolidation:**
```python
# Enhance: core/plugin_manager.py (~500 lines total)
class EnhancedPluginManager:
    """
    Unified plugin lifecycle management:
    - Discovery and registration
    - Version management
    - Enhancement/wrapping
    - Inventory tracking
    - Execution policy
    """
```

**Wiring:**
- Enhance existing PluginManager with missing features
- Deprecate separate enhancement/inventory/versioning managers
- Update Merlin to use core PluginManager

**Impact:** 1,500+ lines → 500 lines (67% reduction)

---

### 4. Unified Task Management ⚙️ **P1**

**Problem:** 6 task management implementations (800+ lines)
- `TaskManager` (core/managers/tasks.py)
- `MerlinTaskManager` (Merlin/merlin_tasks.py)
- `CLITaskManager` (core/cli_task_manager.py)
- `AsyncBotManager` (Workbench/plugins/async_executor.py)
- `PeriodicCheckWorkManager` (Workbench/plugins/periodic_check_workmanager.py)
- `QueueManager` (plugins/local_agent_host/server.py)

**Consolidation:**
```python
# Create: core/unified_task.py (~300 lines)
class UnifiedTaskManager:
    """
    Unified task execution:
    - Task queuing with priorities
    - Async/sync execution
    - Periodic/scheduled tasks
    - CLI task interface
    - Result tracking
    """
```

**Wiring:**
- Add `hub.unified_tasks` property
- Keep existing `hub.tasks` as thin wrapper for compatibility
- Update Merlin tasks to use unified manager
- Consolidate queue/async/periodic logic

**Impact:** 800+ lines → 300 lines (63% reduction)

---

### 5. Unified Test Runner 🧪 **P1**

**Problem:** 5 test manager implementations (700+ lines)
- `FuzzTestManager` (Workbench/plugins/fuzz_testing.py - 166 lines)
- `IntegrationTestManager` (Workbench/plugins/integration_tests.py - 125 lines)
- `LoadTestManager` (Workbench/plugins/load_testing.py - 149 lines)
- `URLEditTestManager` (Workbench/plugins/url_edit_test_manager.py - 166 lines)
- `SecurityAuditManager` (Workbench/plugins/security_audit.py - 126 lines)

**Consolidation:**
```python
# Create: core/unified_testing.py (~250 lines)
class UnifiedTestRunner:
    """
    Unified test execution:
    - Multiple test types (fuzz, integration, load, security)
    - Common setup/teardown
    - Result reporting
    - Coverage tracking
    """
    
    async def run_tests(test_type, config)
```

**Wiring:**
- Add `hub.unified_testing` property
- Update Workbench plugins to use unified runner
- Consolidate common test patterns

**Impact:** 700+ lines → 250 lines (64% reduction)

---

## Phase 3: Integration Layer (Weeks 5-6)

### 6. Unified Gateways 🚪 **P2**

**Problem:** 5 gateway implementations (700+ lines)
- `APIGateway` (uaf/api_gateway.py - 261 lines)
- `AgentGateway` (core/agent_gateway.py - 168 lines)
- `MaelstromGateway` (core/integrations/maelstrom_gateway.py - 17 lines)
- `GrpcGateway` (core/optimization/grpc_gateway.py - 261 lines)

**Consolidation:**
```python
# Create: core/unified_gateway.py (~400 lines)
class UnifiedAPIGateway:
    """Unified REST/GraphQL gateway"""
    
class UnifiedGrpcGateway:
    """Unified gRPC gateway"""
```

**Impact:** 700+ lines → 400 lines (43% reduction)

---

### 7. Unified Bridges 🌉 **P2**

**Problem:** 8 bridge implementations (800+ lines)
- `NatsEventBridge`, `NatsHiveBridge`
- `VisionHomeAssistantBridge` (480 lines - huge)
- `MerlinUAFBridge`, `MaelstromBridge`
- Proto bridge implementations

**Consolidation:**
```python
# Create: core/unified_bridges.py (~500 lines)
class UnifiedEventBridge:
    """NATS event communication"""
    
class UnifiedHiveBridge:
    """Hive network communication"""
    
class UnifiedVisionBridge:
    """Vision system integration (keep separate due to size)"""
```

**Impact:** 800+ lines → 500 lines (38% reduction)

---

### 8. Generic Service Adapter 🔌 **P2 - QUICK WIN**

**Problem:** 3 nearly identical service adapters (150 lines)
- `MyFortressServiceAdapter` (52 lines)
- `MerlinServiceAdapter` (52 lines)
- `MaelstromServiceAdapter` (50 lines)

**Consolidation:**
```python
# Create: core/generic_service_adapter.py (~50 lines)
class GenericServiceAdapter:
    """
    Generic adapter for submodule services.
    Configured with service URL and method mappings.
    """
    
    def __init__(self, service_name, base_url, methods):
        ...
```

**Usage:**
```python
myfortress_adapter = GenericServiceAdapter(
    service_name="myfortress",
    base_url="http://localhost:5001",
    methods=["get_status", "control_device"]
)
```

**Impact:** 150 lines → 50 lines (67% reduction) + **TRIVIAL TO IMPLEMENT**

---

## Phase 4: Specialized Systems (Weeks 7-8)

### 9. Unified Research Interface 📚 **P3**

**Problem:** 4 research manager variations (600+ lines)
- `ResearchManager` (Merlin/merlin_research_manager.py - 214 lines)
- `ResearchManagerPlugin` (Merlin/plugins/research_manager.py)
- `MerlinResearchManagerConsumer` (Maelstrom/Client/ - 352 lines)

**Consolidation:**
```python
# Create: core/unified_research.py (~150 lines)
class UnifiedResearchInterface:
    """Thin interface to Merlin research capabilities"""
```

**Impact:** 600+ lines → 150 lines (75% reduction)

---

### 10-13. Additional Consolidations **P3**

- **UnifiedCache** (500+ → 200 lines)
- **UnifiedRBAC** (300+ → 150 lines)
- **UnifiedMetaLearning** (260+ → 150 lines)
- **Extend UnifiedIntelligence** for analytics engines

---

## Implementation Checklist per Consolidation

For each consolidation:

- [ ] **Research:** Read all duplicate implementations, extract best features
- [ ] **Design:** Create unified API combining best patterns
- [ ] **Implement:** Create new unified implementation
- [ ] **Wire:** Add hub property accessor
- [ ] **Migrate:** Update existing code to use unified system
- [ ] **Test:** Verify all features working
- [ ] **Deprecate:** Mark old implementations as deprecated
- [ ] **Document:** Update docs and migration guides
- [ ] **Clean:** Remove deprecated code after migration period

---

## Success Metrics

### Code Metrics:
- Total lines reduced: ~10,000 → ~3,500 (65% reduction)
- Number of classes: 180+ → ~50-60 (67% reduction)

### Quality Metrics:
- Bug fix locations: 3-7 places → 1 place
- Test coverage: More focused, higher coverage
- Documentation: Single source of truth

### Maintenance Metrics:
- Onboarding time: Reduced (fewer concepts to learn)
- Feature velocity: Increased (add to unified systems)
- Debugging time: Reduced (clear responsibility)

---

## Risk Management

### Risks:
1. **Breaking changes** during migration
2. **Incomplete feature coverage** in unified systems
3. **Performance regressions** from consolidation
4. **Resistance to change** from existing code

### Mitigations:
1. **Parallel operation** during migration (old + new)
2. **Comprehensive testing** before deprecation
3. **Performance benchmarking** throughout
4. **Deprecation warnings** with migration guides
5. **Gradual rollout** one system at a time

---

## Timeline Summary

| Phase | Weeks | Focus | Lines Saved |
|-------|-------|-------|-------------|
| ✅ Phase 0 | Done | Intelligence + Orchestrator | ~1,500 |
| 🔥 Phase 1 | 1-2 | Discovery + Batch | ~4,000 |
| 📦 Phase 2 | 3-4 | Plugin + Task + Test | ~2,500 |
| 🌉 Phase 3 | 5-6 | Gateways + Bridges + Adapters | ~1,400 |
| 📚 Phase 4 | 7-8 | Research + Cache + RBAC + Meta | ~1,200 |

**Total:** ~10,600 lines reduced over 8 weeks

---

## Next Immediate Actions

### Today:
1. ✅ Document duplication audit (DONE)
2. ✅ Create action plan (DONE)

### Tomorrow:
3. 🔥 Start UnifiedDiscovery implementation
   - Read both discovery engines
   - Extract common patterns
   - Design unified API

### This Week:
4. 🔥 Complete UnifiedDiscovery
5. 🔥 Start UnifiedBatch

### This Month:
6. Complete Phase 1 (Discovery + Batch)
7. Start Phase 2 (Plugin + Task + Test)

---

## Long-Term Prevention

To prevent future duplication:

1. **Code review checklist** requiring duplication check
2. **Architecture decision records** for new patterns
3. **Consolidation sprints** every quarter
4. **Automated duplication detection** in CI
5. **"Unified" naming convention** for authoritative implementations

---

## Questions for User

1. **Priority adjustment?** Agree with Discovery → Batch → Plugin → Task → Test order?
2. **Pace?** 8-week timeline reasonable, or prioritize faster/different systems?
3. **Breaking changes?** Accept some breaking changes for better consolidation?
4. **Immediate start?** Begin UnifiedDiscovery implementation now?

---

## Summary

**Found:** ~10,000 lines of duplicate code across 180+ classes  
**Plan:** 4-phase consolidation over 8 weeks  
**Impact:** 65% code reduction, clearer architecture, easier maintenance  
**Status:** ✅ Phase 0 complete, 🔥 Phase 1 ready to start
