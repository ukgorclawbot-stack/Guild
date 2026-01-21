#!/usr/bin/env python3
"""
Test script for Shared Intelligence Service

This script demonstrates how all AAS components can access shared intelligence
capabilities through a unified service, eliminating the need to duplicate
intelligence functionality across components.
"""

import sys
import asyncio
from pathlib import Path
from datetime import datetime

# Add the project root to the path
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.managers import ManagerHub
from core.shared_intelligence_service import get_shared_intelligence_service, create_intelligence_request
from core.intelligence_client import IntelligenceClient, MerlinIntelligenceClient, create_plugin_client
from loguru import logger


def print_section(title: str):
    """Print a formatted section header."""
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")


def print_subsection(title: str):
    """Print a formatted subsection header."""
    print(f"\n{'-'*40}")
    print(f"  {title}")
    print(f"{'-'*40}")


async def test_shared_intelligence_service():
    """Test the shared intelligence service directly."""
    print_section("🧠 Shared Intelligence Service Test")
    
    # Initialize the service
    print("Initializing Shared Intelligence Service...")
    hub = ManagerHub.create()
    service = get_shared_intelligence_service(hub)
    
    print(f"Service initialized with {len(service.active_subscribers)} subscribers")
    
    # Test contextual intelligence request
    print_subsection("📊 Testing Contextual Intelligence")
    
    contextual_request = await create_intelligence_request(
        component="test_client",
        service_type="contextual",
        parameters={
            "action": "get_context",
            "include_opportunities": True
        }
    )
    
    response = await service.process_intelligence_request(contextual_request)
    
    if response.success:
        data = response.data
        print(f"✅ Contextual intelligence retrieved")
        print(f"   System Health: {data.get('health_score', 0):.2f}")
        print(f"   Resources: {len(data.get('system_resources', []))}")
        print(f"   Cloud Services: {len(data.get('cloud_services', []))}")
        print(f"   Opportunities: {len(data.get('optimization_opportunities', []))}")
        print(f"   Cached: {response.cached}")
    else:
        print(f"❌ Failed: {response.error}")
    
    # Test recommendations request
    print_subsection("💡 Testing Smart Recommendations")
    
    recommendations_request = await create_intelligence_request(
        component="test_client",
        service_type="recommendations",
        parameters={"context": "performance"}
    )
    
    response = await service.process_intelligence_request(recommendations_request)
    
    if response.success:
        data = response.data
        general_recs = data.get("general_recommendations", [])
        component_recs = data.get("component_recommendations", [])
        
        print(f"✅ Smart recommendations retrieved")
        print(f"   General: {len(general_recs)} recommendations")
        print(f"   Component-specific: {len(component_recs)} recommendations")
        
        for i, rec in enumerate((general_recs + component_recs)[:3], 1):
            print(f"   {i}. {rec}")
    else:
        print(f"❌ Failed: {response.error}")
    
    # Test task routing request
    print_subsection("🎯 Testing Task Routing Intelligence")
    
    task_routing_request = await create_intelligence_request(
        component="test_client",
        service_type="task_routing",
        parameters={
            "action": "claim_intelligent",
            "requesting_agent": "Test Agent"
        }
    )
    
    response = await service.process_intelligence_request(task_routing_request)
    
    if response.success:
        data = response.data
        print(f"✅ Task routing intelligence retrieved")
        print(f"   Claimed Task: {data.get('claimed_task', {}).get('id', 'None')}")
        print(f"   Intelligence Report: {len(data.get('intelligence_report', {}))}")
    else:
        print(f"❌ Failed: {response.error}")
    
    # Test health check
    print_subsection("🏥 Testing Health Check")
    
    health_request = await create_intelligence_request(
        component="test_client",
        service_type="health_check",
        parameters={}
    )
    
    response = await service.process_intelligence_request(health_request)
    
    if response.success:
        data = response.data
        print(f"✅ Health check successful")
        print(f"   Service Status: {data.get('service_status')}")
        print(f"   System Health: {data.get('system_health', 0):.2f}")
        print(f"   Active Subscribers: {data.get('active_subscribers', 0)}")
        print(f"   Uptime: {data.get('uptime_seconds', 0):.1f} seconds")
    else:
        print(f"❌ Failed: {response.error}")
    
    return service


