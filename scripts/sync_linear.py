#!/usr/bin/env python3
"""
Linear Bi-directional Sync CLI

Synchronizes tasks between Linear and AAS Guild system.
Supports both one-time sync and continuous webhook mode.

Usage:
    python scripts/sync_linear.py                    # One-time sync
    python scripts/sync_linear.py --webhook          # Start webhook server
    python scripts/sync_linear.py --watch            # Continuous sync (every 5 min)
"""

import os
import sys
import asyncio
import argparse
from loguru import logger
from dotenv import load_dotenv

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.config import load_config
from core.linear_api_client import LinearAPIClient, LinearSyncManager, ConflictResolution
from core.linear_webhook import LinearWebhookHandler, setup_webhook_server
from meta_learning.orchestration.utils.guild_checkin_system import GuildCheckInSystem


async def sync_once(config):
    """Perform one-time bidirectional sync"""
    logger.info("🔄 Starting Linear Bi-directional Sync...")
    
    try:
        # Initialize Linear client
        linear_client = LinearAPIClient(
            api_key=config.linear_api_key,
            team_id=config.linear_team_id,
            rate_limit_per_minute=50
        )
        
        # Initialize Guild system
        guild_system = GuildCheckInSystem()
        
        # Initialize sync manager
        sync_manager = LinearSyncManager(
            linear_client=linear_client,
            guild_system=guild_system,
            conflict_strategy=ConflictResolution.NEWEST_WINS
        )
        
        # Perform sync
        results = await sync_manager.sync_bidirectional()
        
        # Display results
        logger.success("✅ Sync completed successfully!")
        logger.info(f"Linear → AAS: {results['linear_to_aas']}")
        logger.info(f"AAS → Linear: {results['aas_to_linear']}")
        
        if results['conflicts'] > 0:
            logger.warning(f"⚠️  {results['conflicts']} conflicts detected")
        
        if results['errors']:
            logger.error(f"❌ {len(results['errors'])} errors occurred")
            for error in results['errors'][:5]:  # Show first 5 errors
                logger.error(f"  - {error}")
        
        # Display metrics
        metrics = sync_manager.get_sync_metrics()
        logger.info(f"📊 Sync metrics: {metrics}")
        
        return results
        
    except Exception as e:
        logger.exception(f"❌ Sync failed: {e}")
        return None


async def sync_watch(config, interval: int = 300):
    """Continuous sync mode (default: every 5 minutes)"""
    logger.info(f"👀 Starting watch mode (sync every {interval}s)...")
    
    while True:
        try:
            await sync_once(config)
        except Exception as e:
            logger.error(f"Sync iteration failed: {e}")
        
        logger.info(f"⏰ Next sync in {interval}s...")
        await asyncio.sleep(interval)


async def webhook_mode(config, host: str = "0.0.0.0", port: int = 8080):
    """Start webhook server for real-time sync"""
    logger.info("🌐 Starting webhook mode...")
    
    try:
        # Initialize Linear client
        linear_client = LinearAPIClient(
            api_key=config.linear_api_key,
            team_id=config.linear_team_id
        )
        
        # Initialize Guild system
        guild_system = GuildCheckInSystem()
        
        # Initialize sync manager
        sync_manager = LinearSyncManager(
            linear_client=linear_client,
            guild_system=guild_system,
            conflict_strategy=ConflictResolution.NEWEST_WINS
        )
        
        # Initialize webhook handler
        webhook_secret = getattr(config, 'linear_webhook_secret', None)
        webhook_handler = LinearWebhookHandler(
            sync_manager=sync_manager,
            webhook_secret=webhook_secret
        )
        
        # Start webhook server
        await setup_webhook_server(webhook_handler, host=host, port=port)
        
    except Exception as e:
        logger.exception(f"Webhook server failed: {e}")


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="Linear Bi-directional Sync Tool")
    parser.add_argument(
        "--webhook",
        action="store_true",
        help="Start webhook server for real-time sync"
    )
    parser.add_argument(
        "--watch",
        action="store_true",
        help="Continuous sync mode (every 5 minutes)"
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=300,
        help="Sync interval in seconds (default: 300)"
    )
    parser.add_argument(
        "--host",
        type=str,
        default="0.0.0.0",
        help="Webhook server host (default: 0.0.0.0)"
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8080,
        help="Webhook server port (default: 8080)"
    )
    
    args = parser.parse_args()
    
    # Load config
    try:
        config = load_config(use_db=False)
        
        if not config.linear_api_key or not config.linear_team_id:
            logger.error(
                "❌ Linear configuration missing. Please set LINEAR_API_KEY and LINEAR_TEAM_ID in .env"
            )
            sys.exit(1)
        
    except Exception as e:
        logger.error(f"❌ Failed to load config: {e}")
        sys.exit(1)
    
    # Run appropriate mode
    if args.webhook:
        asyncio.run(webhook_mode(config, host=args.host, port=args.port))
    elif args.watch:
        asyncio.run(sync_watch(config, interval=args.interval))
    else:
        asyncio.run(sync_once(config))


if __name__ == "__main__":
    main()
