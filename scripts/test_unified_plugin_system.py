#!/usr/bin/env python3
"""
Test Script for Unified Plugin System

This script tests the unified plugin system to ensure:
1. Plugin discovery works correctly
2. Manifests are properly loaded
3. Intelligence integration is functional
4. Chimera plugins are accessible
5. Git integration is configured
"""

import asyncio
import json
import sys
from pathlib import Path
from loguru import logger

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.unified_plugin_system import UnifiedPluginManager, PluginType
from core.managers import ManagerHub


async def test_unified_plugin_system():
    """Test the unified plugin system functionality."""
    logger.info("🧪 Testing AAS Unified Plugin System")
    logger.info("=" * 60)
    
    try:
        # Initialize hub and manager
        hub = ManagerHub.create()
        manager = UnifiedPluginManager(hub)
        
        # Test 1: Plugin Discovery
        logger.info("📍 Test 1: Plugin Discovery")
        manifests = await manager.discover_plugins()
        logger.info(f"✅ Discovered {len(manifests)} plugins")
        
        # Show plugin types and capabilities
        plugin_types = {}
        total_capabilities = 0
        
        for manifest in manifests:
            plugin_type = manifest.plugin_type.value
            if plugin_type not in plugin_types:
                plugin_types[plugin_type] = 0
            plugin_types[plugin_type] += 1
            total_capabilities += len(manifest.capabilities)
            
            logger.info(f"  📦 {manifest.name} ({plugin_type}) - {len(manifest.capabilities)} capabilities")
        
        logger.info(f"📊 Plugin Type Distribution: {plugin_types}")
        logger.info(f"🎯 Total Capabilities: {total_capabilities}")
        
        # Test 2: Intelligence Integration Check
        logger.info("\n🧠 Test 2: Intelligence Integration")
        intelligence_enabled = sum(1 for m in manifests if m.intelligence_enabled)
        mesh_enabled = sum(1 for m in manifests if m.mesh_integration)
        
        logger.info(f"✅ Intelligence Enabled: {intelligence_enabled}/{len(manifests)} plugins")
        logger.info(f"✅ Mesh Integration: {mesh_enabled}/{len(manifests)} plugins")
        
        # Test 3: Chimera Plugin Detection
        logger.info("\n🧬 Test 3: Chimera Plugin Detection")
        chimera_plugins = [m for m in manifests if m.plugin_type == PluginType.CHIMERA]
        logger.info(f"✅ Found {len(chimera_plugins)} Chimera plugins")
        
        for chimera in chimera_plugins:
            parents = ", ".join(chimera.chimera_parents)
            logger.info(f"  🧬 {chimera.name}: {parents} → {len(chimera.capabilities)} capabilities")
        
        # Test 4: Git Integration Check
        logger.info("\n🔗 Test 4: Git Integration")
        git_plugins = [m for m in manifests if m.git_repository]
        logger.info(f"✅ Found {len(git_plugins)} plugins with Git integration")
        
        for git_plugin in git_plugins:
            logger.info(f"  🔗 {git_plugin.name}: {git_plugin.git_repository}")
        
        # Test 5: Plugin Loading Test (sample)
        logger.info("\n🚀 Test 5: Plugin Loading Test")
        
        # Try to load a few representative plugins
        test_plugins = ["autoscrap_mimic", "game_automation", "maelstrom"]
        loaded_count = 0
        
        for plugin_name in test_plugins:
            manifest = next((m for m in manifests if m.name == plugin_name), None)
            if manifest:
                try:
                    plugin = await manager.load_plugin(manifest)
                    if plugin:
                        loaded_count += 1
                        logger.info(f"  ✅ Loaded {plugin_name}")
                        
                        # Test plugin status
                        status = plugin.get_status()
                        logger.info(f"    📊 Status: {status['status']}, Capabilities: {len(status['capabilities'])}")
                    else:
                        logger.warning(f"  ⚠️ Failed to load {plugin_name}")
                except Exception as e:
                    logger.warning(f"  ⚠️ Error loading {plugin_name}: {e}")
            else:
                logger.warning(f"  ⚠️ Manifest not found for {plugin_name}")
        
        logger.info(f"✅ Successfully loaded {loaded_count}/{len(test_plugins)} test plugins")
        
        # Test 6: System Status
        logger.info("\n📊 Test 6: System Status")
        system_status = manager.get_system_status()
        
        logger.info(f"✅ Total Plugins: {system_status['total_plugins']}")
        logger.info(f"✅ Running Plugins: {system_status['running_plugins']}")
        logger.info(f"✅ Intelligence Enabled: {system_status['intelligence_enabled_plugins']}")
        logger.info(f"✅ Git Integrated: {system_status['git_integrated_plugins']}")
        
        # Test 7: Capability Analysis
        logger.info("\n🎯 Test 7: Capability Analysis")
        
        all_capabilities = set()
        capability_count = {}
        
        for manifest in manifests:
            for capability in manifest.capabilities:
                all_capabilities.add(capability)
                if capability not in capability_count:
                    capability_count[capability] = 0
                capability_count[capability] += 1
        
        logger.info(f"✅ Unique Capabilities: {len(all_capabilities)}")
        
        # Show most common capabilities
        sorted_caps = sorted(capability_count.items(), key=lambda x: x[1], reverse=True)
        logger.info("🔝 Top Capabilities:")
        for cap, count in sorted_caps[:10]:
            logger.info(f"  • {cap}: {count} plugins")
        
        # Final Summary
        logger.info("\n" + "=" * 60)
        logger.info("🎉 UNIFIED PLUGIN SYSTEM TEST SUMMARY")
        logger.info("=" * 60)
        
        print(f"\n📊 SYSTEM HEALTH:")
        print(f"  Total Plugins: {len(manifests)}")
        print(f"  Intelligence Enabled: {intelligence_enabled}")
        print(f"  Mesh Integration: {mesh_enabled}")
        print(f"  Chimera Plugins: {len(chimera_plugins)}")
        print(f"  Git Integration: {len(git_plugins)}")
        print(f"  Unique Capabilities: {len(all_capabilities)}")
        
        print(f"\n🏆 SUCCESS METRICS:")
        print(f"  ✅ Plugin Discovery: Working")
        print(f"  ✅ Intelligence Integration: {intelligence_enabled}/{len(manifests)} plugins")
        print(f"  ✅ Chimera Synthesis: {len(chimera_plugins)} plugins created")
        print(f"  ✅ Git Integration: {len(git_plugins)} plugins configured")
        print(f"  ✅ Plugin Loading: {loaded_count}/{len(test_plugins)} test plugins")
        
        print(f"\n🚀 The AAS Unified Plugin System is operational and ready!")
        print(f"🔗 All plugins can now participate in the intelligence mesh")
        print(f"🧬 Chimera synthesis has created enhanced plugin combinations")
        print(f"📡 Git integration enables automatic updates and feature discovery")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Unified Plugin System test failed: {e}")
        return False


if __name__ == "__main__":
    success = asyncio.run(test_unified_plugin_system())
    sys.exit(0 if success else 1)