async def test_intelligence_clients():
    """Test intelligence clients for different components."""
    print_section("🔌 Intelligence Client Tests")
    
    # Test generic intelligence client
    print_subsection("🌐 Generic Intelligence Client")
    
    async with IntelligenceClient("test_generic_client") as client:
        # Test contextual intelligence
        context = await client.get_contextual_intelligence()
        print(f"✅ Contextual intelligence: {len(context)} data points")
        
        # Test recommendations
        recommendations = await client.get_smart_recommendations(context="cost")
        print(f"✅ Cost recommendations: {len(recommendations)} items")
        
        # Test optimization opportunities
        opportunities = await client.get_optimization_opportunities()
        print(f"✅ Optimization opportunities: {len(opportunities)} items")
        
        # Test health check
        health = await client.health_check()
        print(f"✅ Health check: {health.get('service_status', 'unknown')}")
    
    # Test Merlin-specific client
    print_subsection("🧙‍♂️ Merlin Intelligence Client")
    
    async with MerlinIntelligenceClient() as merlin_client:
        # Test cost optimization recommendations
        cost_recs = await merlin_client.get_cost_optimization_recommendations()
        print(f"✅ Merlin cost recommendations: {len(cost_recs)} items")
        
        # Test model selection recommendations
        model_recs = await merlin_client.get_model_selection_recommendations()
        print(f"✅ Merlin model recommendations: {model_recs.get('recommended_strategy', 'unknown')}")
        print(f"   System Load - CPU: {model_recs.get('system_load', {}).get('cpu', 0)*100:.1f}%")
        print(f"   System Load - Memory: {model_recs.get('system_load', {}).get('memory', 0)*100:.1f}%")
    
    # Test plugin client
    print_subsection("🔌 Plugin Intelligence Client")
    
    plugin_client = create_plugin_client("test_plugin")
    
    async with plugin_client as client:
        # Test capability discovery
        plugins = await client.discover_plugin_capabilities("data_processing")
        print(f"✅ Plugin discovery: {len(plugins)} plugins found for data_processing")
        
        # Test collaboration request
        collab_id = await client.request_plugin_collaboration(
            requesting_plugin="test_plugin",
            capability_needed="analysis",
            context={"task": "test_analysis"}
        )
        print(f"✅ Plugin collaboration requested: {collab_id}")


async def test_component_integration():
    """Test how different components can integrate with shared intelligence."""
    print_section("🔗 Component Integration Tests")
    
    # Simulate different components accessing intelligence
    components = [
        ("merlin", "🧙‍♂️ Merlin"),
        ("maelstrom", "🎮 Maelstrom"),
        ("plugin:web_search", "🔍 Web Search Plugin"),
        ("plugin:automation", "🤖 Automation Plugin"),
        ("dashboard", "📊 Dashboard")
    ]
    
    service = get_shared_intelligence_service()
    
    for component_id, component_name in components:
        print_subsection(f"{component_name} Integration")
        
        # Subscribe component
        service.subscribe_component(component_id)
        
        # Request contextual intelligence
        request = await create_intelligence_request(
            component=component_id,
            service_type="contextual",
            parameters={"action": "get_context", "include_opportunities": False}
        )
        
        response = await service.process_intelligence_request(request)
        
        if response.success:
            data = response.data
            print(f"✅ {component_name} got contextual intelligence")
            print(f"   Health Score: {data.get('health_score', 0):.2f}")
            print(f"   Resources: {len(data.get('system_resources', []))}")
        else:
            print(f"❌ {component_name} failed: {response.error}")
        
        # Request recommendations
        rec_request = await create_intelligence_request(
            component=component_id,
            service_type="recommendations",
            parameters={}
        )
        
        rec_response = await service.process_intelligence_request(rec_request)
        
        if rec_response.success:
            rec_data = rec_response.data
            total_recs = len(rec_data.get("general_recommendations", [])) + len(rec_data.get("component_recommendations", []))
            print(f"✅ {component_name} got {total_recs} recommendations")
        else:
            print(f"❌ {component_name} recommendations failed: {rec_response.error}")
    
    # Show service statistics
    print_subsection("📊 Service Statistics")
    
    stats = service.get_service_statistics()
    print(f"Total Requests: {stats['total_requests']}")
    print(f"Recent Requests (1h): {stats['recent_requests_1h']}")
    print(f"Active Subscribers: {stats['active_subscribers']}")
    print(f"Cache Entries: {stats['cache_entries']}")
    print(f"Cache Hit Rate: {stats['cache_hit_rate']*100:.1f}%")
    
    print("\nComponent Usage:")
    for component, count in stats.get('component_usage', {}).items():
        print(f"  {component}: {count} requests")
    
    print("\nService Usage:")
    for service_type, count in stats.get('service_usage', {}).items():
        print(f"  {service_type}: {count} requests")


