"""
Chaos Engineering Tests for Distributed Autonomy (Track 5)

Chaos scenarios for testing distributed autonomy resilience under adverse conditions.

Chaos Scenarios:
- Network latency injection
- Node failure simulation
- Leader election storms
- Incident spike handling
- Memory pressure scenarios
"""

import random
import time
from dataclasses import dataclass, field
from datetime import datetime, UTC
from enum import Enum
from typing import Optional, Dict, Any, List, Callable
import asyncio


class ChaosType(Enum):
    """Types of chaos scenarios"""

    NETWORK_LATENCY = "network_latency"
    NODE_FAILURE = "node_failure"
    LEADER_ELECTION_STORM = "leader_election_storm"
    INCIDENT_SPIKE = "incident_spike"
    MEMORY_PRESSURE = "memory_pressure"


@dataclass
class ChaosInjection:
    """Describes a chaos injection event"""

    chaos_type: ChaosType
    target_node: Optional[str] = None
    duration_sec: float = 5.0
    intensity: float = 1.0  # 0.0 to 1.0
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    resolved_at: Optional[str] = None

    def is_active(self) -> bool:
        """Check if chaos injection is currently active"""
        return self.resolved_at is None


@dataclass
class ChaosMetrics:
    """Metrics collected during chaos testing"""

    total_injections: int = 0
    active_injections: int = 0
    resolved_injections: int = 0
    incidents_during_chaos: int = 0
    successful_routes_during_chaos: int = 0
    failed_routes_during_chaos: int = 0
    avg_latency_increase_percent: float = 0.0
    node_failures_detected: int = 0
    leader_changes_during_storm: int = 0
    recovery_time_ms: Dict[str, float] = field(default_factory=dict)


class ChaosScenario:
    """Base class for chaos scenarios"""

    def __init__(self):
        self.injections: List[ChaosInjection] = []
        self.metrics = ChaosMetrics()
        self.event_log: List[Dict[str, Any]] = []
        self.start_time: Optional[float] = None

    def _log_event(self, event_type: str, message: str, **kwargs: Any) -> None:
        """Log chaos event"""
        self.event_log.append(
            {
                "timestamp": datetime.now(UTC).isoformat(),
                "event_type": event_type,
                "message": message,
                **kwargs,
            }
        )

    def inject_chaos(
        self,
        chaos_type: ChaosType,
        target_node: Optional[str] = None,
        duration_sec: float = 5.0,
        intensity: float = 1.0,
    ) -> ChaosInjection:
        """Inject chaos into the system"""
        injection = ChaosInjection(
            chaos_type=chaos_type,
            target_node=target_node,
            duration_sec=duration_sec,
            intensity=intensity,
        )
        self.injections.append(injection)
        self.metrics.total_injections += 1
        self.metrics.active_injections += 1
        self._log_event(
            "chaos_injected",
            f"Chaos injected: {chaos_type.value}",
            target=target_node,
            intensity=intensity,
        )
        return injection

    def resolve_chaos(self, injection: ChaosInjection) -> None:
        """Resolve a chaos injection"""
        injection.resolved_at = datetime.now(UTC).isoformat()
        self.metrics.active_injections -= 1
        self.metrics.resolved_injections += 1
        self._log_event(
            "chaos_resolved",
            f"Chaos resolved: {injection.chaos_type.value}",
            target=injection.target_node,
        )

    async def run(self) -> None:
        """Run the chaos scenario (to be overridden)"""
        raise NotImplementedError

    def get_metrics(self) -> ChaosMetrics:
        """Get collected metrics"""
        return self.metrics


class NetworkLatencyChaosScenario(ChaosScenario):
    """Chaos: Network latency injection

    Injects varying network latency to test resilience.
    """

    async def run(self) -> None:
        """Run network latency chaos"""
        self.start_time = time.time()
        self._log_event("scenario_started", "Network latency chaos scenario started")

        # Inject latency on specific node
        injection = self.inject_chaos(
            ChaosType.NETWORK_LATENCY,
            target_node="node-1",
            duration_sec=2.0,
            intensity=0.8,
        )

        # Simulate routing with latency
        await self._route_with_latency(injection)

        self.resolve_chaos(injection)
        self._log_event(
            "scenario_completed", "Network latency chaos scenario completed"
        )

    async def _route_with_latency(self, injection: ChaosInjection) -> None:
        """Simulate incident routing with injected latency"""
        base_latency = 10.0
        for _ in range(5):
            # Calculate latency with chaos
            if injection.is_active():
                latency = base_latency * (1 + injection.intensity * 5)
            else:
                latency = base_latency

            self.metrics.incidents_during_chaos += 1
            if random.random() > 0.1:  # 90% success rate
                self.metrics.successful_routes_during_chaos += 1
            else:
                self.metrics.failed_routes_during_chaos += 1

            await asyncio.sleep(0.2)


