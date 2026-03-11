"""
Dynamic LLM Backend Manager for AAS Optimization.

This module provides intelligent LLM backend management with lazy loading,
memory monitoring, and warm standby capabilities for optimal resource usage.
"""

import asyncio
import logging
import psutil
import time
import weakref
from collections import defaultdict, deque
from dataclasses import dataclass, field
from enum import Enum
from threading import Lock, RLock
from typing import Any, Dict, List, Optional, Set, Callable, Union
import importlib
import gc

from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)

logger = logging.getLogger(__name__)


class BackendState(Enum):
    """LLM backend states."""

    UNLOADED = "unloaded"
    LOADING = "loading"
    LOADED = "loaded"
    WARMING = "warming"
    WARM = "warm"
    COOLING = "cooling"
    UNLOADING = "unloading"
    ERROR = "error"


@dataclass
class BackendMetrics:
    """Metrics for an LLM backend."""

    memory_usage_mb: float = 0.0
    load_time_ms: float = 0.0
    inference_time_ms: float = 0.0
    requests_per_minute: float = 0.0
    error_rate: float = 0.0
    last_used: float = 0.0
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0


@dataclass
class BackendConfiguration:
    """Configuration for an LLM backend."""

    name: str
    module_path: str
    class_name: str
    init_params: Dict[str, Any] = field(default_factory=dict)
    memory_limit_mb: float = 2048.0
    warmup_requests: int = 3
    cooldown_time_s: float = 300.0  # 5 minutes
    priority: int = 1  # Higher = more important
    preload: bool = False
    tags: Set[str] = field(default_factory=set)


@dataclass
class BackendInstance:
    """Runtime instance of an LLM backend."""

    config: BackendConfiguration
    instance: Optional[Any] = None
    state: BackendState = BackendState.UNLOADED
    metrics: BackendMetrics = field(default_factory=BackendMetrics)
    load_task: Optional[asyncio.Task] = None
    warmup_task: Optional[asyncio.Task] = None
    last_state_change: float = field(default_factory=time.time)
    reference_count: int = 0


class MemoryMonitor:
    """Monitors system and backend memory usage."""

    def __init__(self, memory_limit_mb: float = 8192.0):
        self.memory_limit_mb = memory_limit_mb
        self.memory_limit_bytes = memory_limit_mb * 1024 * 1024
        self._lock = Lock()
        self.backend_memory: Dict[str, float] = {}

    def get_system_memory_usage(self) -> Dict[str, float]:
        """Get current system memory usage."""
        memory = psutil.virtual_memory()
        return {
            "total_mb": memory.total / (1024 * 1024),
            "available_mb": memory.available / (1024 * 1024),
            "used_mb": memory.used / (1024 * 1024),
            "percent": memory.percent,
        }

    def estimate_backend_memory(self, backend_name: str) -> float:
        """Estimate memory usage for a backend."""
        with self._lock:
            return self.backend_memory.get(backend_name, 1024.0)  # Default 1GB

    def record_backend_memory(self, backend_name: str, memory_mb: float) -> None:
        """Record actual memory usage for a backend."""
        with self._lock:
            self.backend_memory[backend_name] = memory_mb

    def can_load_backend(self, backend_name: str) -> bool:
        """Check if there's enough memory to load a backend."""
        system_memory = self.get_system_memory_usage()
        estimated_memory = self.estimate_backend_memory(backend_name)

        # Check if we have enough available memory (with 20% buffer)
        required_memory = estimated_memory * 1.2
        return system_memory["available_mb"] >= required_memory

    def get_memory_pressure(self) -> float:
        """Get current memory pressure (0.0 = no pressure, 1.0 = critical)."""
        system_memory = self.get_system_memory_usage()
        return min(1.0, system_memory["percent"] / 100.0)


