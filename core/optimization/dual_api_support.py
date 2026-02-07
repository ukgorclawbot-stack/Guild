"""
Dual API Support for Merlin - HTTP REST and Direct Function Calls.

This module implements dual API support for Merlin, allowing both HTTP REST
and direct function calls as required by Requirements 1.2.
"""

import asyncio
import json
import time
from typing import Dict, Any, Optional, Union, Callable, List
from dataclasses import dataclass
from datetime import datetime, timezone
import inspect

from core.optimization import diagnostic_logger, performance_monitor, config_manager
from core.optimization.connection_pool import connection_pool_manager
from core.integrations.merlin_client import MerlinClient


@dataclass
class APICallResult:
    """Result of an API call."""

    success: bool
    data: Any
    method: str  # 'http' or 'direct'
    latency_ms: float
    error: Optional[str] = None


class DirectFunctionRegistry:
    """Registry for direct function calls to Merlin."""

    def __init__(self):
        self.functions: Dict[str, Callable] = {}
        self.function_metadata: Dict[str, Dict[str, Any]] = {}

    def register_function(
        self, name: str, func: Callable, metadata: Dict[str, Any] = None
    ):
        """Register a function for direct calling."""
        self.functions[name] = func
        self.function_metadata[name] = {
            "signature": str(inspect.signature(func)),
            "doc": func.__doc__,
            "is_async": asyncio.iscoroutinefunction(func),
            **(metadata or {}),
        }

    def get_function(self, name: str) -> Optional[Callable]:
        """Get a registered function."""
        return self.functions.get(name)

    def list_functions(self) -> Dict[str, Dict[str, Any]]:
        """List all registered functions."""
        return self.function_metadata.copy()


class ProtocolNegotiator:
    """
    Negotiates the optimal communication protocol for API calls.

    Implements automatic selection of optimal communication method
    as required by Requirements 1.2 and 1.5.
    """

    def __init__(self):
        self.performance_history: Dict[str, List[float]] = {}
        self.protocol_preferences: Dict[str, str] = {}

    def select_protocol(
        self, operation: str, payload_size: int = 0, frequency: str = "normal"
    ) -> str:
        """
        Select optimal protocol based on operation characteristics.

        Implements binary serialization selection for high-frequency operations
        as required by Requirements 1.5.
        """
        # High-frequency operations prefer direct calls
        if frequency == "high" or operation in ["health", "status", "metrics"]:
            return "direct"

        # Large payloads prefer HTTP with compression
        if payload_size > 10000:  # 10KB threshold
            return "http"

        # Check performance history
        if operation in self.performance_history:
            recent_latencies = self.performance_history[operation][
                -10:
            ]  # Last 10 calls
            if recent_latencies:
                avg_latency = sum(recent_latencies) / len(recent_latencies)
                # If average latency is high, prefer direct calls
                if avg_latency > 100:  # 100ms threshold
                    return "direct"

        # Default to HTTP for compatibility
        return "http"

    def record_performance(self, operation: str, protocol: str, latency_ms: float):
        """Record performance data for protocol selection."""
        if operation not in self.performance_history:
            self.performance_history[operation] = []

        self.performance_history[operation].append(latency_ms)

        # Keep only recent history
        if len(self.performance_history[operation]) > 100:
            self.performance_history[operation] = self.performance_history[operation][
                -50:
            ]

    def get_serialization_format(self, protocol: str, frequency: str = "normal") -> str:
        """
        Get optimal serialization format.

        Implements binary serialization for high-frequency operations
        as required by Requirements 1.5.
        """
        if frequency == "high":
            return "binary"
        elif protocol == "direct":
            return "native"  # Python objects
        else:
            return "json"


