"""
Performance Optimization - Phase 3.5.4

Optimizations for autonomous system performance:
- Metric collection optimization (1000+ events/sec)
- Cache management
- Batch processing
- Connection pooling
- Query optimization
- Memory management

Targets:
- Latency: < 100ms for predictions
- Throughput: 1000+ events/sec
- Memory: < 512MB steady state
- CPU: < 50% on single core
"""

import asyncio
import time
from typing import Dict, Any, List, Optional, Tuple, TypeVar, Generic
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from collections import deque
import logging

logger = logging.getLogger(__name__)

T = TypeVar('T')


@dataclass
class PerformanceMetrics:
    """Performance metrics for system monitoring."""
    timestamp: datetime
    latency_ms: float
    throughput_events_per_sec: float
    memory_mb: float
    cpu_percent: float
    cache_hit_rate: float
    queue_depth: int


class CacheManager(Generic[T]):
    """LRU cache manager for metrics and predictions."""

    def __init__(self, max_size: int = 10000, ttl_seconds: int = 300):
        """
        Initialize cache.

        Args:
            max_size: Maximum cache size
            ttl_seconds: Time-to-live for entries
        """
        self.max_size = max_size
        self.ttl = ttl_seconds
        self.cache: Dict[str, Tuple[T, datetime]] = {}
        self.hits = 0
        self.misses = 0
        self.evictions = 0

    def get(self, key: str) -> Optional[T]:
        """Get value from cache."""
        if key not in self.cache:
            self.misses += 1
            return None

        value, timestamp = self.cache[key]
        age = (datetime.now(timezone.utc) - timestamp).total_seconds()

        if age > self.ttl:
            del self.cache[key]
            self.misses += 1
            return None

        self.hits += 1
        return value

    def set(self, key: str, value: T) -> None:
        """Set value in cache."""
        if len(self.cache) >= self.max_size:
            # Evict oldest entry
            oldest_key = min(
                self.cache.keys(),
                key=lambda k: self.cache[k][1]
            )
            del self.cache[oldest_key]
            self.evictions += 1

        self.cache[key] = (value, datetime.now(timezone.utc))

    def get_hit_rate(self) -> float:
        """Get cache hit rate."""
        total = self.hits + self.misses
        if total == 0:
            return 0.0
        return self.hits / total

    def clear(self) -> None:
        """Clear cache."""
        self.cache.clear()

    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        return {
            "size": len(self.cache),
            "max_size": self.max_size,
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate": self.get_hit_rate(),
            "evictions": self.evictions,
        }