class BackendLoader:
    """Handles dynamic loading and unloading of LLM backends."""

    def __init__(self):
        self._loaded_modules: Dict[str, Any] = {}
        self._lock = Lock()

    async def load_backend(self, config: BackendConfiguration) -> Any:
        """Dynamically load an LLM backend."""
        with self._lock:
            module_key = f"{config.module_path}.{config.class_name}"

            try:
                # Import the module
                if config.module_path not in self._loaded_modules:
                    module = importlib.import_module(config.module_path)
                    self._loaded_modules[config.module_path] = module
                else:
                    module = self._loaded_modules[config.module_path]

                # Get the class
                backend_class = getattr(module, config.class_name)

                # Create instance
                start_time = time.time()
                instance = backend_class(**config.init_params)
                load_time = (time.time() - start_time) * 1000

                logger.info(f"Loaded backend {config.name} in {load_time:.2f}ms")
                return instance, load_time

            except Exception as e:
                logger.error(f"Failed to load backend {config.name}: {e}")
                raise

    async def unload_backend(self, backend_name: str, instance: Any) -> None:
        """Unload an LLM backend and free resources."""
        try:
            # Call cleanup method if available
            if hasattr(instance, "cleanup"):
                await instance.cleanup()
            elif hasattr(instance, "close"):
                await instance.close()

            # Remove reference
            del instance

            # Force garbage collection
            gc.collect()

            logger.info(f"Unloaded backend {backend_name}")

        except Exception as e:
            logger.error(f"Error unloading backend {backend_name}: {e}")


class UsagePredictor:
    """Predicts backend usage patterns for proactive loading."""

    def __init__(self, history_size: int = 1000):
        self.history_size = history_size
        self.usage_history: Dict[str, deque] = defaultdict(
            lambda: deque(maxlen=history_size)
        )
        self.pattern_cache: Dict[str, List[str]] = {}
        self._lock = Lock()

    def record_usage(
        self, backend_name: str, timestamp: Optional[float] = None
    ) -> None:
        """Record backend usage for pattern analysis."""
        if timestamp is None:
            timestamp = time.time()

        with self._lock:
            self.usage_history[backend_name].append(timestamp)

            # Invalidate pattern cache for this backend
            if backend_name in self.pattern_cache:
                del self.pattern_cache[backend_name]

    def predict_next_backends(
        self, current_backend: str, look_ahead_minutes: int = 10
    ) -> List[str]:
        """Predict which backends might be used next."""
        with self._lock:
            if current_backend in self.pattern_cache:
                return self.pattern_cache[current_backend]

            # Analyze usage patterns
            current_history = list(self.usage_history.get(current_backend, []))
            if len(current_history) < 5:
                return []

            # Find backends used shortly after current backend
            predictions = defaultdict(int)
            look_ahead_seconds = look_ahead_minutes * 60

            for i, timestamp in enumerate(current_history[:-1]):
                # Look for other backends used within look_ahead window
                for other_backend, other_history in self.usage_history.items():
                    if other_backend == current_backend:
                        continue

                    for other_timestamp in other_history:
                        if (
                            timestamp
                            < other_timestamp
                            <= timestamp + look_ahead_seconds
                        ):
                            predictions[other_backend] += 1

            # Sort by frequency and return top predictions
            sorted_predictions = sorted(
                predictions.items(), key=lambda x: x[1], reverse=True
            )
            result = [backend for backend, count in sorted_predictions[:3] if count > 1]

            # Cache the result
            self.pattern_cache[current_backend] = result
            return result

    def get_usage_frequency(
        self, backend_name: str, time_window_minutes: int = 60
    ) -> float:
        """Get usage frequency for a backend in requests per minute."""
        with self._lock:
            history = self.usage_history.get(backend_name, deque())
            if not history:
                return 0.0

            now = time.time()
            window_start = now - (time_window_minutes * 60)

            # Count requests in the time window
            recent_requests = sum(
                1 for timestamp in history if timestamp >= window_start
            )
            return recent_requests / time_window_minutes


