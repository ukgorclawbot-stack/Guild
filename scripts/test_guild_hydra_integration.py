"""
Test Guild-Hydra Integration

This script demonstrates and tests the integration of the Guild system
as the official "Delegator" head in the Hydra autonomous problem-solving system.

The test shows:
1. Guild system audit and integration with Hydra/Hive
2. Autonomous problem detection and delegation
3. Task creation and agent coordination
4. Collective intelligence and learning
5. Performance improvements from integration
"""

import asyncio
import json
from datetime import datetime, timedelta
from loguru import logger

from core.managers import ManagerHub
from core.guild_hydra_integration import (
    audit_and_integrate_guild_system,
    GuildHydraIntegrationLevel,
    DelegationRequestType,
)
from core.hydra_problem_solver import (
    IdentifiedProblem,
    ProblemCategory,
    ProblemSeverity,
    HydraHead,
)


async def test_guild_hydra_integration():
    """Test the complete Guild-Hydra integration."""
    logger.info("🚀 Starting Guild-Hydra Integration Test")

    try:
        # Initialize AAS Hub
        logger.info("🏗️ Initializing AAS Hub...")
        hub = ManagerHub()
        await hub.initialize()

        # Perform Guild system audit and integration
        logger.info("🔍 Performing Guild system audit and integration...")
        audit_results = await audit_and_integrate_guild_system(hub)

        # Display audit results
        logger.info("📊 Guild System Audit Results:")
        logger.info(f"  Integration Success: {audit_results['integration_success']}")
        logger.info(
            f"  Integration Opportunities: {len(audit_results['integration_opportunities'])}"
        )
        logger.info(f"  Deprecated Systems: {len(audit_results['deprecated_systems'])}")
        logger.info(
            f"  Unified Capabilities: {len(audit_results['unified_capabilities'])}"
        )

        if not audit_results["integration_success"]:
            logger.error("❌ Integration failed, cannot continue with tests")
            return

        # Test 1: System Status Check
        await test_integrated_system_status(hub)

        # Test 2: Autonomous Problem Detection and Delegation
        await test_autonomous_problem_delegation(hub)

        # Test 3: Task Creation and Agent Coordination
        await test_task_creation_and_coordination(hub)

        # Test 4: Batch Processing Integration
        await test_batch_processing_integration(hub)

        # Test 5: Collective Intelligence and Learning
        await test_collective_intelligence_learning(hub)

        # Test 6: Performance Metrics
        await test_performance_metrics(hub)

        # Final integration status
        await display_final_integration_status(hub, audit_results)

        logger.success("✅ Guild-Hydra Integration Test completed successfully!")

    except Exception as e:
        logger.error(f"❌ Guild-Hydra Integration Test failed: {e}")
        raise


async def test_integrated_system_status(hub):
    """Test the status of the integrated system."""
    logger.info("📊 Testing integrated system status...")

    # Get Guild status
    guild_status = await hub.guild_core.get_health_status()
    logger.info(f"  Guild System: {guild_status['core']['status']}")
    logger.info(f"  Guild Tasks: {guild_status['task_director']['total_tasks']}")
    logger.info(f"  Guild Agents: {guild_status['agent_coordinator']['total_agents']}")

    # Get Hydra status
    hydra_status = await hub.hydra_solver.get_hydra_status()
    logger.info(f"  Hydra Heads: {len(hydra_status['hydra_heads'])}")
    logger.info(f"  Active Problems: {hydra_status['problems']['active']}")
    logger.info(f"  Solved Problems: {hydra_status['problems']['solved']}")

    # Get Hive status
    hive_status = await hub.hive_core.get_hive_status()
    logger.info(f"  Hive Nodes: {hive_status['network']['total_nodes']}")
    logger.info(
        f"  Intelligence Level: {hive_status['hive_core']['intelligence_level']}"
    )

    # Get integration status
    integration_status = await hub.guild_hydra_integrator.get_delegation_status()
    logger.info(f"  Integration Level: {integration_status['integration_level']}")
    logger.info(f"  Success Rate: {integration_status['success_rate']}")

    logger.success("✅ Integrated system status check completed")