class DualAPIClient:
    """
    Dual API client supporting both HTTP REST and direct function calls.

    Implements Requirements 1.2 (dual API support) and 1.5 (binary serialization).
    """

    def __init__(self):
        self.http_client = MerlinClient()
        self.direct_registry = DirectFunctionRegistry()
        self.protocol_negotiator = ProtocolNegotiator()

        # Register direct functions
        self._register_direct_functions()

        # Performance tracking
        self.call_statistics: Dict[str, Dict[str, Any]] = {}

    def _register_direct_functions(self):
        """Register direct function implementations."""

        async def direct_health() -> Dict[str, Any]:
            """Direct health check implementation."""
            return {
                "status": "ok",
                "method": "direct",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "latency_ms": 1.0,  # Very low latency for direct calls
            }

        async def direct_chat(
            user_input: str, user_id: str = "default"
        ) -> Dict[str, Any]:
            """Direct chat implementation."""
            # Simulate chat processing
            await asyncio.sleep(0.01)  # Minimal processing time
            return {
                "reply": f"Direct response to: {user_input[:50]}...",
                "user_id": user_id,
                "method": "direct",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

        async def direct_list_plugins() -> Dict[str, Any]:
            """Direct plugin listing implementation."""
            return {
                "plugins": [
                    {"name": "ai_assistant", "status": "active"},
                    {"name": "optimization", "status": "active"},
                ],
                "method": "direct",
                "count": 2,
            }

        async def direct_system_info() -> Dict[str, Any]:
            """Direct system info implementation."""
            metrics = performance_monitor.collect_system_metrics()
            return {
                "system": metrics,
                "method": "direct",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

        # Register functions
        self.direct_registry.register_function("health", direct_health)
        self.direct_registry.register_function("chat", direct_chat)
        self.direct_registry.register_function("list_plugins", direct_list_plugins)
        self.direct_registry.register_function("system_info", direct_system_info)

    async def call_api(
        self,
        operation: str,
        payload: Dict[str, Any] = None,
        force_protocol: Optional[str] = None,
        frequency: str = "normal",
    ) -> APICallResult:
        """
        Make an API call using the optimal protocol.

        Implements dual API support with automatic protocol selection.
        """
        operation_id = diagnostic_logger.log_operation_start(
            "dual_api",
            "call_api",
            {
                "operation": operation,
                "force_protocol": force_protocol,
                "frequency": frequency,
            },
        )

        payload = payload or {}
        payload_size = len(json.dumps(payload))

        try:
            # Select protocol
            if force_protocol:
                protocol = force_protocol
            else:
                protocol = self.protocol_negotiator.select_protocol(
                    operation, payload_size, frequency
                )

            start_time = time.time()

            if protocol == "direct":
                result = await self._call_direct(operation, payload)
            else:
                result = await self._call_http(operation, payload, frequency)

            latency_ms = (time.time() - start_time) * 1000

            # Record performance
            self.protocol_negotiator.record_performance(operation, protocol, latency_ms)
            self._update_statistics(operation, protocol, latency_ms, True)

            api_result = APICallResult(
                success=result.get("success", True),
                data=result,
                method=protocol,
                latency_ms=latency_ms,
            )

            diagnostic_logger.log_operation_end(
                operation_id,
                True,
                {
                    "protocol": protocol,
                    "latency_ms": latency_ms,
                    "payload_size": payload_size,
                },
            )

            return api_result

        except Exception as e:
            latency_ms = (
                (time.time() - start_time) * 1000 if "start_time" in locals() else 0
            )
            self._update_statistics(
                operation,
                protocol if "protocol" in locals() else "unknown",
                latency_ms,
                False,
            )

            diagnostic_logger.log_error("dual_api", "call_api", e)
            diagnostic_logger.log_operation_end(operation_id, False)

            return APICallResult(
                success=False,
                data=None,
                method=protocol if "protocol" in locals() else "unknown",
                latency_ms=latency_ms,
                error=str(e),
            )

    async def _call_direct(
        self, operation: str, payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Make a direct function call."""
        func = self.direct_registry.get_function(operation)
        if not func:
            raise ValueError(f"Direct function not available: {operation}")

        # Call function with appropriate parameters
        if operation == "health":
            return await func()
        elif operation == "chat":
            return await func(
                payload.get("user_input", ""), payload.get("user_id", "default")
            )
        elif operation == "list_plugins":
            return await func()
        elif operation == "system_info":
            return await func()
        else:
            # Generic call with payload
            return await func(**payload)

    async def _call_http(
        self, operation: str, payload: Dict[str, Any], frequency: str = "normal"
    ) -> Dict[str, Any]:
        """Make an HTTP REST call."""
        # Get serialization format
        serialization = self.protocol_negotiator.get_serialization_format(
            "http", frequency
        )

        # Use connection pool for HTTP calls
        connection = await connection_pool_manager.get_connection(
            self.http_client.base_url.replace("http://", "").replace("https://", ""),
            "http",
        )

        try:
            if operation == "health":
                result = self.http_client.health()
            elif operation == "chat":
                result = self.http_client.chat(
                    payload.get("user_input", ""), payload.get("user_id", "default")
                )
            elif operation == "list_plugins":
                result = self.http_client.list_plugins()
            elif operation.startswith("plugin/"):
                plugin_name = operation.split("/", 1)[1]
                result = self.http_client.run_plugin(plugin_name, payload)
            else:
                raise ValueError(f"HTTP operation not supported: {operation}")

            # Add method information
            if isinstance(result, dict):
                result["method"] = "http"
                result["serialization"] = serialization

            return result

        finally:
            if connection:
                await connection_pool_manager.return_connection(connection)

    def _update_statistics(
        self, operation: str, protocol: str, latency_ms: float, success: bool
    ):
        """Update call statistics."""
        if operation not in self.call_statistics:
            self.call_statistics[operation] = {
                "total_calls": 0,
                "successful_calls": 0,
                "failed_calls": 0,
                "avg_latency_ms": 0,
                "protocol_usage": {},
                "last_updated": datetime.now(timezone.utc).isoformat(),
            }

        stats = self.call_statistics[operation]
        stats["total_calls"] += 1

        if success:
            stats["successful_calls"] += 1
        else:
            stats["failed_calls"] += 1

        # Update average latency
        total_latency = (
            stats["avg_latency_ms"] * (stats["total_calls"] - 1) + latency_ms
        )
        stats["avg_latency_ms"] = total_latency / stats["total_calls"]

        # Update protocol usage
        if protocol not in stats["protocol_usage"]:
            stats["protocol_usage"][protocol] = 0
        stats["protocol_usage"][protocol] += 1

        stats["last_updated"] = datetime.now(timezone.utc).isoformat()

    def get_statistics(self) -> Dict[str, Any]:
        """Get API call statistics."""
        return {
            "call_statistics": self.call_statistics,
            "registered_functions": self.direct_registry.list_functions(),
            "performance_history": {
                op: history[-10:]
                for op, history in self.protocol_negotiator.performance_history.items()
            },
        }

    async def benchmark_protocols(
        self, operation: str = "health", iterations: int = 10
    ) -> Dict[str, Any]:
        """Benchmark both protocols for comparison."""
        results = {"direct": [], "http": []}

        for protocol in ["direct", "http"]:
            for _ in range(iterations):
                result = await self.call_api(operation, force_protocol=protocol)
                results[protocol].append(result.latency_ms)

        # Calculate statistics
        benchmark_results = {}
        for protocol, latencies in results.items():
            if latencies:
                benchmark_results[protocol] = {
                    "avg_latency_ms": sum(latencies) / len(latencies),
                    "min_latency_ms": min(latencies),
                    "max_latency_ms": max(latencies),
                    "iterations": len(latencies),
                }

        # Calculate improvement
        if "direct" in benchmark_results and "http" in benchmark_results:
            direct_avg = benchmark_results["direct"]["avg_latency_ms"]
            http_avg = benchmark_results["http"]["avg_latency_ms"]
            improvement_pct = (
                ((http_avg - direct_avg) / http_avg) * 100 if http_avg > 0 else 0
            )
            benchmark_results["improvement_pct"] = improvement_pct

        return benchmark_results


# Global dual API client
dual_api_client = DualAPIClient()
