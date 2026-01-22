"""
Phase 5.4: Distributed Caching Support
Real-world multi-machine cache coordination with Redis
"""

import json
import time
import logging
from typing import Any, Dict, Optional, List, Set, Callable
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from enum import Enum
import threading

logger = logging.getLogger(__name__)


class CacheEventType(Enum):
    """Types of cache events for distribution"""
    SET = "cache_set"
    INVALIDATE = "cache_invalidate"
    EXPIRE = "cache_expire"
    SYNC = "cache_sync"
    EVICT = "cache_evict"


@dataclass
class CacheEvent:
    """Cache event for distributed coordination"""
    event_type: CacheEventType
    timestamp: datetime
    machine_id: str
    cache_key: str
    cache_value: Optional[str] = None
    ttl_seconds: Optional[int] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dict for serialization"""
        return {
            "event_type": self.event_type.value,
            "timestamp": self.timestamp.isoformat(),
            "machine_id": self.machine_id,
            "cache_key": self.cache_key,
            "cache_value": self.cache_value,
            "ttl_seconds": self.ttl_seconds
        }
    
    def to_json(self) -> str:
        """Convert to JSON"""
        return json.dumps(self.to_dict())
    
    @staticmethod
    def from_dict(data: Dict[str, Any]) -> 'CacheEvent':
        """Create from dict"""
        return CacheEvent(
            event_type=CacheEventType(data["event_type"]),
            timestamp=datetime.fromisoformat(data["timestamp"]),
            machine_id=data["machine_id"],
            cache_key=data["cache_key"],
            cache_value=data.get("cache_value"),
            ttl_seconds=data.get("ttl_seconds")
        )


@dataclass
class DistributedCacheConfig:
    """Configuration for distributed caching"""
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    machine_id: str = "default"
    event_channel: str = "uaf_cache_events"
    sync_interval_seconds: int = 30
    max_local_cache_size: int = 10000
    enable_persistence: bool = True
    persistence_prefix: str = "uaf_cache:"


class RedisAdapter:
    """Simple Redis adapter (mock for testing, real for production)"""
    
    def __init__(self, config: DistributedCacheConfig, mock_redis: bool = False):
        self.config = config
        self.mock_redis = mock_redis
        self._redis_conn = None
        self._local_store: Dict[str, Any] = {}
        self._expiry_times: Dict[str, float] = {}
        self._lock = threading.Lock()
        
        if not mock_redis:
            try:
                import redis
                self._redis_conn = redis.Redis(
                    host=config.redis_host,
                    port=config.redis_port,
                    db=config.redis_db,
                    decode_responses=True
                )
                self._redis_conn.ping()
                logger.info(f"Connected to Redis at {config.redis_host}:{config.redis_port}")
            except Exception as e:
                logger.warning(f"Could not connect to Redis: {e}. Using mock mode.")
                self.mock_redis = True
    
    def set(self, key: str, value: str, ex: Optional[int] = None) -> bool:
        """Set key-value with optional expiration"""
        try:
            with self._lock:
                if self._redis_conn:
                    self._redis_conn.set(key, value, ex=ex)
                else:
                    self._local_store[key] = value
                    if ex:
                        self._expiry_times[key] = time.time() + ex
                return True
        except Exception as e:
            logger.error(f"Error setting cache key {key}: {e}")
            return False
    
    def get(self, key: str) -> Optional[str]:
        """Get value by key"""
        try:
            with self._lock:
                # Check if key is expired in mock mode
                if key in self._expiry_times and time.time() > self._expiry_times[key]:
                    del self._local_store[key]
                    del self._expiry_times[key]
                    return None
                
                if self._redis_conn:
                    return self._redis_conn.get(key)
                else:
                    return self._local_store.get(key)
        except Exception as e:
            logger.error(f"Error getting cache key {key}: {e}")
            return None
    
    def delete(self, key: str) -> bool:
        """Delete key"""
        try:
            with self._lock:
                if self._redis_conn:
                    self._redis_conn.delete(key)
                else:
                    self._local_store.pop(key, None)
                    self._expiry_times.pop(key, None)
                return True
        except Exception as e:
            logger.error(f"Error deleting cache key {key}: {e}")
            return False
    
    def publish(self, channel: str, message: str) -> int:
        """Publish event to channel"""
        try:
            if self._redis_conn:
                return self._redis_conn.publish(channel, message)
            else:
                logger.debug(f"Published to {channel}: {message}")
                return 1
        except Exception as e:
            logger.error(f"Error publishing to {channel}: {e}")
            return 0
    
    def keys(self, pattern: str) -> List[str]:
        """Get all keys matching pattern"""
        try:
            with self._lock:
                if self._redis_conn:
                    return self._redis_conn.keys(pattern)
                else:
                    import fnmatch
                    return [k for k in self._local_store.keys() if fnmatch.fnmatch(k, pattern)]
        except Exception as e:
            logger.error(f"Error listing keys with pattern {pattern}: {e}")
            return []


class DistributedCacheNode:
    """Single node in distributed cache cluster"""
    
    def __init__(self, config: DistributedCacheConfig, mock_redis: bool = False):
        self.config = config
        self.redis = RedisAdapter(config, mock_redis)
        self.local_cache: Dict[str, Any] = {}
        self.cache_metadata: Dict[str, Dict[str, Any]] = {}
        self._subscribers: List[Callable[[CacheEvent], None]] = []
        self._sync_thread = None
        self._running = False
        self._lock = threading.Lock()
    
    def set(self, key: str, value: Any, ttl_seconds: Optional[int] = None) -> bool:
        """Set cache value and distribute"""
        try:
            with self._lock:
                # Store locally
                self.local_cache[key] = value
                self.cache_metadata[key] = {
                    "set_time": datetime.now().isoformat(),
                    "ttl_seconds": ttl_seconds,
                    "machine_id": self.config.machine_id
                }
                
                # Store in Redis (persistent)
                if self.config.enable_persistence:
                    redis_key = f"{self.config.persistence_prefix}{key}"
                    self.redis.set(redis_key, json.dumps(value), ex=ttl_seconds)
                
                # Publish event
                event = CacheEvent(
                    event_type=CacheEventType.SET,
                    timestamp=datetime.now(),
                    machine_id=self.config.machine_id,
                    cache_key=key,
                    cache_value=json.dumps(value)[:100],  # Truncate for logging
                    ttl_seconds=ttl_seconds
                )
                self._publish_event(event)
                
                logger.debug(f"Cache SET {key} on {self.config.machine_id}")
                return True
        except Exception as e:
            logger.error(f"Error setting cache {key}: {e}")
            return False
    
    def get(self, key: str) -> Optional[Any]:
        """Get cache value with fallback to Redis"""
        try:
            with self._lock:
                # Check local cache first
                if key in self.local_cache:
                    return self.local_cache[key]
                
                # Fall back to Redis (cross-machine)
                if self.config.enable_persistence:
                    redis_key = f"{self.config.persistence_prefix}{key}"
                    value_json = self.redis.get(redis_key)
                    if value_json:
                        value = json.loads(value_json)
                        # Update local cache
                        self.local_cache[key] = value
                        logger.debug(f"Cache HIT (Redis) {key} on {self.config.machine_id}")
                        return value
                
                logger.debug(f"Cache MISS {key} on {self.config.machine_id}")
                return None
        except Exception as e:
            logger.error(f"Error getting cache {key}: {e}")
            return None
    
    def invalidate(self, key: str) -> bool:
        """Invalidate cache across cluster"""
        try:
            with self._lock:
                # Remove from local cache
                self.local_cache.pop(key, None)
                self.cache_metadata.pop(key, None)
                
                # Remove from Redis
                if self.config.enable_persistence:
                    redis_key = f"{self.config.persistence_prefix}{key}"
                    self.redis.delete(redis_key)
                
                # Publish event
                event = CacheEvent(
                    event_type=CacheEventType.INVALIDATE,
                    timestamp=datetime.now(),
                    machine_id=self.config.machine_id,
                    cache_key=key
                )
                self._publish_event(event)
                
                logger.debug(f"Cache INVALIDATE {key} on {self.config.machine_id}")
                return True
        except Exception as e:
            logger.error(f"Error invalidating cache {key}: {e}")
            return False
    
    def invalidate_pattern(self, pattern: str) -> int:
        """Invalidate all keys matching pattern"""
        count = 0
        try:
            with self._lock:
                import fnmatch
                keys_to_invalidate = [k for k in self.local_cache.keys() 
                                     if fnmatch.fnmatch(k, pattern)]
                for key in keys_to_invalidate:
                    self.local_cache.pop(key, None)
                    self.cache_metadata.pop(key, None)
                    if self.config.enable_persistence:
                        redis_key = f"{self.config.persistence_prefix}{key}"
                        self.redis.delete(redis_key)
                    count += 1
                
                logger.debug(f"Cache INVALIDATE pattern {pattern}: {count} keys on {self.config.machine_id}")
                return count
        except Exception as e:
            logger.error(f"Error invalidating pattern {pattern}: {e}")
            return 0
    
    def sync_from_redis(self) -> int:
        """Sync local cache from Redis"""
        count = 0
        try:
            with self._lock:
                pattern = f"{self.config.persistence_prefix}*"
                keys = self.redis.keys(pattern)
                for redis_key in keys:
                    key = redis_key.replace(self.config.persistence_prefix, "")
                    value_json = self.redis.get(redis_key)
                    if value_json:
                        self.local_cache[key] = json.loads(value_json)
                        count += 1
                
                logger.debug(f"Synced {count} keys from Redis on {self.config.machine_id}")
                return count
        except Exception as e:
            logger.error(f"Error syncing from Redis: {e}")
            return 0
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        with self._lock:
            return {
                "machine_id": self.config.machine_id,
                "local_cache_size": len(self.local_cache),
                "max_local_cache_size": self.config.max_local_cache_size,
                "cache_utilization_percent": (len(self.local_cache) / self.config.max_local_cache_size * 100),
                "persistence_enabled": self.config.enable_persistence,
                "timestamp": datetime.now().isoformat()
            }
    
    def subscribe(self, callback: Callable[[CacheEvent], None]) -> None:
        """Subscribe to cache events"""
        with self._lock:
            self._subscribers.append(callback)
    
    def _publish_event(self, event: CacheEvent) -> None:
        """Publish event to subscribers"""
        for callback in self._subscribers:
            try:
                callback(event)
            except Exception as e:
                logger.error(f"Error in cache event subscriber: {e}")
        
        # Also publish to Redis for cross-machine distribution
        try:
            self.redis.publish(self.config.event_channel, event.to_json())
        except Exception as e:
            logger.error(f"Error publishing cache event to Redis: {e}")
    
    def start_sync(self) -> None:
        """Start background sync thread"""
        if self._running:
            return
        
        self._running = True
        self._sync_thread = threading.Thread(
            target=self._sync_loop,
            daemon=True
        )
        self._sync_thread.start()
        logger.debug(f"Started cache sync thread on {self.config.machine_id}")
    
    def stop_sync(self) -> None:
        """Stop background sync thread"""
        self._running = False
        if self._sync_thread:
            self._sync_thread.join(timeout=5)
        logger.debug(f"Stopped cache sync thread on {self.config.machine_id}")
    
    def _sync_loop(self) -> None:
        """Background sync loop"""
        while self._running:
            try:
                time.sleep(self.config.sync_interval_seconds)
                self.sync_from_redis()
            except Exception as e:
                logger.error(f"Error in cache sync loop: {e}")


class DistributedCacheCluster:
    """Manage distributed cache across multiple nodes"""
    
    def __init__(self, config: DistributedCacheConfig, mock_redis: bool = False):
        self.config = config
        self.nodes: Dict[str, DistributedCacheNode] = {}
        self._primary_node: Optional[DistributedCacheNode] = None
        self._lock = threading.Lock()
        self.mock_redis = mock_redis
        self._shared_redis_store: Dict[str, Any] = {}  # Shared mock Redis storage
    
    def register_node(self, machine_id: str, node: DistributedCacheNode) -> bool:
        """Register node in cluster"""
        try:
            with self._lock:
                self.nodes[machine_id] = node
                if not self._primary_node:
                    self._primary_node = node
                logger.info(f"Registered cache node: {machine_id}")
                return True
        except Exception as e:
            logger.error(f"Error registering node {machine_id}: {e}")
            return False
    
    def create_node(self, machine_id: str) -> DistributedCacheNode:
        """Create and register new node"""
        config = DistributedCacheConfig(
            machine_id=machine_id,
            redis_host=self.config.redis_host,
            redis_port=self.config.redis_port,
            enable_persistence=self.config.enable_persistence
        )
        node = DistributedCacheNode(config, self.mock_redis)
        
        # For mock mode with cluster, use shared storage
        if self.mock_redis and hasattr(node.redis, '_local_store'):
            node.redis._local_store = self._shared_redis_store
        
        self.register_node(machine_id, node)
        return node
    
    def set(self, key: str, value: Any, ttl_seconds: Optional[int] = None) -> bool:
        """Set value across cluster"""
        if self._primary_node:
            return self._primary_node.set(key, value, ttl_seconds)
        return False
    
    def get(self, key: str) -> Optional[Any]:
        """Get value from cluster"""
        if self._primary_node:
            return self._primary_node.get(key)
        return None
    
    def invalidate(self, key: str) -> bool:
        """Invalidate across cluster"""
        if self._primary_node:
            return self._primary_node.invalidate(key)
        return False
    
    def get_cluster_stats(self) -> Dict[str, Any]:
        """Get stats from all nodes"""
        with self._lock:
            return {
                "cluster_size": len(self.nodes),
                "timestamp": datetime.now().isoformat(),
                "nodes": {
                    machine_id: node.get_stats()
                    for machine_id, node in self.nodes.items()
                }
            }
    
    def start_all_sync(self) -> None:
        """Start sync on all nodes"""
        with self._lock:
            for node in self.nodes.values():
                node.start_sync()
    
    def stop_all_sync(self) -> None:
        """Stop sync on all nodes"""
        with self._lock:
            for node in self.nodes.values():
                node.stop_sync()


# Integration helper
def enable_distributed_caching(
    orchestrator: Any,
    config: Optional[DistributedCacheConfig] = None,
    mock_redis: bool = False
) -> DistributedCacheCluster:
    """Enable distributed caching on orchestrator"""
    if config is None:
        config = DistributedCacheConfig()
    
    cluster = DistributedCacheCluster(config, mock_redis)
    primary_node = cluster.create_node(config.machine_id)
    primary_node.start_sync()
    
    # Replace orchestrator's cache with distributed cache
    orchestrator.distributed_cache = cluster
    orchestrator.distributed_cache_primary = primary_node
    
    logger.info(f"Distributed caching enabled on orchestrator")
    return cluster
