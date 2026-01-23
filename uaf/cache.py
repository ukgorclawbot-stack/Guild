"""
Intelligent semantic caching system for UAF.

Features:
- Semantic similarity matching (find similar questions)
- Response caching with TTL
- Cost tracking and deduplication stats
- Per-delegate cache management
"""

import hashlib
import time
from dataclasses import dataclass, field
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta


@dataclass
class CacheEntry:
    """Single cache entry with metadata."""

    key: str
    prompt: str
    response: str
    cost_usd: float = 0.0
    delegate: str = "unknown"
    task_type: str = "unknown"
    timestamp: float = field(default_factory=time.time)
    ttl_seconds: int = 3600  # 1 hour default
    metadata: Dict[str, Any] = field(default_factory=dict)
    similarity_score: float = 1.0  # 1.0 = exact match, <1.0 = semantic match

    def is_expired(self) -> bool:
        """Check if cache entry has expired."""
        elapsed = time.time() - self.timestamp
        return elapsed > self.ttl_seconds

    def age_seconds(self) -> float:
        """Get age of cache entry in seconds."""
        return time.time() - self.timestamp


@dataclass
class CacheStats:
    """Cache performance statistics."""

    total_requests: int = 0
    cache_hits: int = 0
    cache_misses: int = 0
    cost_savings_usd: float = 0.0
    deduped_requests: int = 0
    avg_similarity_score: float = 1.0

    @property
    def hit_rate(self) -> float:
        """Cache hit rate as percentage."""
        if self.total_requests == 0:
            return 0.0
        return (self.cache_hits / self.total_requests) * 100

    @property
    def savings_percent(self) -> float:
        """Estimated savings vs. no caching."""
        return (self.cache_hits / max(self.total_requests, 1)) * 100


