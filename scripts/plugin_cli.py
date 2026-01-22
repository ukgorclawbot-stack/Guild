#!/usr/bin/env python3
"""
AAS Plugin Management CLI
Provides commands to list, enable, disable, validate, and test plugins.
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Optional

# Add project root to path
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from loguru import logger
from core.managers import ManagerHub
from core.plugin_manager import PluginManager
from core.plugin_registry import get_plugin_registry, PluginMeta


def list_plugins(verbose: bool = False) -> None:
    """List all discovered plugins with their status."""
    plugins = get_plugin_registry()

    if not plugins:
        print("No plugins discovered.")
        return

    print(f"\n{'Plugin Name':<30} {'Enabled':<10} {'Path'}")
    print("-" * 80)

    for meta in plugins:
        enabled = "✓ Yes" if meta.enabled else "✗ No"
        print(f"{meta.name:<30} {enabled:<10} {meta.path}")

        if verbose:
            manifest_path = meta.path / "aas-plugin.json"
            if manifest_path.exists():
                try:
                    with open(manifest_path) as f:
                        manifest = json.load(f)
                    print(f"  Version: {manifest.get('version', 'unknown')}")
                    print(f"  Description: {manifest.get('description', 'N/A')}")
                    caps = manifest.get("capabilities", [])
                    if caps:
                        print(
                            f"  Capabilities: {', '.join(c.get('name', '') for c in caps)}"
                        )
                except Exception as e:
                    print(f"  Error reading manifest: {e}")
            print()


async def test_plugin(plugin_name: str) -> None:
    """Test a specific plugin by loading and starting it."""
    print(f"Testing plugin: {plugin_name}")

    hub = ManagerHub.create()
    plugin_mgr = PluginManager(hub)

    # Discover plugins
    discovered = plugin_mgr.discover()

    # Check if plugin exists
    plugin_found = any(p.meta.name == plugin_name for p in discovered)
    if not plugin_found:
        print(f"❌ Plugin '{plugin_name}' not found")
        print(f"Available plugins: {', '.join(p.meta.name for p in discovered)}")
        return

    # Start the plugin
    print(f"Starting {plugin_name}...")
    instance = await plugin_mgr.start_plugin(plugin_name)

    if instance:
        print(f"✓ {plugin_name} started successfully")

        # Check if it has health check
        if hasattr(instance, "health_check"):
            try:
                health = await instance.health_check()
                print(f"Health check: {health}")
            except Exception as e:
                print(f"Health check failed: {e}")
    else:
        record = plugin_mgr._registry.get(plugin_name)
        error = record.error if record else "Unknown error"
        print(f"❌ Failed to start {plugin_name}: {error}")

    # Stop the plugin
    if instance:
        await plugin_mgr.stop_plugin(plugin_name)
        print(f"✓ {plugin_name} stopped cleanly")


def validate_plugin(plugin_name: Optional[str] = None) -> None:
    """Validate plugin manifests and structure."""
    plugins = get_plugin_registry()

    if plugin_name:
        plugins = [p for p in plugins if p.name == plugin_name]

    if not plugins:
        print(f"No plugins found matching '{plugin_name}'")
        return

    print(f"\nValidating {len(plugins)} plugin(s)...\n")

    for meta in plugins:
        print(f"Validating: {meta.name}")

        # Check directory structure
        required_files = ["__init__.py", "aas-plugin.json"]
        missing = [f for f in required_files if not (meta.path / f).exists()]

        if missing:
            print(f"  ❌ Missing files: {', '.join(missing)}")
            continue
        else:
            print("  ✓ Required files present")

        # Validate manifest
        manifest_path = meta.path / "aas-plugin.json"
        try:
            with open(manifest_path) as f:
                manifest = json.load(f)

            required_fields = ["name", "version", "description"]
            missing_fields = [f for f in required_fields if f not in manifest]

            if missing_fields:
                print(f"  ❌ Manifest missing fields: {', '.join(missing_fields)}")
            else:
                print("  ✓ Manifest valid")
                print(f"    Name: {manifest['name']}")
                print(f"    Version: {manifest['version']}")
                print(f"    Capabilities: {len(manifest.get('capabilities', []))}")
        except json.JSONDecodeError as e:
            print(f"  ❌ Invalid JSON in manifest: {e}")
        except Exception as e:
            print(f"  ❌ Error reading manifest: {e}")

        print()


def show_capabilities() -> None:
    """Show all capabilities provided by plugins."""
    hub = ManagerHub.create()
    plugin_mgr = PluginManager(hub)
    plugin_mgr.discover()

    capabilities = plugin_mgr.capabilities.summary()

    if not capabilities:
        print("No capabilities registered")
        return

    print("\n" + "=" * 60)
    print("PLUGIN CAPABILITIES")
    print("=" * 60 + "\n")

    for cap_name, providers in capabilities.items():
        print(f"📦 {cap_name}")
        for provider in providers:
            print(f"  └─ {provider['plugin']} (v{provider['version']})")
            contracts = provider.get("contracts", [])
            if contracts:
                print(f"     Contracts: {len(contracts)}")
        print()


def main():
    parser = argparse.ArgumentParser(
        description="AAS Plugin Management CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python scripts/plugin_cli.py list
  python scripts/plugin_cli.py list --verbose
  python scripts/plugin_cli.py test zyte_repo_discovery
  python scripts/plugin_cli.py validate
  python scripts/plugin_cli.py validate zyte_repo_discovery
  python scripts/plugin_cli.py capabilities
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # List command
    list_parser = subparsers.add_parser("list", help="List all plugins")
    list_parser.add_argument(
        "-v", "--verbose", action="store_true", help="Show detailed info"
    )

    # Test command
    test_parser = subparsers.add_parser("test", help="Test a specific plugin")
    test_parser.add_argument("plugin", help="Plugin name to test")

    # Validate command
    validate_parser = subparsers.add_parser(
        "validate", help="Validate plugin structure"
    )
    validate_parser.add_argument(
        "plugin", nargs="?", help="Specific plugin to validate (optional)"
    )

    # Capabilities command
    subparsers.add_parser("capabilities", help="Show all plugin capabilities")

    # Discover command (zyte_repo_discovery)
    discover_parser = subparsers.add_parser(
        "discover", help="Discover, analyze, and export repositories via Zyte plugin"
    )
    discover_parser.add_argument(
        "--language", default="python", help="Language filter (default: python)"
    )
    discover_parser.add_argument(
        "--topics",
        default="",
        help="Comma-separated topics (e.g., automation,orchestration)",
    )
    discover_parser.add_argument(
        "--min-stars", type=int, default=5, help="Minimum stars (default: 5)"
    )
    discover_parser.add_argument(
        "--limit", type=int, default=20, help="Max results (default: 20)"
    )
    discover_parser.add_argument(
        "--export",
        default="artifacts/repo_candidates.json",
        help="Export path (default: artifacts/repo_candidates.json)",
    )
    discover_parser.add_argument(
        "--query",
        default=None,
        help="Custom GitHub search query (overrides language/topics/stars)",
    )
    discover_parser.add_argument(
        "--bias",
        action="store_true",
        help="Apply automation bias (in:name,description,readme)",
    )

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 1

    try:
        if args.command == "list":
            list_plugins(verbose=args.verbose)
        elif args.command == "test":
            asyncio.run(test_plugin(args.plugin))
        elif args.command == "validate":
            validate_plugin(args.plugin)
        elif args.command == "capabilities":
            show_capabilities()
        elif args.command == "discover":
            # Run Zyte discovery end-to-end
            async def run_discover():
                hub = ManagerHub.create()
                plugin_mgr = PluginManager(hub)
                plugin_mgr.discover()
                instance = await plugin_mgr.start_plugin("zyte_repo_discovery")
                if not instance:
                    print("❌ zyte_repo_discovery plugin not available")
                    return 1

                service = getattr(instance, "service", None)
                if service is None:
                    print("❌ Plugin service not exposed")
                    return 1

                topics = [
                    t.strip() for t in args.topics.split(",") if t.strip()
                ] or None
                repos = await service.discover(
                    language=args.language,
                    topics=topics,
                    min_stars=args.min_stars,
                    limit=args.limit,
                    use_bias=args.bias,
                    custom_query=args.query,
                )
                print(f"Discovered {len(repos)} repos")

                results = await service.analyze_repos(
                    repos, include_recommendations=True
                )
                ok = await service.export_analysis(
                    results, format_type="json", destination=args.export
                )
                if ok:
                    print(f"✓ Exported analysis to {args.export}")
                await plugin_mgr.stop_plugin("zyte_repo_discovery")
                return 0

            return asyncio.run(run_discover())
        return 0
    except Exception as e:
        logger.error(f"Command failed: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
