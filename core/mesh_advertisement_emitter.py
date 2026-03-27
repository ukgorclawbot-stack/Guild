"""Mesh capability advertisement emitter.

Automatically discovers and publishes local capabilities to the mesh directory.
Emits advertisements via event bus with TTL-based refresh.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional

from loguru import logger


class MeshAdvertisementEmitter:
    """Emits capability advertisements to the mesh directory.

    Discovers local capabilities and publishes them as MeshCapabilityAdvertisement
    messages via the event bus. Handles refresh scheduling based on TTL.
    """

    def __init__(
        self,
        hub: Any,
        event_bus: Optional[Any] = None,
        ttl_sec: int = 30,
        refresh_interval_sec: Optional[int] = None,
    ) -> None:
        """Initialize advertisement emitter.

        Args:
            hub: Hub instance for capability discovery
            event_bus: Event bus for publishing (optional)
            ttl_sec: TTL in seconds for advertisements (default 30)
            refresh_interval_sec: Refresh interval (default ttl_sec // 2 for safety margin)
        """
        self.hub = hub
        self.event_bus = event_bus
        self.ttl_sec = max(1, ttl_sec)
        self.refresh_interval_sec = refresh_interval_sec or (self.ttl_sec // 2)
        self._running = False
        self._refresh_task: Optional[asyncio.Task] = None
        self._last_advertised: Dict[str, datetime] = {}

        logger.info(
            f"MeshAdvertisementEmitter initialized (ttl={ttl_sec}s, "
            f"refresh={self.refresh_interval_sec}s)"
        )

    async def start(self) -> None:
        """Start the advertisement emitter (begins refresh loop)."""
        if self._running:
            logger.warning("Advertisement emitter already running")
            return

        self._running = True
        self._refresh_task = asyncio.create_task(self._refresh_loop())
        logger.info("Advertisement emitter started")

    async def stop(self) -> None:
        """Stop the advertisement emitter."""
        if not self._running:
            return

        self._running = False
        if self._refresh_task:
            self._refresh_task.cancel()
            try:
                await self._refresh_task
            except asyncio.CancelledError:
                pass
        logger.info("Advertisement emitter stopped")

    async def _refresh_loop(self) -> None:
        """Main refresh loop: discover and emit advertisements periodically."""
        while self._running:
            try:
                await self._discover_and_emit()
                await asyncio.sleep(self.refresh_interval_sec)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in advertisement refresh loop: {e}")
                await asyncio.sleep(1)

    async def _discover_and_emit(self) -> None:
        """Discover local capabilities and emit advertisements."""
        try:
            capabilities = self._discover_capabilities()
            now = datetime.now(timezone.utc)

            for capability_id, component_id in capabilities:
                # Check if we need to refresh (TTL / 2 interval)
                if not self._should_refresh(capability_id, now):
                    continue

                advertisement = self._build_advertisement(
                    capability_id=capability_id,
                    component_id=component_id,
                    emitted_utc=now,
                )

                await self._emit_advertisement(advertisement)
                self._last_advertised[capability_id] = now

        except Exception as e:
            logger.error(f"Failed to discover and emit capabilities: {e}")

    def _discover_capabilities(self) -> List[tuple[str, str]]:
        """Discover local capabilities from hub.

        Returns:
            List of (capability_id, component_id) tuples
        """
        capabilities = []

        try:
            # Try to get from plugin manager
            if hasattr(self.hub, "plugin_manager"):
                pm = self.hub.plugin_manager
                if hasattr(pm, "capabilities"):
                    caps = pm.capabilities
                    if hasattr(caps, "_registry"):
                        # Get all registered capabilities
                        for cap_id, providers in caps._registry.items():
                            if providers:
                                # Use first provider's component
                                provider = providers[0]
                                component_id = getattr(
                                    provider, "component", f"plugin.{provider.plugin}"
                                )
                                capabilities.append((cap_id, component_id))
        except Exception as e:
            logger.debug(f"Failed to discover capabilities: {e}")

        return capabilities

    def _should_refresh(self, capability_id: str, now: datetime) -> bool:
        """Check if capability should be refreshed.

        Args:
            capability_id: Capability identifier
            now: Current time

        Returns:
            True if refresh is needed
        """
        last = self._last_advertised.get(capability_id)
        if last is None:
            return True

        elapsed = (now - last).total_seconds()
        return elapsed >= self.refresh_interval_sec

    def _build_advertisement(
        self,
        capability_id: str,
        component_id: str,
        emitted_utc: datetime,
    ) -> Dict[str, Any]:
        """Build a MeshCapabilityAdvertisement.

        Args:
            capability_id: Capability identifier (name@version)
            component_id: Component providing the capability
            emitted_utc: Emission timestamp

        Returns:
            Advertisement dictionary
        """
        # Parse capability_id
        if "@" in capability_id:
            name, version = capability_id.rsplit("@", 1)
        else:
            name, version = capability_id, "1.0.0"

        instance_id = getattr(self.hub, "instance_id", "unknown")
        hive_id = getattr(self.hub, "hive_id", "local")

        return {
            "schemaName": "MeshCapabilityAdvertisement",
            "schemaVersion": "1.0.0",
            "capabilityId": capability_id,
            "capability": {
                "name": name,
                "version": version,
            },
            "provider": {
                "hiveId": hive_id,
                "instanceId": instance_id,
                "componentId": component_id,
            },
            "transports": ["event_bus"],
            "emittedUtc": emitted_utc.isoformat(),
            "ttlSec": self.ttl_sec,
            "labels": {
                "tier": "hive",
                "advertiser": "emitter",
            },
        }

    async def _emit_advertisement(self, advertisement: Dict[str, Any]) -> None:
        """Emit advertisement via event bus.

        Args:
            advertisement: Advertisement dictionary
        """
        if not self.event_bus:
            logger.debug(
                f"No event bus; skipping emission of {advertisement['capabilityId']}"
            )
            return

        try:
            # Create event envelope
            envelope = {
                "schemaName": "EventEnvelope",
                "schemaVersion": "1.0.0",
                "kind": "mesh",
                "topic": "mesh.capability.advertise.v1",
                "emitted_utc": datetime.now(timezone.utc).isoformat(),
                "payload": advertisement,
                "source": {
                    "component": "mesh-advertiser",
                    "instanceId": advertisement["provider"]["instanceId"],
                },
            }

            # Publish via event bus
            await self.event_bus.publish(envelope)
            logger.debug(f"Advertised {advertisement['capabilityId']} to mesh")

        except Exception as e:
            logger.error(f"Failed to emit advertisement: {e}")

    async def emit_once(
        self,
        capability_id: str,
        component_id: str,
    ) -> None:
        """Emit a single advertisement immediately (without refresh loop).

        Args:
            capability_id: Capability identifier
            component_id: Component providing the capability
        """
        try:
            now = datetime.now(timezone.utc)
            advertisement = self._build_advertisement(
                capability_id=capability_id,
                component_id=component_id,
                emitted_utc=now,
            )
            await self._emit_advertisement(advertisement)
            self._last_advertised[capability_id] = now
            logger.info(f"Emitted advertisement for {capability_id}")
        except Exception as e:
            logger.error(f"Failed to emit advertisement for {capability_id}: {e}")

    def get_advertised_capabilities(self) -> List[str]:
        """Get list of advertised capability IDs.

        Returns:
            Sorted list of capability IDs
        """
        return sorted(self._last_advertised.keys())

    def get_stats(self) -> Dict[str, Any]:
        """Get emitter statistics.

        Returns:
            Dictionary with advertised count and last emission times
        """
        return {
            "advertised_count": len(self._last_advertised),
            "advertised_capabilities": self.get_advertised_capabilities(),
            "running": self._running,
            "ttl_sec": self.ttl_sec,
            "refresh_interval_sec": self.refresh_interval_sec,
        }