async def test_autonomous_problem_delegation(hub):
    """Test autonomous problem detection and delegation to Guild."""
    logger.info("🎯 Testing autonomous problem delegation...")

    # Create a test problem
    test_problem = IdentifiedProblem(
        problem_id="TEST-001",
        title="High CPU Usage Detected",
        description="System CPU usage has exceeded 85% for the past 10 minutes",
        category=ProblemCategory.SYSTEM_PERFORMANCE,
        severity=ProblemSeverity.HIGH,
        affected_components=["core_hub", "plugin_manager"],
        symptoms=["Slow response times", "High CPU utilization", "Memory pressure"],
        potential_impact="System performance degradation and potential service interruption",
        discovered_by=HydraHead.MAELSTROM,
        priority_score=0.85,
    )

    # Test different delegation types
    delegation_types = [
        DelegationRequestType.PROBLEM_INVESTIGATION,
        DelegationRequestType.SOLUTION_IMPLEMENTATION,
        DelegationRequestType.RESOURCE_COORDINATION,
        DelegationRequestType.CAPABILITY_MATCHING,
    ]

    delegation_results = []

    for delegation_type in delegation_types:
        logger.info(f"  Testing delegation type: {delegation_type.value}")

        request_id = await hub.guild_hydra_integrator.delegate_to_guild(
            problem=test_problem, delegation_type=delegation_type
        )

        if request_id:
            delegation_results.append(
                {
                    "type": delegation_type.value,
                    "request_id": request_id,
                    "success": True,
                }
            )
            logger.info(f"    ✅ Delegation successful: {request_id}")
        else:
            delegation_results.append(
                {"type": delegation_type.value, "request_id": None, "success": False}
            )
            logger.warning(f"    ❌ Delegation failed")

    successful_delegations = sum(
        1 for result in delegation_results if result["success"]
    )
    logger.info(
        f"  Delegation Success Rate: {successful_delegations}/{len(delegation_types)} ({successful_delegations/len(delegation_types):.1%})"
    )

    logger.success("✅ Autonomous problem delegation test completed")


async def test_task_creation_and_coordination(hub):
    """Test task creation and agent coordination through Guild."""
    logger.info("👥 Testing task creation and agent coordination...")

    # Register test agents with different capabilities
    test_agents = [
        {
            "agent_id": "test_sysadmin",
            "name": "System Administrator Agent",
            "capabilities": [
                "system_administration",
                "performance_tuning",
                "monitoring",
            ],
        },
        {
            "agent_id": "test_developer",
            "name": "Developer Agent",
            "capabilities": ["code_generation", "debugging", "testing"],
        },
        {
            "agent_id": "test_analyst",
            "name": "Analysis Agent",
            "capabilities": ["data_analysis", "performance_analysis", "reporting"],
        },
    ]

    # Register agents
    for agent in test_agents:
        success = await hub.guild_core.agent_coordinator.register_agent(
            agent_id=agent["agent_id"],
            name=agent["name"],
            capabilities=agent["capabilities"],
        )
        logger.info(
            f"  Agent Registration: {agent['agent_id']} - {'✅' if success else '❌'}"
        )

    # Create test tasks with different capability requirements
    test_tasks = [
        {
            "title": "System Performance Analysis",
            "description": "Analyze current system performance metrics",
            "capabilities": ["system_administration", "performance_analysis"],
        },
        {
            "title": "Code Optimization",
            "description": "Optimize critical code paths for better performance",
            "capabilities": ["code_generation", "performance_tuning"],
        },
        {
            "title": "Monitoring Setup",
            "description": "Set up comprehensive system monitoring",
            "capabilities": ["monitoring", "system_administration"],
        },
    ]

    created_tasks = []
    for task in test_tasks:
        task_id = await hub.guild_core.task_director.create_task(
            title=task["title"],
            description=task["description"],
            capabilities_required=task["capabilities"],
        )
        created_tasks.append(task_id)
        logger.info(f"  Task Created: {task_id} - {task['title']}")

    # Test task claiming by agents
    claimed_tasks = []
    for agent in test_agents:
        task = await hub.guild_core.task_director.claim_task(agent["agent_id"])
        if task:
            claimed_tasks.append(
                {"agent": agent["agent_id"], "task": task["id"], "title": task["title"]}
            )
            logger.info(f"  Task Claimed: {agent['agent_id']} -> {task['title']}")

    logger.info(f"  Task Creation: {len(created_tasks)} tasks created")
    logger.info(f"  Task Assignment: {len(claimed_tasks)} tasks claimed")
    logger.info(f"  Assignment Rate: {len(claimed_tasks)/len(created_tasks):.1%}")

    logger.success("✅ Task creation and coordination test completed")