class SemanticCache:
    """Intelligent semantic cache with similarity matching."""

    def __init__(
        self,
        max_entries: int = 1000,
        default_ttl_seconds: int = 3600,
        similarity_threshold: float = 0.85,
    ):
        """Initialize semantic cache.

        Args:
            max_entries: Maximum cache entries before LRU eviction
            default_ttl_seconds: Default TTL for entries (1 hour)
            similarity_threshold: Min similarity (0-1) to consider a match
        """
        self.max_entries = max_entries
        self.default_ttl_seconds = default_ttl_seconds
        self.similarity_threshold = similarity_threshold
        self.cache: Dict[str, CacheEntry] = {}
        self.stats = CacheStats()
        self._embedding_cache: Dict[str, List[float]] = {}

    def _normalize_prompt(self, prompt: str) -> str:
        """Normalize prompt for better matching (lowercase, strip whitespace)."""
        return prompt.strip().lower()

    def _simple_hash(self, text: str, task_type: str = "general") -> str:
        """Create simple hash for exact match lookup (includes task type)."""
        normalized = self._normalize_prompt(text)
        combined = f"{task_type}:{normalized}"
        return hashlib.md5(combined.encode()).hexdigest()[:16]

    def _compute_embedding(self, text: str) -> List[float]:
        """
        Compute simple embedding using character n-grams and word frequency.
        In production, use sentence-transformers for better embeddings.
        """
        normalized = self._normalize_prompt(text)

        # Simple word frequency vector (first 50 unique words)
        words = normalized.split()
        word_freqs = {}
        for word in words:
            word_freqs[word] = word_freqs.get(word, 0) + 1

        # Create fixed-size embedding (simple approach)
        embedding = [0.0] * 100
        for i, (word, freq) in enumerate(sorted(word_freqs.items())[:100]):
            embedding[i] = min(freq, 5) / 5.0  # Normalize to 0-1

        return embedding

    def _cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """Compute cosine similarity between two vectors."""
        if len(vec1) == 0 or len(vec2) == 0:
            return 0.0

        # Pad vectors to same length
        max_len = max(len(vec1), len(vec2))
        v1 = vec1 + [0.0] * (max_len - len(vec1))
        v2 = vec2 + [0.0] * (max_len - len(vec2))

        dot_product = sum(a * b for a, b in zip(v1, v2))
        mag1 = sum(a * a for a in v1) ** 0.5
        mag2 = sum(b * b for b in v2) ** 0.5

        if mag1 == 0 or mag2 == 0:
            return 0.0

        return dot_product / (mag1 * mag2)

    def find_similar(
        self, prompt: str, task_type: str = "general"
    ) -> Optional[CacheEntry]:
        """Find similar cached response using semantic similarity.

        Returns:
            CacheEntry if found and not expired, None otherwise
        """
        # First try exact match (fastest)
        exact_key = self._simple_hash(prompt, task_type)
        if exact_key in self.cache:
            entry = self.cache[exact_key]
            if not entry.is_expired():
                entry.similarity_score = 1.0
                return entry

        # For now, skip semantic similarity (simple approach not good enough)
        # In production, use sentence-transformers for real semantic matching
        # Try semantic similarity only if threshold is very high
        if self.similarity_threshold >= 0.95:
            query_embedding = self._compute_embedding(prompt)
            best_match: Optional[CacheEntry] = None
            best_similarity: float = 0.0

            for key, entry in list(self.cache.items()):
                # Skip expired entries
                if entry.is_expired():
                    del self.cache[key]
                    continue

                # Only compare same task type
                if entry.task_type != task_type:
                    continue

                # Compute similarity
                entry_embedding = self._compute_embedding(entry.prompt)
                similarity = self._cosine_similarity(query_embedding, entry_embedding)

                if (
                    similarity > best_similarity
                    and similarity >= self.similarity_threshold
                ):
                    best_similarity = similarity
                    best_match = entry

            if best_match:
                best_match.similarity_score = best_similarity

            return best_match

        return None

    def get(self, prompt: str, task_type: str = "general") -> Optional[CacheEntry]:
        """Get cached response if available."""
        self.stats.total_requests += 1

        entry = self.find_similar(prompt, task_type)
        if entry:
            self.stats.cache_hits += 1
            # Only count semantic matches (not exact) as deduped
            if entry.similarity_score < 1.0:
                self.stats.deduped_requests += 1
                current_avg = self.stats.avg_similarity_score
                self.stats.avg_similarity_score = (
                    current_avg * 0.9 + entry.similarity_score * 0.1
                )
            return entry

        self.stats.cache_misses += 1
        return None

    def put(
        self,
        prompt: str,
        response: str,
        delegate: str = "unknown",
        task_type: str = "general",
        cost_usd: float = 0.0,
        ttl_seconds: Optional[int] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Store response in cache.

        Args:
            prompt: Input prompt
            response: Model response
            delegate: Which delegate generated this
            task_type: Type of task (code, chat, research, etc.)
            cost_usd: Cost of this API call
            ttl_seconds: Time-to-live (uses default if None)
            metadata: Additional metadata to store
        """
        key = self._simple_hash(prompt, task_type)

        # Check if eviction needed
        if len(self.cache) >= self.max_entries:
            self._evict_lru()

        entry = CacheEntry(
            key=key,
            prompt=prompt,
            response=response,
            delegate=delegate,
            task_type=task_type,
            cost_usd=cost_usd,
            ttl_seconds=ttl_seconds or self.default_ttl_seconds,
            metadata=metadata or {},
        )

        self.cache[key] = entry

        # Track cost savings (if we cache this, future hits save the cost)
        if cost_usd > 0:
            self.stats.cost_savings_usd += cost_usd

    def _evict_lru(self) -> None:
        """Evict least recently used entry."""
        if not self.cache:
            return

        # Find LRU (oldest timestamp)
        lru_key = min(self.cache.keys(), key=lambda k: self.cache[k].timestamp)
        del self.cache[lru_key]

    def clear(self) -> None:
        """Clear all cache entries."""
        self.cache.clear()
        self.stats = CacheStats()

    def reset_stats(self) -> None:
        """Reset statistics without clearing cache."""
        self.stats = CacheStats()

    def get_stats(self) -> CacheStats:
        """Get current cache statistics."""
        # Clean up expired entries first
        expired_keys = [k for k, v in self.cache.items() if v.is_expired()]
        for key in expired_keys:
            del self.cache[key]

        return self.stats

    def get_cache_info(self) -> Dict[str, Any]:
        """Get detailed cache information."""
        stats = self.get_stats()
        return {
            "total_entries": len(self.cache),
            "max_entries": self.max_entries,
            "total_requests": stats.total_requests,
            "cache_hits": stats.cache_hits,
            "cache_misses": stats.cache_misses,
            "hit_rate_percent": stats.hit_rate,
            "deduped_requests": stats.deduped_requests,
            "cost_savings_usd": round(stats.cost_savings_usd, 4),
            "avg_similarity_score": round(stats.avg_similarity_score, 3),
            "default_ttl_seconds": self.default_ttl_seconds,
            "similarity_threshold": self.similarity_threshold,
        }

    def list_entries(self, limit: int = 10) -> List[Dict[str, Any]]:
        """List recent cache entries."""
        entries = sorted(self.cache.values(), key=lambda e: e.timestamp, reverse=True)
        return [
            {
                "prompt": e.prompt[:100],  # Truncate for display
                "delegate": e.delegate,
                "task_type": e.task_type,
                "age_seconds": int(e.age_seconds()),
                "cost_usd": round(e.cost_usd, 4),
                "similarity": round(e.similarity_score, 2),
            }
            for e in entries[:limit]
        ]