class NodeFailureChaosScenario(ChaosScenario):
    """Chaos: Node failure simulation

    Simulates node failures and recovery.
    """

    async def run(self) -> None:
        """Run node failure chaos"""
        self.start_time = time.time()
        self._log_event("scenario_started", "Node failure chaos scenario started")

        # Inject node failure
        injection = self.inject_chaos(
            ChaosType.NODE_FAILURE,
            target_node="node-2",
            duration_sec=2.0,
            intensity=1.0,
        )

        # Simulate node detection and failover
        await self._handle_node_failure(injection)

        self.resolve_chaos(injection)
        self._log_event("scenario_completed", "Node failure chaos scenario completed")

    async def _handle_node_failure(self, injection: ChaosInjection) -> None:
        """Simulate node failure detection and recovery"""
        # Detect failure
        self.metrics.node_failures_detected += 1
        self._log_event(
            "failure_detected",
            f"Node failure detected: {injection.target_node}",
        )

        # Failover period
        failover_start = time.time()
        await asyncio.sleep(0.5)

        # Recovery
        recovery_time = (time.time() - failover_start) * 1000
        if injection.target_node:
            self.metrics.recovery_time_ms[injection.target_node] = recovery_time
        self._log_event(
            "node_recovered",
            f"Node {injection.target_node} recovered",
            recovery_time_ms=recovery_time,
        )
        election_interval = 0.5 * (
            1 - injection.intensity
        )  # Shorter intervals with chaos
        for _ in range(4):
            self.metrics.leader_changes_during_storm += 1
            self._log_event(
                "election_triggered",
                "Leader election triggered during storm",
            )
            await asyncio.sleep(election_interval)


class LeaderElectionStormChaosScenario(ChaosScenario):
    """Chaos: Leader election storm

    Simulates repeated rapid leader elections.
    """

    async def run(self) -> None:
        """Run leader election storm chaos"""
        self.start_time = time.time()
        self._log_event(
            "scenario_started", "Leader election storm chaos scenario started"
        )

        # Inject election storm
        injection = self.inject_chaos(
            ChaosType.LEADER_ELECTION_STORM,
            duration_sec=2.0,
            intensity=0.9,
        )

        # Simulate rapid elections
        await self._trigger_elections(injection)

        self.resolve_chaos(injection)
        self._log_event(
            "scenario_completed", "Leader election storm chaos scenario completed"
        )

    async def _trigger_elections(self, injection: ChaosInjection) -> None:
        """Simulate rapid leader elections"""
        election_interval = 0.5 * (
            1 - injection.intensity
        )  # Shorter intervals with chaos
        for _ in range(4):
            self.metrics.leader_changes_during_storm += 1
            self._log_event(
                "election_triggered",
                "Leader election triggered during storm",
            )
            await asyncio.sleep(election_interval)


class IncidentSpikeChaosScenario(ChaosScenario):
    """Chaos: Incident spike handling

    Simulates sudden spike in incident volume.
    """

    async def run(self) -> None:
        """Run incident spike chaos"""
        self.start_time = time.time()
        self._log_event("scenario_started", "Incident spike chaos scenario started")

        # Inject incident spike
        injection = self.inject_chaos(
            ChaosType.INCIDENT_SPIKE,
            duration_sec=2.0,
            intensity=1.0,
        )

        # Simulate spike handling
        await self._handle_spike(injection)

        self.resolve_chaos(injection)
        self._log_event("scenario_completed", "Incident spike chaos scenario completed")

    async def _handle_spike(self, injection: ChaosInjection) -> None:
        """Simulate handling incident spike"""
        base_rate = 10  # incidents per second
        spike_multiplier = 10 * injection.intensity

        # Spike period
        for _ in range(3):
            incidents = int(base_rate * spike_multiplier)
            self.metrics.incidents_during_chaos += incidents

            # Route with degraded performance
            success_rate = 0.7 - (
                0.2 * injection.intensity
            )  # Lower success under spike
            for _ in range(incidents):
                if random.random() < success_rate:
                    self.metrics.successful_routes_during_chaos += 1
                else:
                    self.metrics.failed_routes_during_chaos += 1

            await asyncio.sleep(0.1)


class MemoryPressureChaosScenario(ChaosScenario):
    """Chaos: Memory pressure scenarios

    Simulates memory pressure and garbage collection pauses.
    """

    async def run(self) -> None:
        """Run memory pressure chaos"""
        self.start_time = time.time()
        self._log_event("scenario_started", "Memory pressure chaos scenario started")

        # Inject memory pressure
        injection = self.inject_chaos(
            ChaosType.MEMORY_PRESSURE,
            duration_sec=2.0,
            intensity=0.75,
        )

        # Simulate pressure effects
        await self._simulate_memory_pressure(injection)

        self.resolve_chaos(injection)
        self._log_event(
            "scenario_completed", "Memory pressure chaos scenario completed"
        )

    async def _simulate_memory_pressure(self, injection: ChaosInjection) -> None:
        """Simulate memory pressure effects"""
        # GC pause duration increases with pressure
        base_pause_ms = 10.0
        pause_duration = base_pause_ms * (1 + injection.intensity * 5)

        for i in range(3):
            # Simulate GC pause
            self._log_event(
                "gc_pause",
                f"GC pause: {pause_duration:.1f}ms",
                pause_duration_ms=pause_duration,
            )

            # Operations are slower during pause
            latency_multiplier = 1 + (pause_duration / 100)
            self.metrics.avg_latency_increase_percent = (latency_multiplier - 1) * 100

            self.metrics.incidents_during_chaos += 5
            self.metrics.successful_routes_during_chaos += 4
            self.metrics.failed_routes_during_chaos += 1

            await asyncio.sleep(pause_duration / 1000)
            await asyncio.sleep(0.5)  # Normal operation between pauses
