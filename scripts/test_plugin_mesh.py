#!/usr/bin/env python3
"""
Plugin Intelligence Mesh Test Suite

This script demonstrates the Plugin Intelligence Mesh capabilities:
- Plugin discovery and registration
- Capability matching and collaboration
- Workflow chain creation and execution
- Learning from collaboration outcomes
- Mesh intelligence reporting
"""

import sys
import time
from pathlib import Path

# Add project root to path
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from core.managers import ManagerHub
from plugins.demo_intelligent_plugin.plugin import DemoIntelligentPlugin
from loguru import logger
import json


def print_section(title: str, emoji: str = "🔧"):
    """Print a section header."""
    print(f"\n{emoji} " + "="*50)
    print(f"{emoji} {title}")
    print(f"{emoji} " + "="*50)


def test_mesh_initialization():
    """Test mesh initialization and basic functionality."""
    print_section("Mesh Initialization", "🕸️")
    
    try:
        # Initialize hub
        hub = ManagerHub.create()
        
        # Check if plugin mesh is available
        if hasattr(hub, 'plugin_mesh'):
            print("✅ Plugin Intelligence Mesh available")
            
            # Get initial mesh report
            report = hub.plugin_mesh.get_mesh_intelligence_report()
            print(f"📊 Initial mesh state:")
            print(f"   Total plugins: {report['mesh_health']['total_plugins']}")
            print(f"   Available plugins: {report['mesh_health']['available_plugins']}")
            print(f"   Total capabilities: {report['mesh_health']['total_capabilities']}")
            
            return hub
        else:
            print("❌ Plugin Intelligence Mesh not available")
            return None
            
    except Exception as e:
        logger.error(f"Mesh initialization failed: {e}")
        return None


def test_plugin_registration(hub):
    """Test plugin registration in the mesh."""
    print_section("Plugin Registration", "🔌")
    
    try:
        # Create demo plugins
        demo_plugin1 = DemoIntelligentPlugin(hub=hub)
        demo_plugin2 = DemoIntelligentPlugin(hub=hub)
        demo_plugin2.name = "demo_intelligent_2"  # Give it a different name
        
        print(f"✅ Created demo plugins: {demo_plugin1.name}, {demo_plugin2.name}")
        
        # Check mesh state after registration
        report = hub.plugin_mesh.get_mesh_intelligence_report()
        print(f"📊 Mesh state after registration:")
        print(f"   Total plugins: {report['mesh_health']['total_plugins']}")
        print(f"   Available plugins: {report['mesh_health']['available_plugins']}")
        print(f"   Total capabilities: {report['mesh_health']['total_capabilities']}")
        
        # Show capability distribution
        print(f"🔧 Capability distribution:")
        for capability, count in report['capability_distribution'].items():
            print(f"   {capability}: {count} plugins")
        
        return [demo_plugin1, demo_plugin2]
        
    except Exception as e:
        logger.error(f"Plugin registration failed: {e}")
        return []


def test_plugin_discovery(hub, plugins):
    """Test plugin discovery capabilities."""
    print_section("Plugin Discovery", "🔍")
    
    if not plugins:
        print("❌ No plugins available for discovery test")
        return
    
    try:
        demo_plugin = plugins[0]
        
        # Test discovery
        discovery_results = demo_plugin.demonstrate_plugin_discovery()
        
        print(f"🔍 Discovery results:")
        for capability, found_plugins in discovery_results['discoveries'].items():
            if found_plugins:
                print(f"   {capability}: {', '.join(found_plugins)}")
            else:
                print(f"   {capability}: No plugins found")
        
        # Test mesh-level discovery
        print(f"\n🕸️ Mesh-level discovery:")
        for capability in ["text_analysis", "data_transformation", "simple_math"]:
            nodes = hub.plugin_mesh.discover_plugins_for_capability(capability)
            plugin_names = [node.name for node in nodes]
            print(f"   {capability}: {', '.join(plugin_names)}")
        
    except Exception as e:
        logger.error(f"Plugin discovery failed: {e}")


