"""
UAF Demo: Showcase all features from Phases 1-5

Demonstrates:
- Basic orchestration (Phase 1)
- Merlin integration (Phase 2)
- Cloud delegates (Phase 3)
- Intelligent caching (Phase 4)
- Multi-agent workflows (Phase 5.1)
"""

from uaf.orchestrator import UnifiedAgentOrchestrator, AgentRequest
from uaf.workflows import WorkflowEngine, WorkflowTask, WorkflowConfig
from uaf.workflows import create_research_workflow, create_content_pipeline
import time


def print_section(title: str):
    """Print a section header."""
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}\n")


def demo_basic_orchestration():
    """Demo Phase 1: Basic orchestration."""
    print_section("Phase 1: Basic Orchestration")
    
    orchestrator = UnifiedAgentOrchestrator(
        enable_caching=False,
        enable_lmstudio=False,
        enable_opencode=False,
    )
    
    request = AgentRequest(
        task_type="code",
        description="Write a Python function to calculate factorial"
    )
    
    result = orchestrator.execute(request)
    print(f"✅ Task executed: {result.ok}")
    print(f"⏱️  Latency: {result.elapsed_ms:.2f}ms")
    print(f"📄 Output preview: {str(result.output)[:100]}...")


def demo_cloud_delegates():
    """Demo Phase 3: Cloud delegate integration."""
    print_section("Phase 3: Cloud Delegate Integration")
    
    orchestrator = UnifiedAgentOrchestrator(
        enable_cloud=True,  # Enable cloud APIs
        enable_lmstudio=False,
        enable_opencode=False,
        cloud_config={
            "openai": {"enabled": True, "model": "gpt-4o-mini"},
            "anthropic": {"enabled": True, "model": "claude-3-5-sonnet-20241022"},
            "gemini": {"enabled": True, "model": "gemini-1.5-flash"}
        }
    )
    
    request = AgentRequest(
        task_type="chat",
        description="Explain quantum computing in one sentence"
    )
    
    result = orchestrator.execute(request)
    print(f"✅ Cloud delegate used: {result.metadata.get('source', 'stub')}")
    print(f"💰 Cost: ${result.metadata.get('cost_usd', 0.0):.4f}")
    print(f"📊 Delegates available: {orchestrator.get_metrics()['delegates_count']}")


def demo_intelligent_caching():
    """Demo Phase 4: Intelligent caching."""
    print_section("Phase 4: Intelligent Caching")
    
    orchestrator = UnifiedAgentOrchestrator(
        enable_caching=True,  # Enable caching
        cache_max_entries=1000,
        cache_ttl_seconds=3600,
        enable_lmstudio=False,
        enable_opencode=False,
    )
    
    request = AgentRequest(
        task_type="code",
        description="Write a Python hello world function"
    )
    
    # First execution
    start = time.time()
    result1 = orchestrator.execute(request)
    latency1 = (time.time() - start) * 1000
    
    # Second execution (should hit cache)
    start = time.time()
    result2 = orchestrator.execute(request)
    latency2 = (time.time() - start) * 1000
    
    print(f"First request: {latency1:.2f}ms")
    print(f"Second request (cached): {latency2:.2f}ms")
    print(f"⚡ Speedup: {latency1/latency2:.1f}x faster")
    
    # Cache stats
    stats = orchestrator.get_cache_stats()
    print(f"\n📊 Cache Stats:")
    print(f"   Hit Rate: {stats['hit_rate_percent']:.1f}%")
    print(f"   Total Entries: {stats['total_entries']}")
    print(f"   Cost Savings: ${stats['cost_savings_usd']:.4f}")


def demo_sequential_workflow():
    """Demo Phase 5.1: Sequential workflow."""
    print_section("Phase 5.1: Sequential Workflow")
    
    orchestrator = UnifiedAgentOrchestrator(
        enable_caching=False,
        enable_lmstudio=False,
        enable_opencode=False,
    )
    
    engine = WorkflowEngine(orchestrator)
    
    tasks = [
        WorkflowTask(
            id="step1",
            description="Create an outline for a blog post about AI",
            task_type="chat"
        ),
        WorkflowTask(
            id="step2",
            description="Expand the outline into a draft",
            task_type="chat"
        ),
        WorkflowTask(
            id="step3",
            description="Polish the draft",
            task_type="chat"
        ),
    ]
    
    result = engine.execute_sequential(tasks, pass_results=True)
    
    print(f"✅ Workflow status: {result.status.value}")
    print(f"📊 Tasks completed: {result.success_count}/{len(tasks)}")
    print(f"⏱️  Total time: {result.total_elapsed_ms:.2f}ms")
    
    for task in tasks:
        print(f"   {task.id}: {task.status.value} ({task.elapsed_ms:.2f}ms)")
    
    engine.close()