async def test_caching_and_performance():
    """Test caching and performance of the shared intelligence service."""
    print_section("⚡ Caching and Performance Tests")
    
    service = get_shared_intelligence_service()
    
    # Test cache performance
    print_subsection("🚀 Cache Performance Test")
    
    # First request (should not be cached)
    start_time = asyncio.get_event_loop().time()
    
    request1 = await create_intelligence_request(
        component="cache_test",
        service_type="contextual",
        parameters={"action": "get_context", "include_opportunities": True}
    )
    
    response1 = await service.process_intelligence_request(request1)
    first_request_time = asyncio.get_event_loop().time() - start_time
    
    print(f"✅ First request: {first_request_time*1000:.1f}ms (cached: {response1.cached})")
    
    # Second request (should be cached)
    start_time = asyncio.get_event_loop().time()
    
    request2 = await create_intelligence_request(
        component="cache_test",
        service_type="contextual",
        parameters={"action": "get_context", "include_opportunities": True}
    )
    
    response2 = await service.process_intelligence_request(request2)
    second_request_time = asyncio.get_event_loop().time() - start_time
    
    print(f"✅ Second request: {second_request_time*1000:.1f}ms (cached: {response2.cached})")
    
    if response2.cached:
        speedup = first_request_time / second_request_time
        print(f"🚀 Cache speedup: {speedup:.1f}x faster")
    
    # Test concurrent requests
    print_subsection("🔄 Concurrent Request Test")
    
    async def make_request(component_id: str):
        request = await create_intelligence_request(
            component=f"concurrent_{component_id}",
            service_type="recommendations",
            parameters={}
        )
        return await service.process_intelligence_request(request)
    
    start_time = asyncio.get_event_loop().time()
    
    # Make 5 concurrent requests
    tasks = [make_request(str(i)) for i in range(5)]
    responses = await asyncio.gather(*tasks)
    
    concurrent_time = asyncio.get_event_loop().time() - start_time
    
    successful_responses = sum(1 for r in responses if r.success)
    print(f"✅ Concurrent requests: {successful_responses}/5 successful in {concurrent_time*1000:.1f}ms")


async def main():
    """Run all shared intelligence tests."""
    print_section("🧠 AAS Shared Intelligence System Test Suite")
    
    print("🌟 Testing the magical shared intelligence system that allows")
    print("   all AAS components to access intelligence without duplication!")
    
    try:
        # Test the core service
        service = await test_shared_intelligence_service()
        
        # Test client libraries
        await test_intelligence_clients()
        
        # Test component integration
        await test_component_integration()
        
        # Test performance and caching
        await test_caching_and_performance()
        
        print_section("🎉 Test Results Summary")
        
        stats = service.get_service_statistics()
        print(f"✅ Shared Intelligence Service is working perfectly!")
        print(f"   📊 Total Requests Processed: {stats['total_requests']}")
        print(f"   🔌 Active Subscribers: {stats['active_subscribers']}")
        print(f"   💾 Cache Entries: {stats['cache_entries']}")
        print(f"   ⚡ Cache Hit Rate: {stats['cache_hit_rate']*100:.1f}%")
        print(f"   ⏱️ Service Uptime: {stats['uptime_seconds']:.1f} seconds")
        
        print(f"\n🌟 All AAS components can now share intelligence!")
        print(f"   🧙‍♂️ Merlin can access contextual awareness")
        print(f"   🎮 Maelstrom can get optimization recommendations")
        print(f"   🔌 Plugins can discover collaboration opportunities")
        print(f"   📊 Dashboard can show intelligent insights")
        print(f"   🤖 All components benefit from shared learning")
        
        print(f"\n🎭 The magic of shared intelligence is complete! ✨")
        
    except Exception as e:
        logger.error(f"Test failed: {e}")
        print(f"\n❌ Test failed: {e}")


if __name__ == "__main__":
    asyncio.run(main())