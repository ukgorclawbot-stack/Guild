#!/usr/bin/env python3
"""
Scheduled Zyte discovery job.
Reads config.yaml plugins.zyte_repo_discovery.scheduled_discovery settings and runs discovery.
Can be invoked by Task Scheduler / cron.
"""

import asyncio
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from loguru import logger

try:
    import yaml  # type: ignore
except Exception:
    yaml = None

from core.managers import ManagerHub
from core.plugin_manager import PluginManager


async def run_job() -> int:
    hub = ManagerHub.create()
    plugin_mgr = PluginManager(hub)
    plugin_mgr.discover()

    # Default criteria
    language = "python"
    topics = ["automation"]
    min_stars = 50
    limit = 20
    export = "artifacts/repo_candidates.json"

    # Read config.yaml if available
    cfg = Path("config.yaml")
    if yaml and cfg.exists():
        try:
            data = yaml.safe_load(cfg.read_text(encoding="utf-8")) or {}
            plugins = data.get("plugins", {}) or {}
            pcfg = plugins.get("zyte_repo_discovery", {}) or {}
            sched = pcfg.get("scheduled_discovery", {}) or {}
            if sched.get("enabled"):
                criteria = sched.get("criteria", {}) or {}
                language = criteria.get("language", language)
                topics = criteria.get("topics", topics)
                min_stars = criteria.get("min_stars", min_stars)
                limit = criteria.get("limit", limit)
                export = pcfg.get("export_path", export)
        except Exception as e:
            logger.debug(f"yaml parse failed: {e}")

    instance = await plugin_mgr.start_plugin("zyte_repo_discovery")
    if not instance:
        logger.error("zyte_repo_discovery plugin not available")
        return 1

    service = getattr(instance, "service", None)
    if service is None:
        logger.error("Plugin service not exposed")
        return 1

    logger.info(
        f"Running Zyte discovery job: lang={language}, topics={topics}, stars>={min_stars}, limit={limit}"
    )
    repos = await service.discover(
        language=language, topics=topics, min_stars=min_stars, limit=limit
    )
    results = await service.analyze_repos(repos, include_recommendations=True)
    ok = await service.export_analysis(results, format_type="json", destination=export)
    if ok:
        logger.info(f"Exported analysis to {export}")
    await plugin_mgr.stop_plugin("zyte_repo_discovery")
    return 0


def main() -> int:
    try:
        return asyncio.run(run_job())
    except Exception as e:
        logger.error(f"Discovery job failed: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
