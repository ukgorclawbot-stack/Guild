"""Scalability components: load balancing with circuit breaker protection."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

from core.resilience_primitives import CircuitBreaker


@dataclass
class LoadBalancerNode:
    node_id: str
    weight: int = 1
    healthy: bool = True


class LoadBalancer:
    """Health-aware load balancer with basic circuit breaker integration."""

    def __init__(self) -> None:
        self.nodes: Dict[str, LoadBalancerNode] = {}
        self.breakers: Dict[str, CircuitBreaker] = {}
        self._rr_index = 0

    def register_node(self, node: LoadBalancerNode) -> None:
        self.nodes[node.node_id] = node
        if node.node_id not in self.breakers:
            self.breakers[node.node_id] = CircuitBreaker(
                f"lb:{node.node_id}", failure_threshold=1, recovery_timeout_seconds=30.0
            )

    def mark_health(self, node_id: str, healthy: bool) -> None:
        if node_id in self.nodes:
            self.nodes[node_id].healthy = healthy

    def record_failure(self, node_id: str, error: str = "failure") -> None:
        breaker = self.breakers.get(node_id)
        if breaker is None:
            return

        def _fail() -> None:
            raise RuntimeError(error)

        breaker.call(_fail)

    def available_nodes(self) -> List[LoadBalancerNode]:
        candidates = []
        for node_id, node in self.nodes.items():
            breaker = self.breakers.get(node_id)
            if not node.healthy:
                continue
            if breaker is not None and not breaker.is_available():
                continue
            candidates.append(node)
        return candidates

    def select_node(self) -> Optional[LoadBalancerNode]:
        candidates = self.available_nodes()
        if not candidates:
            return None
        weighted: List[LoadBalancerNode] = []
        for node in candidates:
            weight = max(1, int(node.weight))
            weighted.extend([node] * weight)
        node = weighted[self._rr_index % len(weighted)]
        self._rr_index += 1
        return node