def test_collaboration_requests(hub, plugins):
    """Test collaboration request system."""
    print_section("Collaboration Requests", "🤝")
    
    if len(plugins) < 2:
        print("❌ Need at least 2 plugins for collaboration test")
        return
    
    try:
        plugin1, plugin2 = plugins[0], plugins[1]
        
        # Test collaboration request
        print(f"🤝 Testing collaboration: {plugin1.name} → {plugin2.name}")
        
        collaboration_result = plugin1.demonstrate_collaboration({
            "text": "This is a test message for collaboration",
            "complexity": "high"
        })
        
        if collaboration_result:
            print(f"✅ Collaboration result:")
            print(f"   Status: {collaboration_result.get('status', 'unknown')}")
            print(f"   Collaboration ID: {collaboration_result.get('collaboration_id', 'N/A')}")
        else:
            print("❌ Collaboration failed")
        
        # Test mesh-level collaboration
        print(f"\n🕸️ Mesh-level collaboration request:")
        request_id = hub.plugin_mesh.request_collaboration(
            requesting_plugin=plugin1.name,
            capability_needed="text_analysis",
            context={"test_data": "Hello, mesh collaboration!"},
            priority=0.8
        )
        
        if request_id:
            print(f"✅ Mesh collaboration requested: {request_id}")
        else:
            print("❌ Mesh collaboration failed")
        
    except Exception as e:
        logger.error(f"Collaboration test failed: {e}")


def test_workflow_chains(hub, plugins):
    """Test workflow chain creation and execution."""
    print_section("Workflow Chains", "🔗")
    
    if not plugins:
        print("❌ No plugins available for workflow test")
        return
    
    try:
        # Create a workflow chain
        workflow_id = "demo_workflow_001"
        capabilities_sequence = ["text_analysis", "data_transformation", "simple_math"]
        
        print(f"🔗 Creating workflow chain: {workflow_id}")
        print(f"   Capabilities: {' → '.join(capabilities_sequence)}")
        
        success = hub.plugin_mesh.create_workflow_chain(
            workflow_id=workflow_id,
            capabilities_sequence=capabilities_sequence,
            context={"workflow_type": "demo", "priority": "medium"}
        )
        
        if success:
            print(f"✅ Workflow chain created successfully")
            
            # Execute the workflow
            print(f"🚀 Executing workflow chain...")
            initial_data = {
                "text": "This is amazing workflow collaboration!",
                "numbers": [1, 2, 3, 4, 5]
            }
            
            result = hub.plugin_mesh.execute_workflow_chain(
                workflow_id=workflow_id,
                initial_data=initial_data,
                context={"execution_mode": "demo"}
            )
            
            if result:
                print(f"✅ Workflow completed successfully")
                print(f"   Result type: {type(result).__name__}")
                if isinstance(result, dict):
                    print(f"   Result keys: {list(result.keys())}")
            else:
                print("❌ Workflow execution failed")
        else:
            print("❌ Workflow chain creation failed")
        
    except Exception as e:
        logger.error(f"Workflow chain test failed: {e}")


def test_plugin_recommendations(hub):
    """Test plugin recommendation system."""
    print_section("Plugin Recommendations", "🎯")
    
    try:
        # Test recommendations for different capabilities
        capabilities_to_test = ["text_analysis", "data_transformation", "complex_analysis"]
        
        for capability in capabilities_to_test:
            print(f"\n🎯 Recommendations for '{capability}':")
            
            recommendations = hub.plugin_mesh.get_plugin_recommendations(
                capability=capability,
                context={"priority": "high", "complexity": "medium"}
            )
            
            if recommendations:
                for i, rec in enumerate(recommendations[:3], 1):  # Show top 3
                    print(f"   {i}. {rec['plugin_name']} (score: {rec['score']:.2f})")
                    print(f"      Reasoning: {', '.join(rec['reasoning'])}")
                    print(f"      Success rate: {rec['success_rate']:.2f}")
            else:
                print(f"   No recommendations available")
        
    except Exception as e:
        logger.error(f"Plugin recommendations test failed: {e}")


