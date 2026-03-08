#!/usr/bin/env python3
"""
Omnidirectional Metrics HTTP Server

Exposes /metrics endpoint on port 8000 for Prometheus scraping.
This server provides observability for Lane B/C/D runtime metrics.

Usage:
    python scripts/omnidirectional_metrics_server.py [--port 8000]
"""

import asyncio
import argparse
import logging
import signal
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from kernel.reliability.metrics_endpoint import start_metrics_endpoint, stop_metrics_endpoint

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class MetricsServer:
    """Manages the omnidirectional metrics HTTP server"""

    def __init__(self, port: int = 8000):
        self.port = port
        self.endpoint = None
        self.shutdown_event = asyncio.Event()

    async def start(self):
        """Start the metrics server"""
        logger.info(f"Starting omnidirectional metrics server on port {self.port}...")
        
        try:
            self.endpoint = await start_metrics_endpoint(port=self.port)
            logger.info(f"✅ Metrics server running on http://localhost:{self.port}/metrics")
            logger.info(f"✅ Health check available at http://localhost:{self.port}/health")
            logger.info("Press Ctrl+C to stop the server...")
            
            # Keep the server running until shutdown signal
            while not self.shutdown_event.is_set():
                await asyncio.sleep(1)
            
        except Exception as e:
            logger.error(f"❌ Failed to start metrics server: {e}")
            raise
        finally:
            await self.stop()

    async def stop(self):
        """Stop the metrics server"""
        logger.info("Stopping metrics server...")
        await stop_metrics_endpoint()
        logger.info("✅ Metrics server stopped")

    def signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        logger.info(f"Received signal {signum}, initiating graceful shutdown...")
        self.shutdown_event.set()


async def main(port: int = 8000) -> int:
    """
    Main entry point for metrics server
    
    Args:
        port: HTTP server port (default: 8000)
        
    Returns:
        Exit code (0 for success)
    """
    server = MetricsServer(port=port)
    
    try:
        await server.start()
        return 0
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
        server.shutdown_event.set()
        return 0
    except Exception as e:
        logger.error(f"Server error: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Omnidirectional Metrics HTTP Server"
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="HTTP server port (default: 8000)"
    )
    
    args = parser.parse_args()
    
    # Run server
    exit_code = asyncio.run(main(port=args.port))
    sys.exit(exit_code)
