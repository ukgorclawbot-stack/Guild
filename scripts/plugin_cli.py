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
from typing import Optional, Any, Dict, List

# Add project root to path
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from loguru import logger
from core.managers import ManagerHub
from core.plugin_manager import PluginManager
from core.plugin_registry import get_plugin_registry, PluginMeta
from core.plugin_manifest import load_manifest, load_manifest_report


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
            try:
                manifest = load_manifest(meta.path)
                if manifest:
                    print(f"  Version: {manifest.get('version', 'unknown')}")
                    print(f"  Description: {manifest.get('description', 'N/A')}")
                    caps = manifest.get("capabilities", [])
                    if caps:
                        cap_names = []
                        for c in caps:
                            if isinstance(c, dict):
                                cap_names.append(c.get("name", ""))
                            else:
                                cap_names.append(str(c))
                        cap_names = [c for c in cap_names if c]
                        if cap_names:
                            print(f"  Capabilities: {', '.join(cap_names)}")
                else:
                    print("  Manifest: not found")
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

        manifest, errors, warnings = load_manifest_report(meta.path)
        if not manifest:
            print(
                "  ❌ Manifest not found (aas-plugin.json, manifest.json, or pyproject.toml)"
            )
            print()
            continue

        if errors:
            print(f"  ❌ Manifest validation errors: {', '.join(errors)}")
        else:
            print("  ✓ Manifest valid")
        if warnings:
            print(f"  ⚠️  Manifest warnings: {', '.join(warnings)}")
        print(f"    Name: {manifest.get('name')}")
        print(f"    Version: {manifest.get('version')}")
        print(f"    Capabilities: {len(manifest.get('capabilities', []))}")

        print()


async def check_updates(plugin_name: Optional[str] = None) -> None:
    # Check for plugin updates from git sources.
    hub = ManagerHub.create()
    runtime = hub.plugin_runtime
    updates = await runtime.check_updates(plugin_name)
    if not updates:
        print("No plugin updates found.")
        return

    print()
    print("=" * 80)
    print("PLUGIN UPDATES")
    print("=" * 80)
    print(f"{'ID':<28} {'Update':<8} {'Auto':<6} {'Current':<12} {'Latest':<12}")
    print("-" * 80)
    for update in updates:
        update_available = "yes" if update.get("update_available") else "no"
        auto = "yes" if update.get("auto_update") else "no"
        current = (update.get("current_commit") or "-")[:10]
        latest = (update.get("latest_commit") or "-")[:10]
        print(
            f"{update.get('id', ''):<28} {update_available:<8} {auto:<6} {current:<12} {latest:<12}"
        )
    print()


async def apply_updates(
    plugin_name: Optional[str] = None, respect_auto: bool = False
) -> None:
    # Apply plugin updates from git sources.
    hub = ManagerHub.create()
    runtime = hub.plugin_runtime
    results = await runtime.update_plugins(
        plugin_name, respect_auto_update=respect_auto
    )
    if not results:
        print("No plugin updates applied.")
        return
    print(json.dumps(results, indent=2))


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


def _parse_json(raw: str, label: str) -> Optional[Any]:
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        print(f"[ERROR] Invalid JSON for {label}: {exc}")
        return None


def _load_payload(
    raw_value: Optional[str], file_path: Optional[Path], label: str
) -> Optional[Dict[str, Any]]:
    if file_path:
        if not file_path.exists():
            print(f"[ERROR] {label} file not found: {file_path}")
            return None
        parsed = _parse_json(file_path.read_text(encoding="utf-8"), label)
    elif raw_value:
        parsed = _parse_json(raw_value, label)
    else:
        return {}

    if parsed is None:
        return None
    if not isinstance(parsed, dict):
        print(f"[ERROR] {label} must be a JSON object")
        return None
    return parsed