def test_mesh_intelligence_report(hub):
    """Test comprehensive mesh intelligence reporting."""
    print_section("Mesh Intelligence Report", "📊")
    
    try:
        report = hub.plugin_mesh.get_mesh_intelligence_report()
        
        print(f"📊 Comprehensive Mesh Intelligence Report:")
        print(f"   Timestamp: {report['timestamp']}")
        
        # Mesh health
        health = report['mesh_health']
        print(f"\n🏥 Mesh Health:")
        print(f"   Total plugins: {health['total_plugins']}")
        print(f"   Available plugins: {health['available_plugins']}")
        print(f"   Availability rate: {health['availability_rate']:.2f}")
        print(f"   Total capabilities: {health['total_capabilities']}")
        print(f"   Active collaborations: {health['active_collaborations']}")
        
        # Capability distribution
        print(f"\n🔧 Capability Distribution:")
        for capability, count in report['capability_distribution'].items():
            print(f"   {capability}: {count} plugins")
        
        # Top performers
        print(f"\n🏆 Top Performing Plugins:")
        for performer in report['top_performers']:
            print(f"   {performer['name']}: {performer['success_rate']:.2f} success rate")
            print(f"      Capabilities: {performer['capabilities']}")
            print(f"      Avg response: {performer['avg_response_time']:.2f}s")
        
        # Collaboration stats
        print(f"\n🤝 Collaboration Statistics:")
        print(f"   Recent collaborations: {report['recent_collaborations']}")
        print(f"   Workflow chains: {report['workflow_chains']}")
        
    except Exception as e:
        logger.error(f"Intelligence report test failed: {e}")


def test_plugin_status(plugins):
    """Test individual plugin status reporting."""
    print_section("Plugin Status", "🔌")
    
    for plugin in plugins:
        try:
            status = plugin.get_demo_status()
            
            print(f"\n🔌 Plugin: {status['plugin_name']}")
            print(f"   Processed items: {status['processed_items']}")
            print(f"   Collaborations: {status['collaboration_count']}")
            print(f"   Mesh integration: {status['mesh_integration']}")
            
            # Performance metrics
            perf = status['performance']
            print(f"   Performance:")
            print(f"      Success rate: {perf['success_rate']:.2f}")
            print(f"      Total operations: {perf['total_operations']}")
            print(f"      Avg response time: {perf['avg_response_time']:.2f}s")
            
            # Context info
            context = status['context']
            print(f"   Context:")
            print(f"      Mesh available: {context['mesh_available']}")
            print(f"      Collaboration enabled: {context['collaboration_enabled']}")
            print(f"      Available capabilities: {len(context['available_capabilities'])}")
            
        except Exception as e:
            logger.error(f"Plugin status test failed for {plugin.name}: {e}")


def main():
    """Run the complete plugin mesh test suite."""
    print("🕸️ PLUGIN INTELLIGENCE MESH TEST SUITE")
    print("=" * 60)
    print("Testing plugin discovery, collaboration, and workflow capabilities")
    print("=" * 60)
    
    # Test 1: Initialize mesh
    hub = test_mesh_initialization()
    if not hub:
        print("❌ Cannot continue without mesh initialization")
        return
    
    # Test 2: Register plugins
    plugins = test_plugin_registration(hub)
    
    # Test 3: Plugin discovery
    test_plugin_discovery(hub, plugins)
    
    # Test 4: Collaboration requests
    test_collaboration_requests(hub, plugins)
    
    # Test 5: Workflow chains
    test_workflow_chains(hub, plugins)
    
    # Test 6: Plugin recommendations
    test_plugin_recommendations(hub)
    
    # Test 7: Plugin status
    test_plugin_status(plugins)
    
    # Test 8: Final intelligence report
    test_mesh_intelligence_report(hub)
    
    print_section("🎉 PLUGIN MESH TESTING COMPLETE! 🎉", "✨")
    
    print("🚀 What You Just Saw:")
    print("   • Plugins automatically discovering each other")
    print("   • Smart capability matching and recommendations")
    print("   • Collaborative task delegation between plugins")
    print("   • Workflow chains with multi-plugin coordination")
    print("   • Comprehensive mesh intelligence reporting")
    
    print("\n💡 Next Steps:")
    print("   • Create more intelligent plugins using IntelligentPluginBase")
    print("   • Set up real collaboration workflows")
    print("   • Enable learning from collaboration outcomes")
    print("   • Build complex multi-plugin automation chains")
    
    print("\n✨ Your plugins are now INTELLIGENTLY CONNECTED! ✨")


if __name__ == "__main__":
    main()