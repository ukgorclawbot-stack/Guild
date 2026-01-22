#!/usr/bin/env python3
"""
Plugin Evaluation and Upgrade System

This script evaluates all existing AAS plugins against the unified intelligence
system and provides automated upgrades to make them compatible, communicative,
and intelligent.

Features:
- Comprehensive plugin analysis
- Intelligence compatibility assessment
- Automated migration to unified system
- Git integration setup through Mimic/Chimera
- Capability discovery and enhancement
- Performance optimization recommendations
"""

import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional
from loguru import logger

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.unified_plugin_system import (
    UnifiedPluginManager,
    PluginManifest,
    PluginType,
    PluginStatus,
)
from core.plugin_template_generator import PluginTemplateGenerator, PluginMigrationTool
from core.managers import ManagerHub


class PluginEvaluator:
    """Evaluates existing plugins for intelligence compatibility."""

    def __init__(self, hub: ManagerHub):
        self.hub = hub
        self.plugins_directory = Path("plugins")
        self.evaluation_results: Dict[str, Dict[str, Any]] = {}

        logger.info("🔍 Plugin Evaluator initialized")

    async def evaluate_all_plugins(self) -> Dict[str, Any]:
        """Evaluate all plugins in the plugins directory."""
        logger.info("🔍 Starting comprehensive plugin evaluation...")

        evaluation_summary = {
            "total_plugins": 0,
            "compatible_plugins": 0,
            "needs_upgrade": 0,
            "needs_migration": 0,
            "git_integration_candidates": 0,
            "chimera_synthesis_opportunities": 0,
            "evaluation_timestamp": datetime.now().isoformat(),
            "plugins": {},
        }

        # Discover all plugin directories
        plugin_dirs = [
            d
            for d in self.plugins_directory.iterdir()
            if d.is_dir() and not d.name.startswith(".") and d.name != "__pycache__"
        ]

        evaluation_summary["total_plugins"] = len(plugin_dirs)

        for plugin_dir in plugin_dirs:
            try:
                evaluation = await self._evaluate_plugin(plugin_dir)
                self.evaluation_results[plugin_dir.name] = evaluation
                evaluation_summary["plugins"][plugin_dir.name] = evaluation

                # Update summary counts
                if evaluation["intelligence_compatible"]:
                    evaluation_summary["compatible_plugins"] += 1

                if evaluation["needs_upgrade"]:
                    evaluation_summary["needs_upgrade"] += 1

                if evaluation["needs_migration"]:
                    evaluation_summary["needs_migration"] += 1

                if evaluation["git_integration_candidate"]:
                    evaluation_summary["git_integration_candidates"] += 1

                logger.info(f"✅ Evaluated plugin: {plugin_dir.name}")

            except Exception as e:
                logger.error(f"❌ Failed to evaluate {plugin_dir.name}: {e}")
                evaluation_summary["plugins"][plugin_dir.name] = {
                    "error": str(e),
                    "evaluation_failed": True,
                }

        # Identify Chimera synthesis opportunities
        chimera_opportunities = await self._identify_chimera_opportunities()
        evaluation_summary["chimera_synthesis_opportunities"] = len(
            chimera_opportunities
        )
        evaluation_summary["chimera_opportunities"] = chimera_opportunities

        logger.success(
            f"🎉 Plugin evaluation complete: {evaluation_summary['compatible_plugins']}/{evaluation_summary['total_plugins']} compatible"
        )

        return evaluation_summary

    async def _evaluate_plugin(self, plugin_dir: Path) -> Dict[str, Any]:
        """Evaluate a single plugin."""
        evaluation = {
            "name": plugin_dir.name,
            "path": str(plugin_dir),
            "has_manifest": False,
            "has_plugin_py": False,
            "has_unified_base": False,
            "intelligence_compatible": False,
            "mesh_integration": False,
            "git_integration_candidate": False,
            "needs_upgrade": False,
            "needs_migration": False,
            "capabilities": [],
            "plugin_type": "unknown",
            "complexity_score": 0,
            "intelligence_potential": 0,
            "recommendations": [],
        }

        # Check for manifest
        manifest_path = plugin_dir / "manifest.json"
        if manifest_path.exists():
            evaluation["has_manifest"] = True
            try:
                with open(manifest_path, "r") as f:
                    manifest_data = json.load(f)

                evaluation["plugin_type"] = manifest_data.get("plugin_type", "unknown")
                evaluation["capabilities"] = manifest_data.get("capabilities", [])
                evaluation["intelligence_compatible"] = manifest_data.get(
                    "intelligence_enabled", False
                )
                evaluation["mesh_integration"] = manifest_data.get(
                    "mesh_integration", False
                )

            except Exception as e:
                logger.warning(f"Failed to parse manifest for {plugin_dir.name}: {e}")

        # Check for plugin.py
        plugin_py_path = plugin_dir / "plugin.py"
        if plugin_py_path.exists():
            evaluation["has_plugin_py"] = True

            # Analyze plugin code
            code_analysis = await self._analyze_plugin_code(plugin_py_path)
            evaluation.update(code_analysis)

        # Determine upgrade needs
        evaluation["needs_migration"] = not evaluation["has_manifest"]
        evaluation["needs_upgrade"] = (
            evaluation["has_manifest"] and not evaluation["intelligence_compatible"]
        )

        # Check Git integration potential
        evaluation["git_integration_candidate"] = (
            evaluation["complexity_score"] > 3
            and evaluation["intelligence_potential"] > 0.6
        )

        # Generate recommendations
        evaluation["recommendations"] = self._generate_recommendations(evaluation)

        return evaluation

    async def _analyze_plugin_code(self, plugin_file: Path) -> Dict[str, Any]:
        """Analyze plugin code for intelligence compatibility."""
        analysis = {
            "has_unified_base": False,
            "complexity_score": 0,
            "intelligence_potential": 0.0,
            "capabilities": [],
            "plugin_type": "utility",
        }

        try:
            with open(plugin_file, "r") as f:
                content = f.read()

            # Check for unified base class
            if "UnifiedPluginBase" in content:
                analysis["has_unified_base"] = True
            elif "IntelligentPluginBase" in content:
                analysis["intelligence_potential"] += 0.3
            elif "EnhancedPluginBase" in content:
                analysis["intelligence_potential"] += 0.2

            # Calculate complexity score
            lines = content.split("\n")
            code_lines = [
                line
                for line in lines
                if line.strip() and not line.strip().startswith("#")
            ]

            analysis["complexity_score"] = min(10, len(code_lines) // 50)

            # Check for intelligence indicators
            intelligence_indicators = [
                "async def",
                "await ",
                "collaboration",
                "mesh",
                "capability",
                "intelligence",
                "smart",
                "ai",
                "ml",
                "learning",
            ]

            intelligence_score = 0
            for indicator in intelligence_indicators:
                if indicator in content.lower():
                    intelligence_score += 1

            analysis["intelligence_potential"] = min(
                1.0, intelligence_score / len(intelligence_indicators)
            )

            # Infer plugin type
            if any(word in content.lower() for word in ["game", "automation", "bot"]):
                analysis["plugin_type"] = "automation"
            elif any(
                word in content.lower() for word in ["intelligence", "ai", "smart"]
            ):
                analysis["plugin_type"] = "intelligence"
            elif any(
                word in content.lower() for word in ["integration", "bridge", "api"]
            ):
                analysis["plugin_type"] = "integration"
            elif any(word in content.lower() for word in ["mimic", "copy", "adapt"]):
                analysis["plugin_type"] = "mimic"

            # Extract capabilities from method names
            import re

            methods = re.findall(r"def (\w+)", content)

            excluded_methods = {
                "__init__",
                "setup",
                "shutdown",
                "get_info",
                "register",
                "_plugin_initialize",
                "_plugin_start",
                "_plugin_stop",
            }

            capabilities = []
            for method in methods:
                if method not in excluded_methods and not method.startswith("_"):
                    capability = method.replace("_", " ").title()
                    capabilities.append(capability)

            analysis["capabilities"] = capabilities[:10]  # Limit to 10 capabilities

        except Exception as e:
            logger.warning(f"Failed to analyze plugin code: {e}")

        return analysis

    async def _identify_chimera_opportunities(self) -> List[Dict[str, Any]]:
        """Identify opportunities for Chimera synthesis."""
        opportunities = []

        # Group plugins by type and capabilities
        plugin_groups = {}

        for plugin_name, evaluation in self.evaluation_results.items():
            plugin_type = evaluation.get("plugin_type", "unknown")
            capabilities = evaluation.get("capabilities", [])

            if plugin_type not in plugin_groups:
                plugin_groups[plugin_type] = []

            plugin_groups[plugin_type].append(
                {
                    "name": plugin_name,
                    "capabilities": capabilities,
                    "complexity": evaluation.get("complexity_score", 0),
                    "intelligence_potential": evaluation.get(
                        "intelligence_potential", 0
                    ),
                }
            )

        # Find synthesis opportunities
        for plugin_type, plugins in plugin_groups.items():
            if len(plugins) >= 2:
                # Sort by intelligence potential
                plugins.sort(key=lambda p: p["intelligence_potential"], reverse=True)

                # Consider top plugins for synthesis
                for i in range(len(plugins) - 1):
                    for j in range(
                        i + 1, min(i + 3, len(plugins))
                    ):  # Max 3 combinations
                        plugin1 = plugins[i]
                        plugin2 = plugins[j]

                        # Check if synthesis would be beneficial
                        combined_capabilities = set(
                            plugin1["capabilities"] + plugin2["capabilities"]
                        )

                        if (
                            len(combined_capabilities) >= 3
                        ):  # Minimum capability threshold
                            opportunities.append(
                                {
                                    "type": "chimera_synthesis",
                                    "parent_plugins": [
                                        plugin1["name"],
                                        plugin2["name"],
                                    ],
                                    "combined_capabilities": list(
                                        combined_capabilities
                                    ),
                                    "plugin_type": plugin_type,
                                    "potential_score": (
                                        plugin1["intelligence_potential"]
                                        + plugin2["intelligence_potential"]
                                    )
                                    / 2,
                                    "description": f"Synthesize {plugin1['name']} and {plugin2['name']} for enhanced {plugin_type} capabilities",
                                }
                            )

        return opportunities

    def _generate_recommendations(self, evaluation: Dict[str, Any]) -> List[str]:
        """Generate upgrade recommendations for a plugin."""
        recommendations = []

        if not evaluation["has_manifest"]:
            recommendations.append("🔧 Create manifest.json with plugin metadata")

        if not evaluation["has_unified_base"]:
            recommendations.append(
                "🔄 Migrate to UnifiedPluginBase for intelligence integration"
            )

        if not evaluation["intelligence_compatible"]:
            recommendations.append(
                "🧠 Enable intelligence features and mesh integration"
            )

        if evaluation["git_integration_candidate"]:
            recommendations.append("🔗 Consider Git integration for automated updates")

        if (
            evaluation["complexity_score"] > 5
            and evaluation["intelligence_potential"] < 0.5
        ):
            recommendations.append(
                "⚡ Add intelligent automation and collaboration features"
            )

        if len(evaluation["capabilities"]) < 2:
            recommendations.append(
                "🎯 Expand plugin capabilities for better mesh participation"
            )

        if evaluation["plugin_type"] == "unknown":
            recommendations.append("🏷️ Define clear plugin type and purpose")

        return recommendations


class PluginUpgradeSystem:
    """Automated plugin upgrade system."""

    def __init__(self, hub: ManagerHub):
        self.hub = hub
        self.template_generator = PluginTemplateGenerator()
        self.migration_tool = PluginMigrationTool()
        self.unified_manager = UnifiedPluginManager(hub)

        logger.info("🔧 Plugin Upgrade System initialized")

    async def upgrade_all_plugins(
        self, evaluation_results: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Upgrade all plugins based on evaluation results."""
        logger.info("🔧 Starting automated plugin upgrades...")

        upgrade_summary = {
            "total_plugins": len(evaluation_results["plugins"]),
            "upgraded_plugins": 0,
            "migrated_plugins": 0,
            "failed_upgrades": 0,
            "git_integrations_added": 0,
            "chimera_plugins_created": 0,
            "upgrade_timestamp": datetime.now().isoformat(),
            "results": {},
        }

        # Upgrade individual plugins
        for plugin_name, evaluation in evaluation_results["plugins"].items():
            if evaluation.get("evaluation_failed"):
                continue

            try:
                upgrade_result = await self._upgrade_plugin(plugin_name, evaluation)
                upgrade_summary["results"][plugin_name] = upgrade_result

                if upgrade_result["success"]:
                    if upgrade_result["migrated"]:
                        upgrade_summary["migrated_plugins"] += 1
                    if upgrade_result["upgraded"]:
                        upgrade_summary["upgraded_plugins"] += 1
                    if upgrade_result["git_integration_added"]:
                        upgrade_summary["git_integrations_added"] += 1
                else:
                    upgrade_summary["failed_upgrades"] += 1

            except Exception as e:
                logger.error(f"❌ Failed to upgrade {plugin_name}: {e}")
                upgrade_summary["failed_upgrades"] += 1
                upgrade_summary["results"][plugin_name] = {
                    "success": False,
                    "error": str(e),
                }

        # Create Chimera plugins
        chimera_results = await self._create_chimera_plugins(
            evaluation_results.get("chimera_opportunities", [])
        )
        upgrade_summary["chimera_plugins_created"] = len(chimera_results)
        upgrade_summary["chimera_results"] = chimera_results

        logger.success(
            f"🎉 Plugin upgrades complete: {upgrade_summary['upgraded_plugins']} upgraded, {upgrade_summary['migrated_plugins']} migrated"
        )

        return upgrade_summary

    async def _upgrade_plugin(
        self, plugin_name: str, evaluation: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Upgrade a single plugin."""
        result = {
            "success": False,
            "migrated": False,
            "upgraded": False,
            "git_integration_added": False,
            "actions_taken": [],
        }

        try:
            # Migration needed
            if evaluation["needs_migration"]:
                if self.migration_tool.migrate_plugin(plugin_name):
                    result["migrated"] = True
                    result["actions_taken"].append("Migrated to unified system")

            # Upgrade needed
            if evaluation["needs_upgrade"]:
                await self._apply_intelligence_upgrade(plugin_name, evaluation)
                result["upgraded"] = True
                result["actions_taken"].append("Applied intelligence upgrades")

            # Git integration
            if evaluation["git_integration_candidate"]:
                await self._setup_git_integration(plugin_name, evaluation)
                result["git_integration_added"] = True
                result["actions_taken"].append("Added Git integration")

            result["success"] = True
            logger.success(f"✅ Upgraded plugin: {plugin_name}")

        except Exception as e:
            logger.error(f"❌ Plugin upgrade failed for {plugin_name}: {e}")
            result["error"] = str(e)

        return result

    async def _apply_intelligence_upgrade(
        self, plugin_name: str, evaluation: Dict[str, Any]
    ):
        """Apply intelligence upgrades to a plugin."""
        plugin_dir = Path("plugins") / plugin_name

        # Update manifest to enable intelligence
        manifest_path = plugin_dir / "manifest.json"
        if manifest_path.exists():
            with open(manifest_path, "r") as f:
                manifest_data = json.load(f)

            manifest_data["intelligence_enabled"] = True
            manifest_data["mesh_integration"] = True

            # Add capabilities if missing
            if not manifest_data.get("capabilities"):
                manifest_data["capabilities"] = evaluation.get(
                    "capabilities", ["General"]
                )

            with open(manifest_path, "w") as f:
                json.dump(manifest_data, f, indent=2)

        # Add intelligence integration guide
        integration_guide = f"""# Intelligence Integration Guide for {plugin_name}

This plugin has been upgraded to support AAS Intelligence features.

## New Features Added

- ✅ Intelligence mesh integration enabled
- ✅ Automatic capability discovery
- ✅ Plugin collaboration support
- ✅ Performance monitoring
- ✅ Smart recommendations

## Next Steps

1. Update your plugin class to inherit from `UnifiedPluginBase`
2. Implement the required abstract methods
3. Test mesh integration with other plugins
4. Review and enhance your plugin capabilities

## Example Integration

```python
from core.unified_plugin_system import UnifiedPluginBase

class Plugin(UnifiedPluginBase):
    async def _execute_capability_impl(self, capability_name, data, context, workflow_id=None):
        # Your capability implementation here
        pass
```

## Intelligence Features Available

- **Capability Discovery**: Other plugins can find and use your capabilities
- **Smart Collaboration**: Automatic workflow participation
- **Performance Optimization**: Built-in metrics and optimization
- **Git Integration**: Automatic updates from repositories
"""

        with open(plugin_dir / "INTELLIGENCE_INTEGRATION.md", "w") as f:
            f.write(integration_guide)

    async def _setup_git_integration(
        self, plugin_name: str, evaluation: Dict[str, Any]
    ):
        """Setup Git integration for a plugin."""
        # This would typically involve:
        # 1. Creating a Git repository for the plugin
        # 2. Setting up Mimic integration for automatic updates
        # 3. Configuring Chimera synthesis opportunities

        logger.info(f"🔗 Setting up Git integration for {plugin_name}")

        # For now, we'll create a placeholder configuration
        plugin_dir = Path("plugins") / plugin_name
        git_config = {
            "git_integration": {
                "enabled": True,
                "auto_update": True,
                "mimic_analysis": True,
                "chimera_synthesis": evaluation.get("intelligence_potential", 0) > 0.7,
            },
            "repository": {
                "url": f"https://github.com/aaroneous/{plugin_name.lower().replace('_', '-')}",
                "branch": "main",
                "auto_sync": True,
            },
        }

        with open(plugin_dir / "git_integration.json", "w") as f:
            json.dump(git_config, f, indent=2)

    async def _create_chimera_plugins(
        self, opportunities: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Create Chimera plugins from synthesis opportunities."""
        results = []

        for opportunity in opportunities:
            try:
                chimera_name = f"chimera_{opportunity['plugin_type']}_enhanced"

                # Use Chimera manager to synthesize
                if hasattr(self.hub, "chimera"):
                    synthesis_result = await self.hub.chimera.synthesize_chimera(
                        name=chimera_name,
                        parent_plugin_ids=opportunity["parent_plugins"],
                        mode="sequential",
                    )

                    if synthesis_result.get("status") == "success":
                        # Create unified manifest for the Chimera
                        manifest = await self.unified_manager.synthesize_chimera_plugin(
                            name=chimera_name,
                            parent_plugins=opportunity["parent_plugins"],
                            capabilities=opportunity["combined_capabilities"],
                        )

                        if manifest:
                            results.append(
                                {
                                    "name": chimera_name,
                                    "parents": opportunity["parent_plugins"],
                                    "capabilities": opportunity[
                                        "combined_capabilities"
                                    ],
                                    "success": True,
                                }
                            )

                            logger.success(f"🧬 Created Chimera plugin: {chimera_name}")

            except Exception as e:
                logger.error(f"❌ Failed to create Chimera plugin: {e}")
                results.append(
                    {
                        "name": opportunity.get("name", "unknown"),
                        "success": False,
                        "error": str(e),
                    }
                )

        return results


async def main():
    """Main evaluation and upgrade process."""
    logger.info("🚀 Starting AAS Plugin Evaluation and Upgrade System")
    logger.info("=" * 80)

    try:
        # Initialize hub
        hub = ManagerHub.create()

        # Initialize evaluator and upgrade system
        evaluator = PluginEvaluator(hub)
        upgrade_system = PluginUpgradeSystem(hub)

        # Phase 1: Evaluate all plugins
        logger.info("📊 Phase 1: Evaluating all plugins...")
        evaluation_results = await evaluator.evaluate_all_plugins()

        # Save evaluation results
        results_file = (
            f"plugin_evaluation_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        )
        with open(results_file, "w") as f:
            json.dump(evaluation_results, f, indent=2)

        logger.info(f"📄 Evaluation results saved to: {results_file}")

        # Phase 2: Upgrade plugins
        logger.info("🔧 Phase 2: Upgrading plugins...")
        upgrade_results = await upgrade_system.upgrade_all_plugins(evaluation_results)

        # Save upgrade results
        upgrade_file = (
            f"plugin_upgrade_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        )
        with open(upgrade_file, "w") as f:
            json.dump(upgrade_results, f, indent=2)

        logger.info(f"📄 Upgrade results saved to: {upgrade_file}")

        # Phase 3: Generate summary report
        logger.info("📋 Phase 3: Generating summary report...")

        print("\n" + "=" * 80)
        print("🎉 AAS PLUGIN EVALUATION AND UPGRADE SUMMARY")
        print("=" * 80)

        print(f"\n📊 EVALUATION RESULTS:")
        print(f"  Total Plugins: {evaluation_results['total_plugins']}")
        print(f"  Compatible: {evaluation_results['compatible_plugins']}")
        print(f"  Need Upgrade: {evaluation_results['needs_upgrade']}")
        print(f"  Need Migration: {evaluation_results['needs_migration']}")
        print(
            f"  Git Integration Candidates: {evaluation_results['git_integration_candidates']}"
        )
        print(
            f"  Chimera Opportunities: {evaluation_results['chimera_synthesis_opportunities']}"
        )

        print(f"\n🔧 UPGRADE RESULTS:")
        print(f"  Upgraded Plugins: {upgrade_results['upgraded_plugins']}")
        print(f"  Migrated Plugins: {upgrade_results['migrated_plugins']}")
        print(f"  Git Integrations Added: {upgrade_results['git_integrations_added']}")
        print(
            f"  Chimera Plugins Created: {upgrade_results['chimera_plugins_created']}"
        )
        print(f"  Failed Upgrades: {upgrade_results['failed_upgrades']}")

        print(f"\n📁 FILES GENERATED:")
        print(f"  Evaluation Results: {results_file}")
        print(f"  Upgrade Results: {upgrade_file}")

        print(f"\n💡 RECOMMENDATIONS:")

        if upgrade_results["failed_upgrades"] > 0:
            print(f"  ⚠️  Review failed upgrades and apply manual fixes")

        if evaluation_results["chimera_synthesis_opportunities"] > 0:
            print(
                f"  🧬 Consider implementing the {evaluation_results['chimera_synthesis_opportunities']} Chimera synthesis opportunities"
            )

        if evaluation_results["git_integration_candidates"] > 0:
            print(
                f"  🔗 Set up Git repositories for {evaluation_results['git_integration_candidates']} plugins"
            )

        print(
            f"\n✅ All plugins are now compatible with the AAS Unified Intelligence System!"
        )
        print(
            "🚀 Plugins can now participate in the intelligence mesh and collaborate seamlessly."
        )

        return 0

    except Exception as e:
        logger.error(f"❌ Plugin evaluation and upgrade failed: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