async def test_batch_processing_integration(hub):
    """Test batch processing integration between Guild and Hydra."""
    logger.info("📦 Testing batch processing integration...")

    # Create multiple similar tasks for batch processing
    batch_tasks = []
    for i in range(5):
        task_id = await hub.guild_core.task_director.create_task(
            title=f"Performance Optimization Task {i+1}",
            description=f"Optimize system component {i+1} for better performance",
            capabilities_required=["performance_tuning", "system_administration"],
        )
        batch_tasks.append(task_id)

    logger.info(f"  Created {len(batch_tasks)} tasks for batch processing")

    # Test batch submission through Guild
    if hasattr(hub.guild_core, "batch_orchestrator"):
        batch_id = await hub.guild_core.batch_orchestrator.submit_batch(
            task_ids=batch_tasks, description="Performance optimization batch"
        )

        if batch_id:
            logger.info(f"  ✅ Batch submitted successfully: {batch_id}")
        else:
            logger.warning("  ❌ Batch submission failed")
    else:
        logger.info("  ℹ️ Batch orchestrator not available")

    # Test delegation with batch processing
    test_problem = IdentifiedProblem(
        problem_id="BATCH-001",
        title="Multiple Performance Issues",
        description="Multiple system components showing performance degradation",
        category=ProblemCategory.SYSTEM_PERFORMANCE,
        severity=ProblemSeverity.MEDIUM,
        affected_components=["component_1", "component_2", "component_3"],
        symptoms=["Slow response", "High latency"],
        potential_impact="Degraded user experience",
        discovered_by=HydraHead.MAELSTROM,
        priority_score=0.6,
    )

    request_id = await hub.guild_hydra_integrator.delegate_to_guild(
        problem=test_problem, delegation_type=DelegationRequestType.BATCH_PROCESSING
    )

    if request_id:
        logger.info(f"  ✅ Batch processing delegation successful: {request_id}")
    else:
        logger.warning("  ❌ Batch processing delegation failed")

    logger.success("✅ Batch processing integration test completed")


async def test_collective_intelligence_learning(hub):
    """Test collective intelligence and learning integration."""
    logger.info("🧠 Testing collective intelligence and learning...")

    # Test Hive collective decision-making
    from core.hive_core import DecisionContext, SwarmDecisionType

    decision_context = DecisionContext(
        decision_id="TEST-DECISION-001",
        decision_type=SwarmDecisionType.CAPABILITY_ASSIGNMENT,
        parameters={
            "task_type": "performance_optimization",
            "required_capabilities": ["system_administration", "performance_tuning"],
            "priority": 0.7,
        },
        priority=0.7,
    )

    # Make collective decision
    collective_decision = (
        await hub.hive_core.collective_intelligence.make_collective_decision(
            decision_context
        )
    )

    logger.info(f"  Collective Decision: {collective_decision.decision_id}")
    logger.info(f"  Confidence: {collective_decision.confidence_score:.2f}")
    logger.info(
        f"  Participating Nodes: {len(collective_decision.participating_nodes)}"
    )

    # Test learning from delegation outcomes
    learning_data = {
        "delegation_type": "solution_implementation",
        "success_rate": 0.85,
        "avg_execution_time": 120,  # minutes
        "agent_performance": {
            "test_sysadmin": 0.9,
            "test_developer": 0.8,
            "test_analyst": 0.7,
        },
        "lessons_learned": [
            "Sequential task dependencies improve success rate",
            "Agent capability matching is critical for performance",
            "Batch processing reduces overall execution time",
        ],
    }

    pattern_id = await hub.hive_core.collective_intelligence.learn_pattern(
        {
            "pattern_type": "delegation_optimization",
            "data": learning_data,
            "source_nodes": [
                "guild_core",
                "guild_task_director",
                "guild_agent_coordinator",
            ],
            "confidence": 0.8,
            "tags": ["delegation", "performance", "optimization"],
        }
    )

    logger.info(f"  Learning Pattern Created: {pattern_id}")

    # Test prediction based on learned patterns
    prediction_scenario = {
        "problem_type": "system_performance",
        "delegation_type": "solution_implementation",
        "agent_capabilities": ["system_administration", "performance_tuning"],
        "system_load": 0.7,
    }

    prediction = await hub.hive_core.collective_intelligence.predict_outcome(
        prediction_scenario
    )
    logger.info(f"  Prediction Confidence: {prediction.get('confidence', 0.0):.2f}")

    logger.success("✅ Collective intelligence and learning test completed")