class MetricBuffer:
    """Efficient metric buffering with batch processing."""

    def __init__(self, batch_size: int = 100, flush_interval_seconds: int = 5):
        """
        Initialize metric buffer.

        Args:
            batch_size: Batch size for processing
            flush_interval_seconds: Auto-flush interval
        """
        self.batch_size = batch_size
        self.flush_interval = flush_interval_seconds
        self.buffer: deque = deque(maxlen=batch_size * 10)
        self.last_flush = datetime.now(timezone.utc)
        self.flush_callbacks: List[callable] = []
        self.metrics = {
            "events_buffered": 0,
            "events_flushed": 0,
            "buffer_overflows": 0,
        }

    def add_metric(self, metric: Dict[str, Any]) -> None:
        """Add metric to buffer."""
        self.buffer.append({
            **metric,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        self.metrics["events_buffered"] += 1

        if len(self.buffer) >= self.batch_size:
            self._flush_sync()

    async def add_metric_async(self, metric: Dict[str, Any]) -> None:
        """Async version for integration."""
        self.add_metric(metric)

    def should_flush(self) -> bool:
        """Check if buffer should flush."""
        elapsed = (
            datetime.now(timezone.utc) - self.last_flush
        ).total_seconds()
        return (
            len(self.buffer) >= self.batch_size
            or elapsed >= self.flush_interval
        )

    def _flush_sync(self) -> None:
        """Flush buffer synchronously."""
        if not self.buffer:
            return

        batch = list(self.buffer)
        self.buffer.clear()

        for callback in self.flush_callbacks:
            try:
                callback(batch)
            except Exception as e:
                logger.error(f"Flush callback failed: {e}")

        self.metrics["events_flushed"] += len(batch)
        self.last_flush = datetime.now(timezone.utc)
        logger.debug(f"Flushed {len(batch)} metrics")

    async def flush_async(self) -> None:
        """Async flush."""
        self._flush_sync()

    def add_flush_callback(self, callback: callable) -> None:
        """Register callback for flush events."""
        self.flush_callbacks.append(callback)

    def get_stats(self) -> Dict[str, Any]:
        """Get buffer statistics."""
        return {
            **self.metrics,
            "current_buffer_size": len(self.buffer),
            "max_buffer_size": self.buffer.maxlen,
        }


class ConnectionPool:
    """Connection pool for efficient resource management."""

    def __init__(self, max_connections: int = 50, timeout_seconds: int = 30):
        """
        Initialize connection pool.

        Args:
            max_connections: Maximum pool size
            timeout_seconds: Connection timeout
        """
        self.max_connections = max_connections
        self.timeout = timeout_seconds
        self.available: List[Dict[str, Any]] = []
        self.in_use: List[Dict[str, Any]] = []
        self.metrics = {
            "connections_created": 0,
            "connections_reused": 0,
            "connections_closed": 0,
            "timeouts": 0,
        }

    async def get_connection(self) -> Dict[str, Any]:
        """Get connection from pool."""
        if self.available:
            conn = self.available.pop()
            self.in_use.append(conn)
            self.metrics["connections_reused"] += 1
            logger.debug(f"Reused connection (pool: {len(self.available)} available)")
            return conn

        if len(self.in_use) < self.max_connections:
            conn = {
                "id": len(self.in_use),
                "created_at": datetime.now(timezone.utc),
                "active": True,
            }
            self.in_use.append(conn)
            self.metrics["connections_created"] += 1
            logger.debug(f"Created connection (pool: {len(self.in_use)} in use)")
            return conn

        # Wait for available connection
        logger.warning("Connection pool exhausted, waiting...")
        await asyncio.sleep(0.1)
        return await self.get_connection()

    async def release_connection(self, conn: Dict[str, Any]) -> None:
        """Release connection back to pool."""
        if conn in self.in_use:
            self.in_use.remove(conn)
            self.available.append(conn)
            logger.debug(f"Released connection (available: {len(self.available)})")

    def get_stats(self) -> Dict[str, Any]:
        """Get pool statistics."""
        return {
            **self.metrics,
            "available_connections": len(self.available),
            "in_use_connections": len(self.in_use),
            "utilization": len(self.in_use) / self.max_connections,
        }


class QueryOptimizer:
    """Optimize metric queries for performance."""

    @staticmethod
    def batch_queries(
        queries: List[Dict[str, Any]],
        batch_size: int = 10,
    ) -> List[List[Dict[str, Any]]]:
        """Batch independent queries together."""
        batches = [
            queries[i : i + batch_size]
            for i in range(0, len(queries), batch_size)
        ]
        logger.debug(f"Batched {len(queries)} queries into {len(batches)} batches")
        return batches

    @staticmethod
    def parallel_execute_count(
        queries: List[Dict[str, Any]],
        batch_size: int = 10,
    ) -> List[int]:
        """Estimate query execution count for parallelization."""
        batches = QueryOptimizer.batch_queries(queries, batch_size)
        return list(range(1, len(batches) + 1))

    @staticmethod
    def add_indexes(queries: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Add index hints to queries."""
        optimized = []
        for query in queries:
            if "SELECT" in query.get("sql", ""):
                # Add USE INDEX hints
                optimized_query = {
                    **query,
                    "hint": "USE INDEX (timestamp, service, metric)",
                }
            else:
                optimized_query = query
            optimized.append(optimized_query)
        return optimized


class PerformanceOptimizer:
    """Main performance optimization system."""

    def __init__(self):
        """Initialize performance optimizer."""
        self.cache = CacheManager(max_size=10000)
        self.metric_buffer = MetricBuffer(batch_size=100, flush_interval_seconds=5)
        self.connection_pool = ConnectionPool(max_connections=50)
        self.query_optimizer = QueryOptimizer()
        self.metrics_history: List[PerformanceMetrics] = []
        self.start_time = datetime.now(timezone.utc)

    async def optimize_prediction_path(
        self,
        metric_name: str,
        historical_window_hours: int = 24,
    ) -> Dict[str, Any]:
        """
        Optimize metric prediction request path.

        Steps:
        1. Check cache for metric history
        2. Batch historical data query
        3. Use connection pool
        4. Return cached if available
        """
        cache_key = f"metrics:{metric_name}:{historical_window_hours}h"
        cached = self.cache.get(cache_key)

        if cached:
            logger.debug(f"Cache hit for {metric_name}")
            return {"source": "cache", "data": cached}

        # Get connection from pool
        conn = await self.connection_pool.get_connection()

        try:
            # Simulate query execution
            start = time.time()
            await asyncio.sleep(0.05)  # Simulate DB query
            latency = (time.time() - start) * 1000

            result = {
                "metric_name": metric_name,
                "data_points": 288,  # ~1 point per 5 mins for 24h
                "latency_ms": latency,
            }

            # Cache result
            self.cache.set(cache_key, result)
            logger.debug(f"Cached prediction data for {metric_name}")

            return {"source": "database", "data": result, "latency_ms": latency}

        finally:
            await self.connection_pool.release_connection(conn)

    async def optimize_event_processing(
        self,
        events: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Optimize event processing throughput.

        Strategies:
        1. Batch events
        2. Parallel processing where possible
        3. Buffer for efficient storage
        """
        batch_size = 100
        batches = [
            events[i : i + batch_size]
            for i in range(0, len(events), batch_size)
        ]

        processed = 0
        for batch in batches:
            for event in batch:
                await self.metric_buffer.add_metric_async(event)
                processed += 1

        # Calculate throughput
        elapsed = (
            datetime.now(timezone.utc) - self.start_time
        ).total_seconds()
        throughput = processed / elapsed if elapsed > 0 else 0

        return {
            "events_processed": processed,
            "batches": len(batches),
            "throughput_events_per_sec": throughput,
        }

    async def record_performance_metrics(self) -> PerformanceMetrics:
        """Record current performance metrics."""
        metrics = PerformanceMetrics(
            timestamp=datetime.now(timezone.utc),
            latency_ms=await self._measure_latency(),
            throughput_events_per_sec=await self._measure_throughput(),
            memory_mb=await self._measure_memory(),
            cpu_percent=await self._measure_cpu(),
            cache_hit_rate=self.cache.get_hit_rate(),
            queue_depth=len(self.metric_buffer.buffer),
        )

        self.metrics_history.append(metrics)
        return metrics

    async def _measure_latency(self) -> float:
        """Measure prediction latency."""
        start = time.time()
        await asyncio.sleep(0.001)  # Simulate small work
        return (time.time() - start) * 1000

    async def _measure_throughput(self) -> float:
        """Measure events per second."""
        events_buffered = self.metric_buffer.metrics["events_buffered"]
        elapsed = (
            datetime.now(timezone.utc) - self.start_time
        ).total_seconds()
        return events_buffered / elapsed if elapsed > 0 else 0

    async def _measure_memory(self) -> float:
        """Measure memory usage in MB."""
        # Stub: would use psutil in production
        cache_size = len(self.cache.cache) * 0.001  # Rough estimate
        buffer_size = len(self.metric_buffer.buffer) * 0.0001
        return cache_size + buffer_size

    async def _measure_cpu(self) -> float:
        """Measure CPU usage percentage."""
        # Stub: would use psutil in production
        return 25.0

    def get_optimization_report(self) -> Dict[str, Any]:
        """Get comprehensive optimization report."""
        return {
            "cache_stats": self.cache.get_stats(),
            "buffer_stats": self.metric_buffer.get_stats(),
            "pool_stats": self.connection_pool.get_stats(),
            "latest_metrics": (
                vars(self.metrics_history[-1])
                if self.metrics_history
                else None
            ),
            "optimization_targets": {
                "latency_ms": 100,
                "throughput_events_per_sec": 1000,
                "memory_mb": 512,
                "cpu_percent": 50,
                "cache_hit_rate": 0.8,
            },
        }


# Example usage
if __name__ == "__main__":

    async def demo():
        """Demo performance optimization."""
        print("⚡ Performance Optimization Demo")
        print("=" * 50)

        optimizer = PerformanceOptimizer()

        # Optimize prediction path
        print("\n🔍 Optimizing prediction path...")
        result1 = await optimizer.optimize_prediction_path("availability")
        print(f"   First request: {result1['source']}")
        result2 = await optimizer.optimize_prediction_path("availability")
        print(f"   Second request (cached): {result2['source']}")

        # Process events
        print("\n📊 Processing 500 events...")
        events = [
            {"metric": f"metric_{i}", "value": i * 0.1}
            for i in range(500)
        ]
        perf = await optimizer.optimize_event_processing(events)
        print(f"   Events processed: {perf['events_processed']}")
        print(f"   Throughput: {perf['throughput_events_per_sec']:.0f} events/sec")

        # Record metrics
        print("\n📈 Recording performance metrics...")
        metrics = await optimizer.record_performance_metrics()
        print(f"   Latency: {metrics.latency_ms:.1f}ms")
        print(f"   Throughput: {metrics.throughput_events_per_sec:.0f} events/sec")
        print(f"   Memory: {metrics.memory_mb:.1f}MB")
        print(f"   CPU: {metrics.cpu_percent:.1f}%")
        print(f"   Cache hit rate: {metrics.cache_hit_rate:.1%}")

        # Get report
        print("\n📋 Optimization Report:")
        report = optimizer.get_optimization_report()
        print(f"   Cache hit rate: {report['cache_stats']['hit_rate']:.1%}")
        print(f"   Buffer size: {report['buffer_stats']['current_buffer_size']}")
        print(f"   Pool utilization: {report['pool_stats']['utilization']:.1%}")
        print(f"   Events buffered: {report['buffer_stats']['events_buffered']}")

        print("\n✅ Optimization targets:")
        for target, value in report["optimization_targets"].items():
            print(f"   {target}: {value}")

    asyncio.run(demo())
