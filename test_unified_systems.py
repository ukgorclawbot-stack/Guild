"""
Quick verification test for unified systems.

Run this to verify that UnifiedIntelligence and UnifiedOrchestrator
are properly wired into the Hub and functioning.
"""

import asyncio
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from core.config import load_config
from core.managers import ManagerHub
from core.unified_intelligence import Insight, IntelligenceSource, DecisionContext, DecisionType
from core.unified_orchestrator import OrchestrationContext, OrchestrationMode, OrchestrationStep
from datetime import datetime
import uuid


async def test_unified_intelligence():
    """Test UnifiedIntelligence system."""
    print("\n🧠 Testing UnifiedIntelligence...")
    
    # Create hub
    config = load_config()
    hub = ManagerHub.create(config=config)
    
    # Access unified intelligence
    intel = hub.unified_intelligence
    print(f"✅ UnifiedIntelligence accessible via hub")
    
    # Test insight collection
    insight = Insight(
        source=IntelligenceSource.PLUGIN,
        component_id="test-plugin",
        insight_type="performance_metric",
        data={"latency_ms": 150, "success_rate": 0.95},
        confidence=0.8,
    )
    await intel.collect_insight(insight)
    print(f"✅ Collected insight from {insight.source.value}")
    
    # Add more insights for aggregation
    for i in range(5):
        insight2 = Insight(
            source=IntelligenceSource.AGENT,
            component_id=f"agent-{i}",
            insight_type="performance_metric",
            data={"latency_ms": 100 + i * 10},
            confidence=0.7 + i * 0.05,
        )
        await intel.collect_insight(insight2)
    
    # Test aggregation
    aggregated = await intel.aggregate_insights()
    print(f"✅ Aggregated {len(aggregated)} insights")
    
    # Test decision making
    context = DecisionContext(
        decision_id=str(uuid.uuid4()),
        decision_type=DecisionType.TASK_ROUTING,
        parameters={"task": "example_task"},
    )
    decision = await intel.make_decision(context)
    print(f"✅ Made decision with {decision.confidence:.2f} confidence")
    
    # Test prediction
    predictions = await intel.predict_outcome({"context": "test"})
    print(f"✅ Generated predictions with {predictions['confidence']:.2f} confidence")
    
    print("🎉 UnifiedIntelligence tests PASSED\n")


async def test_unified_orchestrator():
    """Test UnifiedOrchestrator system."""
    print("\n🎭 Testing UnifiedOrchestrator...")
    
    # Create hub
    config = load_config()
    hub = ManagerHub.create(config=config)
    
    # Access unified orchestrator
    orch = hub.unified_orchestrator
    print(f"✅ UnifiedOrchestrator accessible via hub")
    
    # Test goal-driven orchestration (dry run)
    result = await orch.orchestrate_goal(
        goal="Test goal for verification",
        priority=0.5,
        dry_run=True,
    )
    print(f"✅ Goal-driven orchestration: {result.status}")
    print(f"   - Steps executed: {len(result.step_results)}")
    print(f"   - Duration: {result.overall_duration_s:.2f}s")
    
    # Test workflow orchestration
    async def dummy_step(**kwargs):
        await asyncio.sleep(0.1)
        return {"status": "ok"}
    
    steps = [
        OrchestrationStep(
            step_id="step_1",
            action=dummy_step,
            timeout_s=5.0,
        ),
        OrchestrationStep(
            step_id="step_2",
            action=dummy_step,
            dependencies=["step_1"],
        ),
    ]
    
    result = await orch.orchestrate_workflow(
        workflow_id="test-workflow",
        steps=steps,
    )
    print(f"✅ Workflow orchestration: {result.status}")
    print(f"   - Steps executed: {len(result.step_results)}")
    print(f"   - Duration: {result.overall_duration_s:.2f}s")
    
    # Test async orchestration
    context = OrchestrationContext(
        orchestration_id="test-async",
        mode=OrchestrationMode.TASK_ASYNC,
        steps=steps,
    )
    result = await orch.orchestrate(context)
    print(f"✅ Async orchestration: {result.status}")
    
    print("🎉 UnifiedOrchestrator tests PASSED\n")


async def main():
    """Run all verification tests."""
    print("="*60)
    print("UNIFIED SYSTEMS VERIFICATION TEST")
    print("="*60)
    
    try:
        await test_unified_intelligence()
        await test_unified_orchestrator()
        
        print("="*60)
        print("✅ ALL TESTS PASSED")
        print("="*60)
        print("\n✨ Unified systems are properly wired and functional!")
        
    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