async def invoke_capability(
    capability: str, args: Dict[str, Any], provider: Optional[str] = None
) -> int:
    hub = ManagerHub.create()
    result = await hub.capability_router.invoke(
        capability, args=args, provider=provider
    )
    print(json.dumps(result, indent=2, default=str))
    return 0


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
  python scripts/plugin_cli.py updates
  python scripts/plugin_cli.py update --auto
  python scripts/plugin_cli.py invoke lmstudio.status
  python scripts/plugin_cli.py lmstudio chat --prompt "hello"
  python scripts/plugin_cli.py docker ps --all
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

    # Updates command
    updates_parser = subparsers.add_parser("updates", help="Check for plugin updates")
    updates_parser.add_argument(
        "plugin", nargs="?", help="Specific plugin id (optional)"
    )

    # Update command
    update_parser = subparsers.add_parser("update", help="Apply plugin updates")
    update_parser.add_argument(
        "plugin", nargs="?", help="Specific plugin id (optional)"
    )
    update_parser.add_argument(
        "--auto",
        action="store_true",
        help="Only update plugins with auto_update=true in the catalog",
    )
    update_parser.add_argument(
        "--check",
        action="store_true",
        help="Only check for updates without installing",
    )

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

    # Invoke capability command
    invoke_parser = subparsers.add_parser(
        "invoke", help="Invoke a capability via the capability router"
    )
    invoke_parser.add_argument("capability", help="Capability name to invoke")
    invoke_parser.add_argument(
        "--provider", default=None, help="Specific provider or hive (optional)"
    )
    invoke_parser.add_argument(
        "--args", default=None, help="JSON payload for capability arguments"
    )
    invoke_parser.add_argument(
        "--args-file", type=Path, help="Path to JSON payload for arguments"
    )

    # LM Studio control
    lm_parser = subparsers.add_parser(
        "lmstudio", help="LM Studio control (via capability router)"
    )
    lm_parser.add_argument(
        "action",
        choices=[
            "status",
            "models",
            "load",
            "unload",
            "download",
            "download-status",
            "chat",
            "responses",
            "anthropic",
            "proxy",
        ],
        help="LM Studio action",
    )
    lm_parser.add_argument("--provider", default=None)
    lm_parser.add_argument("--via", default=None, help="auto, direct, local_agent")
    lm_parser.add_argument("--model", default=None)
    lm_parser.add_argument("--prompt", default=None)
    lm_parser.add_argument(
        "--messages", default=None, help="JSON list of chat messages"
    )
    lm_parser.add_argument("--temperature", type=float, default=None)
    lm_parser.add_argument("--max-tokens", type=int, default=None)
    lm_parser.add_argument(
        "--payload", default=None, help="Raw JSON payload to merge"
    )
    lm_parser.add_argument(
        "--payload-file", type=Path, help="Path to JSON payload to merge"
    )

    # Docker control
    docker_parser = subparsers.add_parser(
        "docker", help="Docker control (via capability router)"
    )
    docker_parser.add_argument(
        "action",
        choices=[
            "status",
            "ps",
            "logs",
            "images",
            "inspect",
            "exec",
            "stats",
            "compose-up",
            "compose-down",
            "compose-ps",
            "compose-logs",
            "compose-build",
            "compose-pull",
        ],
        help="Docker action",
    )
    docker_parser.add_argument("--provider", default=None)
    docker_parser.add_argument("--via", default=None, help="auto or local_agent")
    docker_parser.add_argument(
        "--payload", default=None, help="Raw JSON payload to merge"
    )
    docker_parser.add_argument(
        "--payload-file", type=Path, help="Path to JSON payload to merge"
    )
    docker_parser.add_argument("--all", action="store_true")
    docker_parser.add_argument("--container", default=None)
    docker_parser.add_argument("--tail", default=None)
    docker_parser.add_argument("--follow", action="store_true")
    docker_parser.add_argument("--since", default=None)
    docker_parser.add_argument("--timestamps", action="store_true")
    docker_parser.add_argument("--target", default=None)
    docker_parser.add_argument("--cmd", default=None)
    docker_parser.add_argument(
        "--cmd-arg", action="append", default=[], help="Repeatable command args"
    )
    docker_parser.add_argument("--user", default=None)
    docker_parser.add_argument("--workdir", default=None)
    docker_parser.add_argument(
        "--env", action="append", default=[], help="Repeatable KEY=VALUE env"
    )
    docker_parser.add_argument("--file", dest="compose_file", default=None)
    docker_parser.add_argument("--project", default=None)
    docker_parser.add_argument("--service", action="append", default=[])
    docker_parser.add_argument("--services", default=None)
    docker_parser.add_argument("--detach", action="store_true")
    docker_parser.add_argument("--progress", default=None)
    docker_parser.add_argument("--pull", action="store_true")
    docker_parser.add_argument("--no-cache", dest="no_cache", action="store_true")
    docker_parser.add_argument("--quiet", action="store_true")
    docker_parser.add_argument(
        "--ignore-pull-failures", action="store_true"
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
        elif args.command == "updates":
            return asyncio.run(check_updates(args.plugin))
        elif args.command == "update":
            if args.check:
                return asyncio.run(check_updates(args.plugin))
            return asyncio.run(apply_updates(args.plugin, respect_auto=args.auto))
        elif args.command == "invoke":
            payload = _load_payload(args.args, args.args_file, "--args")
            if payload is None:
                return 1
            return asyncio.run(
                invoke_capability(args.capability, payload, args.provider)
            )
        elif args.command == "lmstudio":
            payload = _load_payload(args.payload, args.payload_file, "--payload")
            if payload is None:
                return 1
            if args.via:
                payload["via"] = args.via
            if args.model:
                payload["model"] = args.model
            if args.prompt:
                payload["prompt"] = args.prompt
            if args.messages:
                messages = _parse_json(args.messages, "--messages")
                if messages is None:
                    return 1
                if not isinstance(messages, list):
                    print("[ERROR] --messages must be a JSON list")
                    return 1
                payload["messages"] = messages
            if args.temperature is not None:
                payload["temperature"] = args.temperature
            if args.max_tokens is not None:
                payload["max_tokens"] = args.max_tokens

            lm_actions = {
                "status": "lmstudio.status",
                "models": "lmstudio.models",
                "load": "lmstudio.models.load",
                "unload": "lmstudio.models.unload",
                "download": "lmstudio.models.download",
                "download-status": "lmstudio.models.download.status",
                "chat": "lmstudio.chat",
                "responses": "lmstudio.openai.responses",
                "anthropic": "lmstudio.anthropic.messages",
                "proxy": "lmstudio.proxy",
            }
            if args.action in {"load", "unload", "download"} and not payload.get(
                "model"
            ):
                print("[ERROR] --model is required for this action")
                return 1
            capability = lm_actions[args.action]
            return asyncio.run(
                invoke_capability(capability, payload, args.provider)
            )
        elif args.command == "docker":
            payload = _load_payload(args.payload, args.payload_file, "--payload")
            if payload is None:
                return 1
            if args.via:
                payload["via"] = args.via
            if args.all:
                payload["all"] = True
            if args.container:
                payload["container"] = args.container
            if args.tail:
                payload["tail"] = args.tail
            if args.follow:
                payload["follow"] = True
            if args.since:
                payload["since"] = args.since
            if args.timestamps:
                payload["timestamps"] = True
            if args.target:
                payload["target"] = args.target
            if args.cmd:
                if args.cmd_arg:
                    payload["cmd"] = [args.cmd, *args.cmd_arg]
                else:
                    payload["cmd"] = args.cmd
            if args.user:
                payload["user"] = args.user
            if args.workdir:
                payload["workdir"] = args.workdir
            if args.env:
                payload["env"] = args.env
            if args.compose_file:
                payload["file"] = str(args.compose_file)
            if args.project:
                payload["project"] = args.project
            services: List[str] = []
            if args.services:
                services.extend(
                    [s.strip() for s in args.services.split(",") if s.strip()]
                )
            if args.service:
                services.extend([s for s in args.service if s])
            if services:
                payload["services"] = services
            if args.detach:
                payload["detach"] = True
            if args.progress:
                payload["progress"] = args.progress
            if args.pull:
                payload["pull"] = True
            if args.no_cache:
                payload["no_cache"] = True
            if args.quiet:
                payload["quiet"] = True
            if args.ignore_pull_failures:
                payload["ignore_pull_failures"] = True

            docker_actions = {
                "status": "docker.status",
                "ps": "docker.ps",
                "logs": "docker.logs",
                "images": "docker.images",
                "inspect": "docker.inspect",
                "exec": "docker.exec",
                "stats": "docker.stats",
                "compose-up": "docker.compose.up",
                "compose-down": "docker.compose.down",
                "compose-ps": "docker.compose.ps",
                "compose-logs": "docker.compose.logs",
                "compose-build": "docker.compose.build",
                "compose-pull": "docker.compose.pull",
            }
            capability = docker_actions[args.action]
            return asyncio.run(
                invoke_capability(capability, payload, args.provider)
            )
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
