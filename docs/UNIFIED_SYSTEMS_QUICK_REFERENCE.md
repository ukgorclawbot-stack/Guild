# Unified Systems Quick Reference

## UnifiedIntelligence

### Import
```python
from core.unified_intelligence import (
    Insight, 
    IntelligenceSource, 
    DecisionContext, 
    DecisionType
)
```

### Collect Insights
```python
insight = Insight(
    source=IntelligenceSource.PLUGIN,
    component_id="my-plugin",
    insight_type="performance_metric",
    data={"latency_ms": 150, "success_rate": 0.95},
    confidence=0.8
)
await hub.unified_intelligence.collect_insight(insight)
```

### Make Decisions
```python
context = DecisionContext(
    decision_id=str(uuid.uuid4()),
    decision_type=DecisionType.TASK_ROUTING,
    parameters={"task": "example"},
    priority=0.8
)
decision = await hub.unified_intelligence.make_decision(context)
print(f"Chosen: {decision.chosen_option}")
print(f"Confidence: {decision.confidence}")
print(f"Reasoning: {decision.reasoning}")
```

### Aggregate Insights
```python
from datetime import timedelta

aggregated = await hub.unified_intelligence.aggregate_insights(
    time_window=timedelta(minutes=10)
)
for agg in aggregated:
    print(f"Type: {agg.insight_type}")
    print(f"Sources: {len(agg.contributing_sources)}")
    print(f"Confidence: {agg.collective_confidence}")
    print(f"Consensus: {agg.consensus_level}")
```

### Predict Outcomes
```python
predictions = await hub.unified_intelligence.predict_outcome({
    "context": "high_load",
    "current_metrics": {"cpu": 0.8, "memory": 0.7}
})
print(f"Likely outcomes: {predictions['likely_outcomes']}")
print(f"Confidence: {predictions['confidence']}")
```

### Learn from Outcomes
```python
await hub.unified_intelligence.learn_from_outcome(
    decision_id="abc-123",
    actual_outcome={"success": True, "duration_s": 5.2}
)
```

---

## UnifiedOrchestrator

### Import
```python
from core.unified_orchestrator import (
    OrchestrationMode,
    OrchestrationStep,
    OrchestrationContext
)
```

### Goal-Driven Orchestration
```python
result = await hub.unified_orchestrator.orchestrate_goal(
    goal="Implement user authentication system",
    priority=0.8,
    constraints={"max_duration_s": 3600},
    dry_run=False  # Set True to plan without executing
)
print(f"Status: {result.status}")
print(f"Steps: {len(result.step_results)}")
print(f"Duration: {result.overall_duration_s}s")
```

### Workflow Orchestration
```python
steps = [
    OrchestrationStep(
        step_id="validate",
        action=validate_input,
        required_capabilities=["validation"],
        timeout_s=60.0,
        retry_policy={"max_retries": 3}
    ),
    OrchestrationStep(
        step_id="process",
        action=process_data,
        dependencies=["validate"],
        continue_on_error=False
    ),
    OrchestrationStep(
        step_id="notify",
        action=send_notification,
        dependencies=["process"]
    )
]

result = await hub.unified_orchestrator.orchestrate_workflow(
    workflow_id="user-registration",
    steps=steps,
    correlation_id="req-456"
)
```

### Async Task Orchestration
```python
context = OrchestrationContext(
    orchestration_id="batch-processing",
    mode=OrchestrationMode.TASK_ASYNC,
    steps=[step1, step2, step3]  # Executed in parallel
)
result = await hub.unified_orchestrator.orchestrate(context)
```

### Domain-Specific Orchestration
```python
context = OrchestrationContext(
    orchestration_id="game-automation",
    mode=OrchestrationMode.DOMAIN_SPECIFIC,
    parameters={"domain": "game"},
    steps=game_steps
)
result = await hub.unified_orchestrator.orchestrate(context)
```

### Resilience Patterns

All workflow steps automatically get:
- **Circuit Breaker**: Prevents cascading failures
- **Bulkhead**: Resource isolation with concurrency limits
- **Retry**: Exponential backoff with configurable max attempts
- **Timeout**: Per-step timeout enforcement

Configure per step:
```python
step = OrchestrationStep(
    step_id="api-call",
    action=call_external_api,
    timeout_s=30.0,
    retry_policy={
        "max_retries": 3,
        "backoff_multiplier": 2  # 1s, 2s, 4s
    },
    continue_on_error=True  # Don't fail entire workflow
)
```

---

## Configuration

### Environment Variables

#### UnifiedIntelligence:
```bash
# None currently - uses in-code defaults
# Future: AAS_INTELLIGENCE_CONFIDENCE_THRESHOLD=0.7
```

#### UnifiedOrchestrator:
```bash
# None currently - uses in-code defaults
# Future: AAS_ORCHESTRATOR_MAX_CONCURRENT=50
```

#### Meta-Learning Integration:
```bash
AAS_META_LEARNING_INTERVAL=300  # Seconds between intelligence aggregation
```

### In-Code Configuration

#### UnifiedIntelligence:
```python
intel = hub.unified_intelligence
intel.confidence_threshold = 0.75  # Default: 0.7
intel.consensus_threshold = 0.65   # Default: 0.6
intel.insight_buffer_size = 2000   # Default: 1000
intel.learning_rate = 0.15         # Default: 0.1
```

