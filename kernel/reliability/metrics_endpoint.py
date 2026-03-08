"""
Prometheus HTTP Metrics Endpoint

Provides HTTP endpoint for Prometheus scraping metrics.
Compatible with standard Prometheus configurations.
"""

from typing import Optional, Dict, Any, Callable
import asyncio
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


class PrometheusMetricsEndpoint:
    """HTTP endpoint for Prometheus metrics scraping"""

    def __init__(self, port: int = 9090, path: str = "/metrics"):
        """
        Initialize metrics endpoint

        Args:
            port: HTTP server port
            path: URL path for metrics endpoint
        """
        self.port = port
        self.path = path
        self.server = None
        self._running = False

    async def start(self) -> None:
        """Start the metrics HTTP server"""
        try:
            # Try to import aiohttp for HTTP server
            from aiohttp import web
            from kernel.reliability.metrics import get_collector

            collector = get_collector()

            async def metrics_handler(request):
                """Handle /metrics requests"""
                metrics_bytes = collector.get_metrics_bytes()
                # aiohttp doesn't allow charset in headers, so we just use the base type
                response = web.Response(
                    body=metrics_bytes,
                    content_type="text/plain",
                )
                # Manually set the full content-type header with version
                response.headers["Content-Type"] = "text/plain; version=0.0.4; charset=utf-8"
                return response

            async def health_handler(request):
                """Handle /health requests"""
                return web.json_response(
                    {
                        "status": "ok",
                        "timestamp": datetime.utcnow().isoformat(),
                    }
                )

            app = web.Application()
            app.router.add_get(self.path, metrics_handler)
            app.router.add_get("/health", health_handler)

            runner = web.AppRunner(app)
            await runner.setup()
            site = web.TCPSite(runner, "0.0.0.0", self.port)
            await site.start()

            self.server = (runner, site)
            self._running = True
            logger.info(
                f"Prometheus metrics endpoint started on port {self.port} at {self.path}"
            )

        except ImportError:
            logger.warning(
                "aiohttp not installed - metrics HTTP endpoint not available"
            )
        except Exception as e:
            logger.error(f"Failed to start metrics endpoint: {e}")

    async def stop(self) -> None:
        """Stop the metrics HTTP server"""
        if self.server:
            runner, site = self.server
            await runner.cleanup()
            self._running = False
            logger.info("Prometheus metrics endpoint stopped")

    @property
    def is_running(self) -> bool:
        """Check if endpoint is running"""
        return self._running


# Global metrics endpoint instance
_endpoint: Optional[PrometheusMetricsEndpoint] = None


def get_metrics_endpoint(port: int = 9090, path: str = "/metrics"):
    """Get or create global metrics endpoint"""
    global _endpoint
    if _endpoint is None:
        _endpoint = PrometheusMetricsEndpoint(port, path)
    return _endpoint


async def start_metrics_endpoint(port: int = 9090) -> PrometheusMetricsEndpoint:
    """Start metrics HTTP endpoint"""
    endpoint = get_metrics_endpoint(port)
    if not endpoint.is_running:
        await endpoint.start()
    return endpoint


async def stop_metrics_endpoint() -> None:
    """Stop metrics HTTP endpoint"""
    global _endpoint
    if _endpoint and _endpoint.is_running:
        await _endpoint.stop()
