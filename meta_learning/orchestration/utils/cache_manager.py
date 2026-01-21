"""
Orchestration Cache Manager

This module provides comprehensive caching capabilities for the plugin orchestration
system, including discovery results, analysis data, and strategy synthesis caching.
"""

from typing import Dict, List, Any, Optional, Union
import time
import hashlib
import json
import pickle
from dataclasses import dataclass, field
from collections import defaultdict
from loguru import logger


@dataclass
class CacheEntry:
    """Individual cache entry"""
    key: str
    value: Any
    created_at: float
    last_accessed: float
    access_count: int = 0
    ttl_seconds: Optional[float] = None
    tags: List[str] = field(default_factory=list)
    
    @property
    def is_expired(self) -> bool:
        """Check if cache entry is expired"""
        if self.ttl_seconds is None:
            return False
        return (time.time() - self.created_at) > self.ttl_seconds
    
    @property
    def age_seconds(self) -> float:
        """Get age of cache entry in seconds"""
        return time.time() - self.created_at
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation (excluding value)"""
        return {
            "key": self.key,
            "created_at": self.created_at,
            "last_accessed": self.last_accessed,
            "access_count": self.access_count,
            "ttl_seconds": self.ttl_seconds,
            "tags": self.tags,
            "age_seconds": self.age_seconds,
            "is_expired": self.is_expired
        }


class OrchestrationCacheManager:
    """Comprehensive cache manager for orchestration system"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.max_cache_size = config.get("max_cache_size", 10000)
        self.default_ttl_seconds = config.get("default_ttl_seconds", 3600)  # 1 hour
        self.cleanup_interval_seconds = config.get("cleanup_interval_seconds", 300)  # 5 minutes
        self.enable_persistence = config.get("enable_persistence", False)
        self.persistence_file = config.get("persistence_file", "orchestration_cache.pkl")
        
        # Cache storage
        self.cache: Dict[str, CacheEntry] = {}
        self.tag_index: Dict[str, List[str]] = defaultdict(list)
        
        # Statistics
        self.cache_hits = 0
        self.cache_misses = 0
        self.cache_evictions = 0
        self.last_cleanup_time = time.time()
        
        logger.info("💾 Orchestration Cache Manager initialized")
        logger.info(f"📊 Configuration: max_size={self.max_cache_size}, "
                   f"default_ttl={self.default_ttl_seconds}s, persistence={self.enable_persistence}")
        
        # Load persisted cache if enabled
        if self.enable_persistence:
            self._load_cache()
    
    def put(self, 
            key: str, 
            value: Any, 
            ttl_seconds: Optional[float] = None,
            tags: List[str] = None) -> bool:
        """Store value in cache"""
        
        if tags is None:
            tags = []
        
        if ttl_seconds is None:
            ttl_seconds = self.default_ttl_seconds
        
        # Check if we need to evict entries
        if len(self.cache) >= self.max_cache_size:
            self._evict_entries()
        
        # Create cache entry
        entry = CacheEntry(
            key=key,
            value=value,
            created_at=time.time(),
            last_accessed=time.time(),
            ttl_seconds=ttl_seconds,
            tags=tags
        )
        
        # Store in cache
        self.cache[key] = entry
        
        # Update tag index
        for tag in tags:
            if key not in self.tag_index[tag]:
                self.tag_index[tag].append(key)
        
        logger.debug(f"💾 Cached: {key} (ttl: {ttl_seconds}s, tags: {tags})")
        
        # Periodic cleanup
        self._periodic_cleanup()
        
        return True
    
    def get(self, key: str) -> Optional[Any]:
        """Retrieve value from cache"""
        
        if key not in self.cache:
            self.cache_misses += 1
            logger.debug(f"💾 Cache miss: {key}")
            return None
        
        entry = self.cache[key]
        
        # Check if expired
        if entry.is_expired:
            self._remove_entry(key)
            self.cache_misses += 1
            logger.debug(f"💾 Cache expired: {key}")
            return None
        
        # Update access statistics
        entry.last_accessed = time.time()
        entry.access_count += 1
        
        self.cache_hits += 1
        logger.debug(f"💾 Cache hit: {key}")
        
        return entry.value
    
    def exists(self, key: str) -> bool:
        """Check if key exists in cache (without accessing)"""
        
        if key not in self.cache:
            return False
        
        entry = self.cache[key]
        if entry.is_expired:
            self._remove_entry(key)
            return False
        
        return True
    
    def delete(self, key: str) -> bool:
        """Delete entry from cache"""
        
        if key in self.cache:
            self._remove_entry(key)
            logger.debug(f"💾 Deleted: {key}")
            return True
        
        return False
    
    def delete_by_tag(self, tag: str) -> int:
        """Delete all entries with specified tag"""
        
        if tag not in self.tag_index:
            return 0
        
        keys_to_delete = list(self.tag_index[tag])
        deleted_count = 0
        
        for key in keys_to_delete:
            if self.delete(key):
                deleted_count += 1
        
        logger.info(f"💾 Deleted {deleted_count} entries with tag: {tag}")
        return deleted_count
    
    def get_by_tag(self, tag: str) -> Dict[str, Any]:
        """Get all entries with specified tag"""
        
        if tag not in self.tag_index:
            return {}
        
        results = {}
        
        for key in self.tag_index[tag]:
            value = self.get(key)  # This handles expiration checking
            if value is not None:
                results[key] = value
        
        return results
    
    def clear(self) -> int:
        """Clear all cache entries"""
        
        count = len(self.cache)
        self.cache.clear()
        self.tag_index.clear()
        
        logger.info(f"💾 Cleared {count} cache entries")
        return count
    
    def _remove_entry(self, key: str):
        """Remove entry and update indices"""
        
        if key not in self.cache:
            return
        
        entry = self.cache[key]
        
        # Remove from tag index
        for tag in entry.tags:
            if key in self.tag_index[tag]:
                self.tag_index[tag].remove(key)
            
            # Clean up empty tag lists
            if not self.tag_index[tag]:
                del self.tag_index[tag]
        
        # Remove from cache
        del self.cache[key]
    
    def _evict_entries(self):
        """Evict entries when cache is full"""
        
        # First, remove expired entries
        expired_keys = [key for key, entry in self.cache.items() if entry.is_expired]
        for key in expired_keys:
            self._remove_entry(key)
            self.cache_evictions += 1
        
        # If still over limit, use LRU eviction
        if len(self.cache) >= self.max_cache_size:
            # Sort by last accessed time (oldest first)
            sorted_entries = sorted(
                self.cache.items(),
                key=lambda x: x[1].last_accessed
            )
            
            # Evict oldest entries
            entries_to_evict = len(self.cache) - self.max_cache_size + 1
            for key, _ in sorted_entries[:entries_to_evict]:
                self._remove_entry(key)
                self.cache_evictions += 1
        
        logger.debug(f"💾 Evicted entries, cache size now: {len(self.cache)}")
    
    def _periodic_cleanup(self):
        """Perform periodic cleanup of expired entries"""
        
        current_time = time.time()
        
        if (current_time - self.last_cleanup_time) < self.cleanup_interval_seconds:
            return
        
        # Remove expired entries
        expired_keys = [key for key, entry in self.cache.items() if entry.is_expired]
        for key in expired_keys:
            self._remove_entry(key)
        
        self.last_cleanup_time = current_time
        
        if expired_keys:
            logger.debug(f"💾 Cleanup removed {len(expired_keys)} expired entries")
    
    def _load_cache(self):
        """Load cache from persistence file"""
        
        try:
            with open(self.persistence_file, 'rb') as f:
                persisted_data = pickle.load(f)
                
                # Restore cache entries
                for key, entry_data in persisted_data.get('cache', {}).items():
                    entry = CacheEntry(**entry_data)
                    
                    # Skip expired entries
                    if not entry.is_expired:
                        self.cache[key] = entry
                        
                        # Rebuild tag index
                        for tag in entry.tags:
                            if key not in self.tag_index[tag]:
                                self.tag_index[tag].append(key)
                
                logger.info(f"💾 Loaded {len(self.cache)} cache entries from persistence")
                
        except FileNotFoundError:
            logger.debug("💾 No persistence file found, starting with empty cache")
        except Exception as e:
            logger.warning(f"💾 Failed to load cache from persistence: {e}")
    
    def _save_cache(self):
        """Save cache to persistence file"""
        
        if not self.enable_persistence:
            return
        
        try:
            # Prepare data for serialization
            cache_data = {}
            for key, entry in self.cache.items():
                if not entry.is_expired:
                    # Convert entry to dict, excluding the value if it's not serializable
                    entry_dict = {
                        'key': entry.key,
                        'value': entry.value,
                        'created_at': entry.created_at,
                        'last_accessed': entry.last_accessed,
                        'access_count': entry.access_count,
                        'ttl_seconds': entry.ttl_seconds,
                        'tags': entry.tags
                    }
                    cache_data[key] = entry_dict
            
            persisted_data = {
                'cache': cache_data,
                'metadata': {
                    'saved_at': time.time(),
                    'cache_hits': self.cache_hits,
                    'cache_misses': self.cache_misses,
                    'cache_evictions': self.cache_evictions
                }
            }
            
            with open(self.persistence_file, 'wb') as f:
                pickle.dump(persisted_data, f)
            
            logger.debug(f"💾 Saved {len(cache_data)} cache entries to persistence")
            
        except Exception as e:
            logger.warning(f"💾 Failed to save cache to persistence: {e}")
    
    def generate_cache_key(self, *args, **kwargs) -> str:
        """Generate cache key from arguments"""
        
        # Create a string representation of all arguments
        key_data = {
            'args': args,
            'kwargs': sorted(kwargs.items())
        }
        
        key_string = json.dumps(key_data, sort_keys=True, default=str)
        
        # Generate hash
        return hashlib.md5(key_string.encode()).hexdigest()
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        
        total_requests = self.cache_hits + self.cache_misses
        hit_rate = self.cache_hits / total_requests if total_requests > 0 else 0
        
        # Calculate cache size statistics
        total_entries = len(self.cache)
        expired_entries = sum(1 for entry in self.cache.values() if entry.is_expired)
        
        # Calculate age statistics
        if self.cache:
            ages = [entry.age_seconds for entry in self.cache.values()]
            avg_age = sum(ages) / len(ages)
            max_age = max(ages)
        else:
            avg_age = 0
            max_age = 0
        
        return {
            "cache_performance": {
                "cache_hits": self.cache_hits,
                "cache_misses": self.cache_misses,
                "hit_rate": hit_rate,
                "cache_evictions": self.cache_evictions
            },
            "cache_size": {
                "total_entries": total_entries,
                "expired_entries": expired_entries,
                "active_entries": total_entries - expired_entries,
                "max_cache_size": self.max_cache_size,
                "utilization": total_entries / self.max_cache_size
            },
            "cache_age": {
                "average_age_seconds": avg_age,
                "maximum_age_seconds": max_age
            },
            "tag_statistics": {
                "total_tags": len(self.tag_index),
                "tags": {tag: len(keys) for tag, keys in self.tag_index.items()}
            },
            "configuration": {
                "default_ttl_seconds": self.default_ttl_seconds,
                "cleanup_interval_seconds": self.cleanup_interval_seconds,
                "enable_persistence": self.enable_persistence
            }
        }
    
    def cleanup_expired(self) -> int:
        """Manually trigger cleanup of expired entries"""
        
        expired_keys = [key for key, entry in self.cache.items() if entry.is_expired]
        
        for key in expired_keys:
            self._remove_entry(key)
        
        logger.info(f"💾 Manual cleanup removed {len(expired_keys)} expired entries")
        return len(expired_keys)
    
    def __del__(self):
        """Destructor - save cache if persistence is enabled"""
        if hasattr(self, 'enable_persistence') and self.enable_persistence:
            self._save_cache()