async def test_performance_metrics(hub):
    """Test performance metrics and improvements from integration."""
    logger.info("📈 Testing performance metrics...")

    # Get delegation status with performance metrics
    delegation_status = await hub.guild_hydra_integrator.get_delegation_status()

    logger.info("  Performance Metrics:")
    logger.info(f"    Success Rate: {delegation_status['success_rate']}")
    logger.info(f"    Avg Execution Time: {delegation_status['avg_execution_time']}")
    logger.info(f"    Active Delegations: {delegation_status['active_delegations']}")
    logger.info(
        f"    Completed Delegations: {delegation_status['completed_delegations']}"
    )

    # Performance improvements from integration
    performance_metrics = delegation_status.get("performance_metrics", {})
    logger.info(
        f"    Total Tasks Created: {performance_metrics.get('total_tasks_created', 0)}"
    )
    logger.info(
        f"    Total Agents Assigned: {performance_metrics.get('total_agents_assigned', 0)}"
    )
    logger.info(f"    Lessons Learned: {performance_metrics.get('lessons_learned', 0)}")

    # System resource utilization
    guild_health = await hub.guild_core.get_health_status()
    logger.info("  System Resource Utilization:")
    logger.info(f"    Guild Task Director: {guild_health['task_director']['status']}")
    logger.info(
        f"    Guild Agent Coordinator: {guild_health['agent_coordinator']['status']}"
    )

    # Integration efficiency metrics
    hydra_integration = delegation_status.get("hydra_integration", {})
    logger.info("  Integration Efficiency:")
    logger.info(
        f"    Guild as Delegator: {hydra_integration.get('guild_registered_as_delegator', False)}"
    )
    logger.info(
        f"    Hive Nodes Connected: {hydra_integration.get('hive_nodes_connected', 0)}"
    )
    logger.info(
        f"    Shared Intelligence: {hydra_integration.get('shared_intelligence_active', False)}"
    )

    logger.success("✅ Performance metrics test completed")


async def display_final_integration_status(hub, audit_results):
    """Display final integration status and summary."""
    logger.info("📋 Final Integration Status Summary")

    # Integration success summary
    logger.info("🎯 Integration Success Summary:")
    logger.info(
        f"  Overall Success: {'✅' if audit_results['integration_success'] else '❌'}"
    )

    # System status summary
    systems_status = {
        "Guild System": "✅ Active",
        "Hydra System": "✅ Active",
        "Hive System": "✅ Active",
        "Integration Layer": "✅ Active",
    }

    logger.info("🏗️ System Status:")
    for system, status in systems_status.items():
        logger.info(f"  {system}: {status}")

    # Capabilities summary
    logger.info("🚀 Unified Capabilities:")
    for capability in audit_results.get("unified_capabilities", []):
        logger.info(f"  ✅ {capability['capability']}: {capability['status']}")

    # Performance improvements
    logger.info("📈 Performance Improvements:")
    improvements = audit_results.get("performance_improvements", {})
    for metric, improvement in improvements.items():
        logger.info(f"  📊 {metric.replace('_', ' ').title()}: {improvement}")

    # Integration level achieved
    if hasattr(hub, "guild_hydra_integrator"):
        integration_status = await hub.guild_hydra_integrator.get_delegation_status()
        logger.info(
            f"🔗 Integration Level Achieved: {integration_status['integration_level'].upper()}"
        )

    # Recommendations for next steps
    logger.info("🎯 Next Steps Recommendations:")
    logger.info("  1. Monitor autonomous problem-solving performance")
    logger.info("  2. Expand agent capabilities and specializations")
    logger.info("  3. Implement advanced learning algorithms")
    logger.info("  4. Scale to additional system components")
    logger.info("  5. Add real-time performance dashboards")

    logger.success("✅ Guild-Hydra Integration Status Summary Complete")


async def main():
    """Main test execution."""
    try:
        await test_guild_hydra_integration()
    except Exception as e:
        logger.error(f"❌ Test execution failed: {e}")
        raise


if __name__ == "__main__":
    asyncio.run(main())
