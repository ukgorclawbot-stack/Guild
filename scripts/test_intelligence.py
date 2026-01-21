#!/usr/bin/env python3
"""
Test Intelligence Coordinator

This script demonstrates the new intelligent task claiming capabilities.
"""

import sys
import asyncio
from pathlib import Path

# Add project root to path
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from core.managers import ManagerHub
from loguru import logger
import json


def print_intelligence_report(report: dict):
    """Pretty print the intelligence report."""
    print("\n" + "="*60)
    print("🧠 INTELLIGENCE REPORT")
    print("="*60)
    
    print(f"📅 Timestamp: {report.get('timestamp', 'N/A')}")
    print(f"🤖 Requesting Agent: {report.get('requesting_agent', 'N/A')}")
    print(f"🎯 Confidence: {report.get('confidence', 0.0):.2f}")
    
    if report.get('fallback_used'):
        print("⚠️  Fallback Used: Intelligence coordinator not available")
    
    analysis = report.get('analysis_performed', [])
    if analysis:
        print(f"\n🔍 Analysis Performed:")
        for item in analysis:
            print(f"  • {item}")
    
    recommendations = report.get('recommendations', [])
    if recommendations:
        print(f"\n💡 Recommendations:")
        for rec in recommendations:
            print(f"  • {rec.get('type', 'unknown')}: {rec.get('message', 'N/A')}")
            print(f"    Confidence: {rec.get('confidence', 0.0):.2f}")
    
    task_intel = report.get('task_intelligence')
    if task_intel:
        print(f"\n📋 Task Intelligence:")
        print(f"  • Complexity: {task_intel.get('complexity', 0.0):.2f}")
        print(f"  • Recommended Agent: {task_intel.get('recommended_agent', 'N/A')}")
        print(f"  • Required Capabilities: {', '.join(task_intel.get('required_capabilities', []))}")
    
    agent_intel = report.get('agent_intelligence')
    if agent_intel:
        print(f"\n🤖 Agent Intelligence:")
        print(f"  • Current Workload: {agent_intel.get('workload', 0)}")
        print(f"  • Success Rate: {agent_intel.get('success_rate', 0.0):.2f}")
        print(f"  • Availability: {agent_intel.get('availability', 0.0):.2f}")
        print(f"  • Specializations: {', '.join(agent_intel.get('specializations', []))}")
    
    if report.get('error'):
        print(f"\n❌ Error: {report['error']}")
    
    print("="*60)


def test_intelligent_claiming():
    """Test the intelligent task claiming system."""
    print("🚀 Testing Intelligent Task Claiming System")
    print("-" * 50)
    
    try:
        # Initialize the hub
        print("📡 Initializing ManagerHub...")
        hub = ManagerHub.create()
        
        # Check if intelligence coordinator is available
        if hasattr(hub, 'intelligence'):
            print("✅ Intelligence Coordinator available")
        else:
            print("❌ Intelligence Coordinator not available")
            return
        
        # Check if collaboration manager is available
        if hasattr(hub, 'collaboration'):
            print("✅ Collaboration Manager available")
            
            # Check in a test agent
            try:
                session_id = hub.collaboration.check_in(
                    agent_name="Test Agent",
                    agent_version="1.0.0"
                )
                print(f"✅ Test agent checked in: {session_id}")
            except Exception as e:
                print(f"⚠️  Could not check in test agent: {e}")
        else:
            print("❌ Collaboration Manager not available")
        
        # Check if knowledge manager is available
        if hasattr(hub, 'knowledge'):
            print("✅ Knowledge Manager available")
        else:
            print("❌ Knowledge Manager not available")
        
        # Test intelligent task claiming
        print("\n🎯 Testing intelligent task claiming...")
        
        # Test 1: Claim next available task
        print("\n--- Test 1: Claim next available task ---")
        claimed_task, intelligence_report = hub.tasks.claim_task_intelligently(
            actor_name="GitHub Copilot"
        )
        
        if claimed_task:
            print(f"✅ Successfully claimed task: {claimed_task['id']} - {claimed_task['title']}")
        else:
            print("ℹ️  No tasks available to claim")
        
        print_intelligence_report(intelligence_report)
        
        # Test 2: Try to claim a specific task (if we have one)
        if claimed_task:
            print(f"\n--- Test 2: Try to claim specific task {claimed_task['id']} again ---")
            claimed_task2, intelligence_report2 = hub.tasks.claim_task_intelligently(
                task_id=claimed_task['id'],
                actor_name="Claude"
            )
            
            if claimed_task2:
                print(f"✅ Successfully claimed task: {claimed_task2['id']}")
            else:
                print("ℹ️  Task not available (expected - already claimed)")
            
            print_intelligence_report(intelligence_report2)
        
        print("\n🎉 Intelligence testing completed!")
        
    except Exception as e:
        logger.error(f"Test failed: {e}")
        import traceback
        traceback.print_exc()


def test_knowledge_integration():
    """Test knowledge manager integration."""
    print("\n🧠 Testing Knowledge Manager Integration")
    print("-" * 50)
    
    try:
        hub = ManagerHub.create()
        
        if not hasattr(hub, 'knowledge'):
            print("❌ Knowledge Manager not available")
            return
        
        # Test adding some sample patterns
        print("📝 Adding sample error patterns...")
        
        hub.knowledge.add_error_pattern(
            error_message="ImportError: No module named 'requests'",
            solution="Install requests: pip install requests",
            task_id="TEST-001"
        )
        
        hub.knowledge.add_error_pattern(
            error_message="TypeError: 'NoneType' object is not subscriptable",
            solution="Check for None values before accessing attributes",
            task_id="TEST-002"
        )
        
        print("✅ Sample patterns added")
        
        # Test searching for solutions
        print("\n🔍 Testing solution search...")
        solutions = hub.knowledge.find_solutions("ImportError module", limit=3)
        
        print(f"Found {len(solutions)} solutions:")
        for i, solution in enumerate(solutions, 1):
            print(f"  {i}. {solution.get('content', 'N/A')[:100]}...")
        
        print("✅ Knowledge integration test completed")
        
    except Exception as e:
        logger.error(f"Knowledge test failed: {e}")
        import traceback
        traceback.print_exc()


def main():
    """Main test function."""
    print("🧪 AAS Intelligence System Test Suite")
    print("=" * 60)
    
    # Test 1: Basic intelligent claiming
    test_intelligent_claiming()
    
    # Test 2: Knowledge integration
    test_knowledge_integration()
    
    print("\n✨ All tests completed!")


if __name__ == "__main__":
    main()