def demo_parallel_workflow():
    """Demo Phase 5.1: Parallel workflow."""
    print_section("Phase 5.1: Parallel Workflow")
    
    orchestrator = UnifiedAgentOrchestrator(
        enable_caching=False,
        enable_lmstudio=False,
        enable_opencode=False,
    )
    
    engine = WorkflowEngine(orchestrator, WorkflowConfig(max_parallel=3))
    
    # Research multiple topics in parallel
    topics = ["Artificial Intelligence", "Blockchain", "Quantum Computing"]
    tasks = create_research_workflow(topics)
    
    start = time.time()
    result = engine.execute_parallel(tasks)
    total_time = (time.time() - start) * 1000
    
    print(f"✅ Parallel execution complete")
    print(f"📊 Tasks: {result.success_count}/{len(tasks)}")
    print(f"⏱️  Total time: {total_time:.2f}ms")
    
    # Calculate speedup vs sequential
    sequential_estimate = sum(t.elapsed_ms for t in tasks)
    speedup = sequential_estimate / total_time
    print(f"⚡ Estimated speedup: {speedup:.1f}x vs sequential")
    
    engine.close()


def demo_dag_workflow():
    """Demo Phase 5.1: DAG workflow with dependencies."""
    print_section("Phase 5.1: DAG Workflow")
    
    orchestrator = UnifiedAgentOrchestrator(
        enable_caching=False,
        enable_lmstudio=False,
        enable_opencode=False,
    )
    
    engine = WorkflowEngine(orchestrator)
    
    tasks = [
        WorkflowTask(
            id="gather_data",
            description="Gather data about Python programming",
            task_type="research"
        ),
        WorkflowTask(
            id="analyze_data",
            description="Analyze the gathered data",
            task_type="code",
            depends_on=["gather_data"]
        ),
        WorkflowTask(
            id="visualize",
            description="Create visualization code",
            task_type="code",
            depends_on=["analyze_data"]
        ),
        WorkflowTask(
            id="summarize",
            description="Summarize findings",
            task_type="chat",
            depends_on=["analyze_data"]
        ),
        WorkflowTask(
            id="final_report",
            description="Create final report",
            task_type="chat",
            depends_on=["visualize", "summarize"]
        ),
    ]
    
    result = engine.execute_dag(tasks)
    
    print(f"✅ DAG execution complete")
    print(f"📊 Status: {result.status.value}")
    print(f"⏱️  Total time: {result.total_elapsed_ms:.2f}ms")
    
    print("\nExecution order:")
    sorted_tasks = sorted(tasks, key=lambda t: t.start_time or 0)
    for task in sorted_tasks:
        deps = f" (after {', '.join(task.depends_on)})" if task.depends_on else ""
        print(f"   {task.id}{deps}: {task.status.value}")
    
    engine.close()


def demo_complete_system():
    """Demo complete system with all features."""
    print_section("Complete System Demo")
    
    orchestrator = UnifiedAgentOrchestrator(
        enable_caching=True,      # Phase 4
        enable_lmstudio=True,     # Phase 1
        enable_opencode=True,     # Phase 1
        enable_cloud=True,        # Phase 3
        cache_max_entries=5000,
        cache_ttl_seconds=7200,
        cloud_config={
            "openai": {"enabled": True},
            "anthropic": {"enabled": True},
            "gemini": {"enabled": True}
        }
    )
    
    print("🚀 UAF System initialized with:")
    print("   ✅ Local model support (LM Studio)")
    print("   ✅ OpenCode fallback adapter")
    print("   ✅ Cloud APIs (OpenAI, Anthropic, Gemini)")
    print("   ✅ Intelligent caching (5000 entries, 2hr TTL)")
    print("   ✅ Multi-agent workflows")
    
    metrics = orchestrator.get_metrics()
    print(f"\n📊 System Status:")
    print(f"   Delegates: {metrics['delegates_count']}")
    print(f"   Requests: {metrics['requests']}")
    print(f"   Success Rate: {metrics['success_rate_percent']:.1f}%")
    
    cache_stats = orchestrator.get_cache_stats()
    if cache_stats:
        print(f"\n💾 Cache Status:")
        print(f"   Entries: {cache_stats['total_entries']}/{cache_stats['max_entries']}")
        print(f"   Hit Rate: {cache_stats['hit_rate_percent']:.1f}%")
    
    print("\n✅ System ready for production workloads!")


def main():
    """Run all demos."""
    print("\n" + "="*60)
    print("  UAF COMPLETE SYSTEM DEMO")
    print("  Phases 1-5 Feature Showcase")
    print("="*60)
    
    try:
        demo_basic_orchestration()
        demo_cloud_delegates()
        demo_intelligent_caching()
        demo_sequential_workflow()
        demo_parallel_workflow()
        demo_dag_workflow()
        demo_complete_system()
        
        print_section("Demo Complete!")
        print("✅ All features demonstrated successfully")
        print("\n📚 Next steps:")
        print("   1. Review docs/PHASE_*_COMPLETION_REPORT.md")
        print("   2. Check examples/ for more usage patterns")
        print("   3. Access dashboard: http://localhost:8000/uaf/dashboard")
        print("   4. Run full test suite: pytest tests/")
        
    except Exception as e:
        print(f"\n❌ Demo error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