class DynamicLLMBackendManager(LifecycleStateMixin):
    """
    Main manager for dynamic LLM backend loading, unloading, and optimization.
    """

    def __init__(self, memory_limit_mb: float = 8192.0):
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.memory_limit_mb = memory_limit_mb

        # Core components
        self.memory_monitor = MemoryMonitor(memory_limit_mb)
        self.backend_loader = BackendLoader()
        self.usage_predictor = UsagePredictor()

        # Backend management
        self.backends: Dict[str, BackendInstance] = {}
        self.configurations: Dict[str, BackendConfiguration] = {}
        self._lock = RLock()

        # Background tasks
        self._monitoring_task: Optional[asyncio.Task] = None
        self._warmup_task: Optional[asyncio.Task] = None

        # Statistics
        self.stats = {
            "backends_loaded": 0,
            "backends_unloaded": 0,
            "memory_evictions": 0,
            "warmup_hits": 0,
            "warmup_misses": 0,
            "total_requests": 0,
        }

        self._start_background_tasks()
        self._transition_state(LifecycleState.RUNNING)

    def get_status(self) -> Dict[str, Any]:
        return (
            StatusPayloadBuilder("DynamicLLMBackendManager")
            .with_lifecycle_state(self._lifecycle_state)
            .with_health_status(HealthStatus.HEALTHY)
            .with_metrics({
                "backends_count": len(self.backends),
                "configurations_count": len(self.configurations),
                "memory_limit_mb": self.memory_limit_mb,
                "total_requests": self.stats["total_requests"],
            })
            .build()
        )

    def health_check(self) -> HealthCheckResult:
        checks = {
            "lifecycle_running": self.is_running(),
            "backends_dict_ok": isinstance(self.backends, dict),
            "memory_monitor_ok": self.memory_monitor is not None,
        }
        is_healthy = all(checks.values())
        return HealthCheckResult(
            status=HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY,
            is_healthy=is_healthy,
            message="DynamicLLMBackendManager operational",
            checks=checks,
        )

    def _start_background_tasks(self) -> None:
        """Start background monitoring and warmup tasks."""
        try:
            loop = asyncio.get_event_loop()
            if not loop.is_closed():
                self._monitoring_task = loop.create_task(self._monitoring_loop())
                self._warmup_task = loop.create_task(self._warmup_loop())
        except RuntimeError:
            # No event loop, tasks will be started manually
            pass

    async def _monitoring_loop(self) -> None:
        """Background monitoring of backend states and memory usage."""
        while True:
            try:
                await asyncio.sleep(30)  # Monitor every 30 seconds
                await self._check_memory_pressure()
                await self._update_backend_metrics()
                await self._cleanup_idle_backends()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Monitoring loop error: {e}")

    async def _warmup_loop(self) -> None:
        """Background warmup of predicted backends."""
        while True:
            try:
                await asyncio.sleep(60)  # Check predictions every minute
                await self._warmup_predicted_backends()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Warmup loop error: {e}")

    def register_backend(self, config: BackendConfiguration) -> None:
        """Register a new LLM backend configuration."""
        with self._lock:
            self.configurations[config.name] = config
            self.backends[config.name] = BackendInstance(config=config)

            logger.info(f"Registered backend: {config.name}")

            # Preload if configured
            if config.preload:
                asyncio.create_task(self._load_backend_async(config.name))

    async def get_backend(
        self, backend_name: str, timeout_s: float = 30.0
    ) -> Optional[Any]:
        """Get a backend instance, loading it if necessary."""
        with self._lock:
            if backend_name not in self.backends:
                logger.error(f"Backend not registered: {backend_name}")
                return None

            backend = self.backends[backend_name]
            backend.reference_count += 1

            # Record usage for prediction
            self.usage_predictor.record_usage(backend_name)
            self.stats["total_requests"] += 1

        try:
            # If already loaded, return immediately
            if backend.state == BackendState.LOADED:
                backend.metrics.last_used = time.time()
                return backend.instance

            # If warm, activate quickly
            if backend.state == BackendState.WARM:
                backend.state = BackendState.LOADED
                backend.metrics.last_used = time.time()
                self.stats["warmup_hits"] += 1
                return backend.instance

            # Load the backend
            if backend.state == BackendState.UNLOADED:
                await self._load_backend_async(backend_name)

                # Wait for loading to complete
                start_time = time.time()
                while (
                    backend.state == BackendState.LOADING
                    and time.time() - start_time < timeout_s
                ):
                    await asyncio.sleep(0.1)

                if backend.state == BackendState.LOADED:
                    backend.metrics.last_used = time.time()
                    return backend.instance
                else:
                    logger.error(f"Backend loading timeout: {backend_name}")
                    return None

            # If currently loading, wait for completion
            if backend.state == BackendState.LOADING and backend.load_task:
                try:
                    await asyncio.wait_for(backend.load_task, timeout=timeout_s)
                    if backend.state == BackendState.LOADED:
                        backend.metrics.last_used = time.time()
                        return backend.instance
                except asyncio.TimeoutError:
                    logger.error(f"Backend loading timeout: {backend_name}")
                    return None

            return None

        finally:
            with self._lock:
                backend.reference_count = max(0, backend.reference_count - 1)

    async def _load_backend_async(self, backend_name: str) -> bool:
        """Asynchronously load a backend."""
        with self._lock:
            backend = self.backends.get(backend_name)
            if not backend or backend.state != BackendState.UNLOADED:
                return False

            # Check memory availability
            if not self.memory_monitor.can_load_backend(backend_name):
                logger.warning(f"Insufficient memory to load backend: {backend_name}")
                await self._free_memory_for_backend(backend_name)

                # Recheck after freeing memory
                if not self.memory_monitor.can_load_backend(backend_name):
                    logger.error(
                        f"Still insufficient memory for backend: {backend_name}"
                    )
                    return False

            backend.state = BackendState.LOADING
            backend.last_state_change = time.time()

        try:
            # Load the backend
            instance, load_time = await self.backend_loader.load_backend(backend.config)

            with self._lock:
                backend.instance = instance
                backend.state = BackendState.LOADED
                backend.metrics.load_time_ms = load_time
                backend.last_state_change = time.time()
                self.stats["backends_loaded"] += 1

            # Estimate memory usage
            memory_usage = self._estimate_backend_memory_usage(backend_name)
            self.memory_monitor.record_backend_memory(backend_name, memory_usage)
            backend.metrics.memory_usage_mb = memory_usage

            logger.info(f"Successfully loaded backend: {backend_name}")

            # Start warmup if configured
            if backend.config.warmup_requests > 0:
                backend.warmup_task = asyncio.create_task(
                    self._warmup_backend(backend_name)
                )

            return True

        except Exception as e:
            logger.error(f"Failed to load backend {backend_name}: {e}")
            with self._lock:
                backend.state = BackendState.ERROR
                backend.last_state_change = time.time()
            return False

    async def _warmup_backend(self, backend_name: str) -> None:
        """Warm up a backend with test requests."""
        backend = self.backends.get(backend_name)
        if not backend or not backend.instance:
            return

        try:
            backend.state = BackendState.WARMING

            # Perform warmup requests if the backend supports it
            if hasattr(backend.instance, "warmup"):
                await backend.instance.warmup(backend.config.warmup_requests)

            backend.state = BackendState.WARM
            logger.info(f"Warmed up backend: {backend_name}")

        except Exception as e:
            logger.error(f"Warmup failed for backend {backend_name}: {e}")
            backend.state = BackendState.LOADED

    async def _free_memory_for_backend(self, target_backend: str) -> None:
        """Free memory by unloading less important backends."""
        target_config = self.configurations.get(target_backend)
        if not target_config:
            return

        # Find candidates for unloading (lower priority, not recently used)
        candidates = []
        now = time.time()

        with self._lock:
            for name, backend in self.backends.items():
                if (
                    backend.state in [BackendState.LOADED, BackendState.WARM]
                    and backend.reference_count == 0
                    and backend.config.priority < target_config.priority
                    and now - backend.metrics.last_used > 60
                ):  # Not used in last minute

                    candidates.append(
                        (name, backend.config.priority, backend.metrics.last_used)
                    )

        # Sort by priority (lower first) and last used time (older first)
        candidates.sort(key=lambda x: (x[1], x[2]))

        # Unload candidates until we have enough memory
        for name, _, _ in candidates:
            if self.memory_monitor.can_load_backend(target_backend):
                break

            await self._unload_backend(name)
            self.stats["memory_evictions"] += 1

    async def _unload_backend(self, backend_name: str) -> bool:
        """Unload a backend to free memory."""
        with self._lock:
            backend = self.backends.get(backend_name)
            if not backend or backend.state == BackendState.UNLOADED:
                return False

            if backend.reference_count > 0:
                logger.warning(
                    f"Cannot unload backend with active references: {backend_name}"
                )
                return False

            backend.state = BackendState.UNLOADING

        try:
            if backend.instance:
                await self.backend_loader.unload_backend(backend_name, backend.instance)

            with self._lock:
                backend.instance = None
                backend.state = BackendState.UNLOADED
                backend.last_state_change = time.time()
                self.stats["backends_unloaded"] += 1

            logger.info(f"Unloaded backend: {backend_name}")
            return True

        except Exception as e:
            logger.error(f"Failed to unload backend {backend_name}: {e}")
            with self._lock:
                backend.state = BackendState.ERROR
            return False

    def _estimate_backend_memory_usage(self, backend_name: str) -> float:
        """Estimate memory usage of a loaded backend."""
        # This is a simplified estimation - in practice, you'd want more sophisticated monitoring
        try:
            process = psutil.Process()
            memory_info = process.memory_info()
            return memory_info.rss / (1024 * 1024)  # Convert to MB
        except Exception:
            return 1024.0  # Default estimate

    async def _check_memory_pressure(self) -> None:
        """Check memory pressure and unload backends if necessary."""
        pressure = self.memory_monitor.get_memory_pressure()

        if pressure > 0.8:  # High memory pressure
            logger.warning(f"High memory pressure: {pressure:.1%}")

            # Find backends to unload (least recently used, lowest priority)
            candidates = []
            now = time.time()

            with self._lock:
                for name, backend in self.backends.items():
                    if (
                        backend.state in [BackendState.LOADED, BackendState.WARM]
                        and backend.reference_count == 0
                    ):

                        score = (
                            now - backend.metrics.last_used
                        ) / backend.config.priority
                        candidates.append((name, score))

            # Sort by score (higher = better candidate for unloading)
            candidates.sort(key=lambda x: x[1], reverse=True)

            # Unload backends until pressure is reduced
            for name, _ in candidates:
                if pressure <= 0.7:  # Acceptable pressure level
                    break

                await self._unload_backend(name)
                pressure = self.memory_monitor.get_memory_pressure()

    async def _update_backend_metrics(self) -> None:
        """Update metrics for all backends."""
        with self._lock:
            for backend in self.backends.values():
                if backend.state == BackendState.LOADED:
                    # Update memory usage
                    memory_usage = self._estimate_backend_memory_usage(
                        backend.config.name
                    )
                    backend.metrics.memory_usage_mb = memory_usage

                    # Update request rate
                    frequency = self.usage_predictor.get_usage_frequency(
                        backend.config.name
                    )
                    backend.metrics.requests_per_minute = frequency

    async def _cleanup_idle_backends(self) -> None:
        """Clean up backends that have been idle for too long."""
        now = time.time()

        with self._lock:
            idle_backends = []

            for name, backend in self.backends.items():
                if (
                    backend.state in [BackendState.LOADED, BackendState.WARM]
                    and backend.reference_count == 0
                    and now - backend.metrics.last_used > backend.config.cooldown_time_s
                ):

                    idle_backends.append(name)

        # Unload idle backends
        for name in idle_backends:
            await self._unload_backend(name)
            logger.info(f"Unloaded idle backend: {name}")

    async def _warmup_predicted_backends(self) -> None:
        """Warm up backends that are predicted to be used soon."""
        # Find currently active backends
        active_backends = []
        with self._lock:
            for name, backend in self.backends.items():
                if backend.state == BackendState.LOADED and backend.reference_count > 0:
                    active_backends.append(name)

        # Get predictions for active backends
        predictions = set()
        for backend_name in active_backends:
            predicted = self.usage_predictor.predict_next_backends(backend_name)
            predictions.update(predicted)

        # Warm up predicted backends if they're not already loaded
        for backend_name in predictions:
            backend = self.backends.get(backend_name)
            if (
                backend
                and backend.state == BackendState.UNLOADED
                and self.memory_monitor.can_load_backend(backend_name)
            ):

                logger.info(f"Preloading predicted backend: {backend_name}")
                await self._load_backend_async(backend_name)

    def get_backend_status(self) -> Dict[str, Any]:
        """Get comprehensive status of all backends."""
        with self._lock:
            backends_info = {}

            for name, backend in self.backends.items():
                backends_info[name] = {
                    "state": backend.state.value,
                    "memory_usage_mb": backend.metrics.memory_usage_mb,
                    "last_used": backend.metrics.last_used,
                    "reference_count": backend.reference_count,
                    "total_requests": backend.metrics.total_requests,
                    "load_time_ms": backend.metrics.load_time_ms,
                    "priority": backend.config.priority,
                }

            system_memory = self.memory_monitor.get_system_memory_usage()

            return {
                "backends": backends_info,
                "system_memory": system_memory,
                "memory_pressure": self.memory_monitor.get_memory_pressure(),
                "statistics": self.stats.copy(),
            }

    def get_optimization_recommendations(self) -> List[Dict[str, Any]]:
        """Get recommendations for backend optimization."""
        recommendations = []

        with self._lock:
            # Analyze usage patterns
            for name, backend in self.backends.items():
                frequency = self.usage_predictor.get_usage_frequency(name)

                # Recommend preloading for frequently used backends
                if (
                    frequency > 5
                    and not backend.config.preload
                    and backend.state == BackendState.UNLOADED
                ):
                    recommendations.append(
                        {
                            "type": "preload",
                            "backend": name,
                            "reason": f"High usage frequency: {frequency:.1f} req/min",
                            "confidence": min(0.9, frequency / 10),
                        }
                    )

                # Recommend unloading for rarely used backends
                elif (
                    frequency < 0.5
                    and backend.state == BackendState.LOADED
                    and backend.reference_count == 0
                ):
                    recommendations.append(
                        {
                            "type": "unload",
                            "backend": name,
                            "reason": f"Low usage frequency: {frequency:.1f} req/min",
                            "confidence": 0.7,
                        }
                    )

                # Recommend priority adjustment
                if backend.metrics.total_requests > 100:
                    expected_priority = min(10, max(1, int(frequency)))
                    if abs(backend.config.priority - expected_priority) > 2:
                        recommendations.append(
                            {
                                "type": "adjust_priority",
                                "backend": name,
                                "current_priority": backend.config.priority,
                                "recommended_priority": expected_priority,
                                "reason": f"Usage pattern suggests priority {expected_priority}",
                                "confidence": 0.6,
                            }
                        )

        return sorted(
            recommendations, key=lambda x: x.get("confidence", 0), reverse=True
        )

    def __del__(self):
        """Cleanup on destruction."""
        if self._monitoring_task and not self._monitoring_task.done():
            self._monitoring_task.cancel()
        if self._warmup_task and not self._warmup_task.done():
            self._warmup_task.cancel()


# Global LLM backend manager instance
llm_backend_manager = DynamicLLMBackendManager()