#### UnifiedOrchestrator:
```python
orch = hub.unified_orchestrator
orch.default_timeout_s = 600       # Default: 300
orch.max_retries = 5               # Default: 3
orch.max_concurrent_orchestrations = 100  # Default: 50
```

---

## Integration Points

### Plugin Integration
```python
# Plugins report insights to unified intelligence
insight = Insight(
    source=IntelligenceSource.PLUGIN,
    component_id=plugin_id,
    insight_type="capability_usage",
    data={"calls": 42, "avg_latency_ms": 120},
    confidence=0.9
)
await hub.unified_intelligence.collect_insight(insight)
```

### Agent Integration
```python
# Agents report task outcomes
insight = Insight(
    source=IntelligenceSource.AGENT,
    component_id=agent_id,
    insight_type="task_completion",
    data={"task_id": "T-123", "success": True, "duration_s": 5.2},
    confidence=1.0
)
await hub.unified_intelligence.collect_insight(insight)
```

### Task Manager Integration
```python
# Use orchestrator for task implementation
result = await hub.unified_orchestrator.orchestrate_goal(
    goal=f"Implement task {task_id}",
    priority=task.priority,
    constraints={"deadline": task.deadline}
)
```

---

## Common Patterns

### Intelligence-Driven Orchestration
```python
# 1. Collect insights
await hub.unified_intelligence.collect_insight(system_metrics_insight)

# 2. Make decision
decision = await hub.unified_intelligence.make_decision(
    DecisionContext(
        decision_id=str(uuid.uuid4()),
        decision_type=DecisionType.WORKFLOW_OPTIMIZATION,
        parameters={"current_load": 0.8}
    )
)

# 3. Execute optimized workflow based on decision
steps = create_steps_from_decision(decision)
result = await hub.unified_orchestrator.orchestrate_workflow(
    workflow_id=f"optimized-{uuid.uuid4()}",
    steps=steps
)

# 4. Learn from outcome
await hub.unified_intelligence.learn_from_outcome(
    decision.decision_id,
    {"success": result.status == "success"}
)
```

### Predictive Orchestration
```python
# Predict resource requirements before orchestration
predictions = await hub.unified_intelligence.predict_outcome({
    "workflow_type": "data_processing",
    "input_size_mb": 500
})

# Adjust orchestration based on predictions
if predictions['resource_requirements']['cpu'] > 0.8:
    # Use async mode to parallelize
    mode = OrchestrationMode.TASK_ASYNC
else:
    # Use workflow mode for sequential execution
    mode = OrchestrationMode.WORKFLOW

context = OrchestrationContext(
    orchestration_id=str(uuid.uuid4()),
    mode=mode,
    steps=steps
)
result = await hub.unified_orchestrator.orchestrate(context)
```

---

## Testing

Run verification test:
```bash
python test_unified_systems.py
```

Expected output:
```
============================================================
UNIFIED SYSTEMS VERIFICATION TEST
============================================================

🧠 Testing UnifiedIntelligence...
✅ UnifiedIntelligence accessible via hub
✅ Collected insight from plugin
✅ Aggregated 1 insights
✅ Made decision with 0.50 confidence
✅ Generated predictions with 0.50 confidence
🎉 UnifiedIntelligence tests PASSED

🎭 Testing UnifiedOrchestrator...
✅ UnifiedOrchestrator accessible via hub
✅ Goal-driven orchestration: success
✅ Workflow orchestration: success
✅ Async orchestration: success
🎉 UnifiedOrchestrator tests PASSED

✅ ALL TESTS PASSED
```

---

## Migration from Old Systems

### From SwarmIntelligenceEngine:
```python
# OLD
from core.hive_core import SwarmIntelligenceEngine
engine = SwarmIntelligenceEngine(hub)
await engine.collect_insight(...)

# NEW
insight = Insight(...)
await hub.unified_intelligence.collect_insight(insight)
```

### From MasterOrchestrator:
```python
# OLD
from core.automation.master_orchestrator import MasterOrchestrator
orch = MasterOrchestrator(hub)
result = await orch.run_goal(goal, ...)

# NEW
result = await hub.unified_orchestrator.orchestrate_goal(goal, ...)
```

### From WorkflowOrchestrator:
```python
# OLD
from core.orchestrator import WorkflowOrchestrator
orch = WorkflowOrchestrator(hub)
result = await orch.run_workflow(workflow_id, steps)

# NEW
result = await hub.unified_orchestrator.orchestrate_workflow(
    workflow_id, steps
)
```

---

## Documentation

- Full documentation: `UNIFIED_SYSTEMS_CONSOLIDATION_COMPLETE_2026_03_09.md`
- Executive summary: `CONSOLIDATION_COMPLETE_SUMMARY_2026_03_09.md`
- This quick reference: `UNIFIED_SYSTEMS_QUICK_REFERENCE.md`

---

## Support

For questions or issues with unified systems:
1. Check full documentation in `UNIFIED_SYSTEMS_CONSOLIDATION_COMPLETE_2026_03_09.md`
2. Run `test_unified_systems.py` to verify setup
3. Check logs for insight aggregation and orchestration events
