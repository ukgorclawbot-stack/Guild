"""Zyte Repository Discovery Plugin - Main Entry Point."""

from loguru import logger


class ZyteRepoDiscoveryPlugin:
    def __init__(self, hub):
        self.hub = hub
        from plugins.zyte_repo_discovery.services.discovery import (
            RepositoryDiscoveryService,
        )

        config = getattr(hub, "config", {})
        self.service = RepositoryDiscoveryService(config)

    def setup(self):
        """Register commands and health checks with the hub."""
        logger.info("Registering Zyte Repository Discovery plugin...")

        # Register command handlers
        self.hub.register_command(
            "zyte.discover_repositories",
            self.service.discover,
            description="Discover GitHub repositories using Zyte",
        )
        self.hub.register_command(
            "zyte.analyze_repositories",
            self.service.analyze_repos,
            description="Analyze discovered repositories",
        )
        self.hub.register_command(
            "zyte.export_analysis",
            self.service.export_analysis,
            description="Export analysis results",
        )
        self.hub.register_command(
            "zyte.get_cached_results",
            self.service.get_cached_results,
            description="Retrieve cached discovery results",
        )

        # Register health checks
        self.hub.register_health_check(
            "zyte_connectivity",
            self.service.health_check_zyte,
            interval=3600,  # Check hourly
        )

        logger.info("Zyte Repository Discovery plugin registered successfully")
        return True

    def shutdown(self):
        """Optional clean-up."""
        return True


def register(hub):
    """Factory function used by PluginManager to instantiate plugin."""
    return ZyteRepoDiscoveryPlugin(hub)


__all__ = ["register", "ZyteRepoDiscoveryPlugin"]
