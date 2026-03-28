#!/usr/bin/env python3
"""
Mesh Event Subscriber - Listens to NATS mesh events and updates topology.

Subscribes to mesh.* topics from NATS and triggers topology updates:
- mesh.provider.joined: Add provider to topology
- mesh.provider.left: Remove provider from topology
- mesh.provider.discovered: Update provider capabilities
- mesh.provider.failed: Mark provider as unhealthy
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Optional, Any, Callable, Dict
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


class MeshEventSubscriber:
    """Subscribes to NATS mesh events and updates topology."""

    def __init__(self):
        """Initialize mesh event subscriber."""
        self._nats_client: Optional[Any] = None
        self._subscriptions: Dict[str, Any] = {}
        self._event_handlers: Dict[str, list[Callable]] = {
            "mesh.provider.joined": [],
            "mesh.provider.left": [],
            "mesh.provider.discovered": [],
            "mesh.provider.failed": [],
        }
        self._running = False

    async def start(self, nats_url: str) -> bool:
        """Start listening to NATS mesh events.

        Args:
            nats_url: NATS server URL (e.g., "nats://localhost:4222")

        Returns:
            True if subscription started, False otherwise
        """
        try:
            # Try to import nats-py
            try:
                import nats
            except ImportError:
                logger.warning("nats-py not installed; mesh event subscriber disabled")
                return False

            # Connect to NATS
            self._nats_client = await nats.connect(nats_url)
            self._running = True
            logger.info(f"Connected to NATS at {nats_url}")

            # Subscribe to mesh event topics
            await self._subscribe_to_topics()

            return True
        except Exception as e:
            logger.error(f"Failed to start mesh event subscriber: {e}")
            self._running = False
            return False

    async def _subscribe_to_topics(self) -> None:
        """Subscribe to all mesh.* event topics."""
        if not self._nats_client or not self._running:
            return

        topics = [
            "mesh.provider.joined",
            "mesh.provider.left",
            "mesh.provider.discovered",
            "mesh.provider.failed",
        ]

        for topic in topics:
            try:
                sub = await self._nats_client.subscribe(topic, cb=self._handle_event)
                self._subscriptions[topic] = sub
                logger.debug(f"Subscribed to {topic}")
            except Exception as e:
                logger.error(f"Failed to subscribe to {topic}: {e}")

    async def _handle_event(self, msg: Any) -> None:
        """Handle incoming NATS event.

        Args:
            msg: NATS message
        """
        try:
            # Parse message
            payload = json.loads(msg.data.decode())
            topic = msg.subject

            logger.debug(f"Received mesh event: {topic}")

            # Call registered handlers
            if topic in self._event_handlers:
                for handler in self._event_handlers[topic]:
                    try:
                        if asyncio.iscoroutinefunction(handler):
                            await handler(payload)
                        else:
                            handler(payload)
                    except Exception as e:
                        logger.error(f"Error in event handler for {topic}: {e}")
        except Exception as e:
            logger.error(f"Error handling NATS message: {e}")

    def register_handler(self, topic: str, handler: Callable) -> None:
        """Register a handler for a mesh event topic.

        Args:
            topic: Topic to handle (e.g., "mesh.provider.joined")
            handler: Callable to execute when event is received
        """
        if topic in self._event_handlers:
            self._event_handlers[topic].append(handler)
            logger.debug(f"Registered handler for {topic}")
        else:
            logger.warning(f"Unknown topic: {topic}")

    async def stop(self) -> None:
        """Stop listening to NATS events."""
        self._running = False

        # Unsubscribe from all topics
        for sub in self._subscriptions.values():
            try:
                await sub.unsubscribe()
            except Exception as e:
                logger.error(f"Error unsubscribing: {e}")

        # Close NATS connection
        if self._nats_client:
            try:
                await self._nats_client.close()
            except Exception as e:
                logger.error(f"Error closing NATS connection: {e}")

        self._nats_client = None
        self._subscriptions.clear()
        logger.info("Mesh event subscriber stopped")

    def is_running(self) -> bool:
        """Check if subscriber is running.

        Returns:
            True if connected and running
        """
        return self._running and self._nats_client is not None


class MeshEventIntegration:
    """Integration between NATS events and topology/metrics updates."""

    def __init__(
        self,
        topology_detector: Optional[Any] = None,
        metrics_hub: Optional[Any] = None,
        alert_generator: Optional[Any] = None,
    ):
        """Initialize integration.

        Args:
            topology_detector: TopologyDetector instance for provider tracking
            metrics_hub: MetricsHub instance for metrics aggregation
            alert_generator: EventAlertGenerator instance for alert generation
        """
        self.subscriber = MeshEventSubscriber()
        self.topology_detector = topology_detector
        self.metrics_hub = metrics_hub
        self.alert_generator = alert_generator

    async def start(self, nats_url: str) -> bool:
        """Start listening to mesh events.

        Args:
            nats_url: NATS server URL

        Returns:
            True if started successfully
        """
        # Register handlers
        self.subscriber.register_handler(
            "mesh.provider.joined", self._handle_provider_joined
        )
        self.subscriber.register_handler(
            "mesh.provider.left", self._handle_provider_left
        )
        self.subscriber.register_handler(
            "mesh.provider.discovered",
            self._handle_provider_discovered,
        )
        self.subscriber.register_handler(
            "mesh.provider.failed", self._handle_provider_failed
        )

        # Start subscriber
        return await self.subscriber.start(nats_url)

    async def stop(self) -> None:
        """Stop listening to events."""
        await self.subscriber.stop()

    def _handle_provider_joined(self, event: Dict[str, Any]) -> None:
        """Handle provider.joined event.

        Args:
            event: Event payload
        """
        try:
            provider_key = event.get("provider_key")
            capabilities = event.get("capabilities", [])
            metadata = event.get("metadata", {})

            if not provider_key or not self.topology_detector:
                return

            self.topology_detector.add_provider(
                provider_key=provider_key,
                capabilities=set(capabilities),
                metadata=metadata,
            )

            logger.info(f"Added provider to topology: {provider_key}")

            # Trigger alert generation if metrics available
            self._trigger_alerts()
        except Exception as e:
            logger.error(f"Error handling provider.joined event: {e}")

    def _handle_provider_left(self, event: Dict[str, Any]) -> None:
        """Handle provider.left event.

        Args:
            event: Event payload
        """
        try:
            provider_key = event.get("provider_key")

            if not provider_key or not self.topology_detector:
                return

            self.topology_detector.remove_provider(provider_key)
            logger.info(f"Removed provider from topology: {provider_key}")

            # Trigger alert generation
            self._trigger_alerts()
        except Exception as e:
            logger.error(f"Error handling provider.left event: {e}")

    def _handle_provider_discovered(self, event: Dict[str, Any]) -> None:
        """Handle provider.discovered event (capability discovery).

        Args:
            event: Event payload
        """
        try:
            provider_key = event.get("provider_key")
            capabilities = event.get("capabilities", [])

            if not provider_key or not self.topology_detector:
                return

            # Update provider with discovered capabilities
            self.topology_detector.add_provider(
                provider_key=provider_key,
                capabilities=set(capabilities),
            )

            logger.info(
                f"Updated provider capabilities: {provider_key} "
                f"-> {len(capabilities)} capabilities"
            )

            # Trigger alert generation
            self._trigger_alerts()
        except Exception as e:
            logger.error(f"Error handling provider.discovered event: {e}")

    def _handle_provider_failed(self, event: Dict[str, Any]) -> None:
        """Handle provider.failed event.

        Args:
            event: Event payload
        """
        try:
            provider_key = event.get("provider_key")
            reason = event.get("reason", "unknown")

            if not provider_key:
                return

            logger.warning(f"Provider failed: {provider_key} (reason: {reason})")

            # If topology detector available, remove provider
            if self.topology_detector:
                self.topology_detector.remove_provider(provider_key)

            # Trigger alert generation
            self._trigger_alerts()
        except Exception as e:
            logger.error(f"Error handling provider.failed event: {e}")

    def _trigger_alerts(self) -> None:
        """Generate alerts from current metrics."""
        try:
            if (
                not self.alert_generator
                or not self.metrics_hub
                or not self.topology_detector
            ):
                return

            # Get current metrics
            metrics = self.topology_detector.get_stats()

            # Generate alerts
            alerts = self.alert_generator.generate_alerts(metrics)

            if alerts:
                logger.info(f"Generated {len(alerts)} alerts from topology change")
        except Exception as e:
            logger.error(f"Error generating alerts: {e}")


# Global singleton
_MESH_EVENT_SUBSCRIBER: Optional[MeshEventIntegration] = None


def get_mesh_event_subscriber() -> MeshEventIntegration:
    """Get singleton mesh event integration instance.

    Returns:
        MeshEventIntegration instance
    """
    global _MESH_EVENT_SUBSCRIBER
    if _MESH_EVENT_SUBSCRIBER is None:
        # Import here to avoid circular imports
        from core.mesh.topology_detector import get_topology_detector
        from core.metrics.hub import get_metrics_hub
        from core.events.alert_generator import get_alert_generator

        _MESH_EVENT_SUBSCRIBER = MeshEventIntegration(
            topology_detector=get_topology_detector(),
            metrics_hub=get_metrics_hub(),
            alert_generator=get_alert_generator(),
        )
    return _MESH_EVENT_SUBSCRIBER


def reset_mesh_event_subscriber() -> None:
    """Reset singleton (for testing)."""
    global _MESH_EVENT_SUBSCRIBER
    _MESH_EVENT_SUBSCRIBER = None
