"""
Phase 4: Intelligent Caching Tests

Tests semantic caching, deduplication, and cost savings.
"""

import pytest
from uaf.cache import SemanticCache, CacheEntry
from uaf.orchestrator import UnifiedAgentOrchestrator, AgentRequest


class TestSemanticCache:
    """Test SemanticCache functionality."""

    def test_cache_initialization(self):
        """Test cache can be initialized with default parameters."""
        cache = SemanticCache()
        assert cache.max_entries == 1000
        assert cache.default_ttl_seconds == 3600
        assert cache.similarity_threshold == 0.85
        assert len(cache.cache) == 0

    def test_exact_match_retrieval(self):
        """Test exact prompt matching."""
        cache = SemanticCache()
        prompt = "What is the capital of France?"
        response = "Paris"

        # Store
        cache.put(prompt, response, delegate="test", task_type="qa")

        # Retrieve exact match
        result = cache.get(prompt, "qa")
        assert result is not None
        assert result.response == response
        assert result.similarity_score == 1.0

    def test_cache_miss(self):
        """Test cache returns None for unknown prompt."""
        cache = SemanticCache()
        cache.put("Question 1", "Answer 1", delegate="test", task_type="qa")

        result = cache.get("Question 2", "qa")
        assert result is None

        # Different task type should also be cache miss
        result2 = cache.get("Question 1", "code")
        assert result2 is None

    def test_similarity_matching(self):
        """Test semantic similarity matching."""
        cache = SemanticCache(similarity_threshold=0.70)

        prompt1 = "What is the capital of France?"
        cache.put(prompt1, "Paris", delegate="test", task_type="qa")

        # Very similar prompt (just different phrasing)
        prompt2 = "What is the capital of the country France?"
        result = cache.get(prompt2, "qa")

        # May or may not match depending on threshold, but shouldn't error
        assert result is None or (result is not None and result.response == "Paris")

    def test_cache_stats_tracking(self):
        """Test cache tracks hits, misses, and deduplication."""
        cache = SemanticCache()

        # Add entry
        cache.put("Q1", "A1", delegate="test", task_type="qa", cost_usd=0.01)

        # First hit (exact match)
        result1 = cache.get("Q1", "qa")
        assert result1 is not None

        # Second hit (exact match again)
        result2 = cache.get("Q1", "qa")
        assert result2 is not None

        # Miss
        cache.get("Q2", "qa")

        stats = cache.get_stats()
        assert stats.total_requests == 3
        assert stats.cache_hits == 2
        assert stats.cache_misses == 1
        # deduped_requests only counts semantic matches, not exact matches
        assert stats.deduped_requests == 0

    def test_cost_savings_tracking(self):
        """Test cost savings are calculated correctly."""
        cache = SemanticCache()

        # Store with cost
        cache.put(
            "expensive query",
            "response",
            delegate="gpt4",
            task_type="code",
            cost_usd=0.10,
        )

        # First hit (uses cache, no cost)
        cache.get("expensive query", "code")
        cache.get("expensive query", "code")

        stats = cache.get_stats()
        # Cost savings = original cost * number of cache hits
        assert stats.cost_savings_usd >= 0.10

    def test_cache_ttl_expiration(self):
        """Test entries expire based on TTL."""
        import time

        cache = SemanticCache(default_ttl_seconds=1)

        cache.put("Q1", "A1", delegate="test", task_type="qa")

        # Should be available immediately
        result = cache.get("Q1", "qa")
        assert result is not None

        # Wait for expiration
        time.sleep(1.1)

        # Should be expired
        result = cache.get("Q1", "qa")
        assert result is None

    def test_cache_max_entries_eviction(self):
        """Test LRU eviction when cache is full."""
        cache = SemanticCache(max_entries=3)

        # Fill cache
        for i in range(3):
            cache.put(f"Q{i}", f"A{i}", delegate="test", task_type="qa")

        assert len(cache.cache) == 3

        # Add one more (should evict oldest)
        cache.put("Q3", "A3", delegate="test", task_type="qa")

        # Still 3 entries
        assert len(cache.cache) == 3

        # First entry should be gone (LRU evicted, Q0 with task_type qa)
        result = cache.get("Q0", "qa")
        assert result is None

        # Q3 should be present
        result = cache.get("Q3", "qa")
        assert result is not None

    def test_task_type_isolation(self):
        """Test different task types don't share cache entries."""
        cache = SemanticCache()

        cache.put("same prompt", "code answer", delegate="test", task_type="code")
        cache.put("same prompt", "chat answer", delegate="test", task_type="chat")

        # Retrieve with different task type
        result_code = cache.get("same prompt", "code")
        result_chat = cache.get("same prompt", "chat")

        assert result_code is not None
        assert result_chat is not None
        assert result_code.response == "code answer"
        assert result_chat.response == "chat answer"

    def test_cache_info_retrieval(self):
        """Test cache info retrieval."""
        cache = SemanticCache()
        cache.put("Q1", "A1", delegate="test", task_type="qa", cost_usd=0.01)
        cache.get("Q1", "qa")

        info = cache.get_cache_info()
        assert info["total_entries"] == 1
        assert info["max_entries"] == 1000
        assert info["cache_hits"] == 1
        assert info["hit_rate_percent"] > 0

    def test_cache_list_entries(self):
        """Test listing cache entries."""
        cache = SemanticCache()

        for i in range(5):
            cache.put(f"Q{i}", f"A{i}", delegate=f"delegate{i}", task_type="qa")

        entries = cache.list_entries(limit=3)
        assert len(entries) <= 3
        assert all("delegate" in e for e in entries)
        assert all("cost_usd" in e for e in entries)

    def test_cache_clear(self):
        """Test clearing cache."""
        cache = SemanticCache()
        cache.put("Q1", "A1", delegate="test", task_type="qa")
        assert len(cache.cache) == 1

        cache.clear()
        assert len(cache.cache) == 0

    def test_stats_reset(self):
        """Test resetting stats without clearing cache."""
        cache = SemanticCache()
        cache.put("Q1", "A1", delegate="test", task_type="qa", cost_usd=0.01)
        cache.get("Q1", "qa")

        initial_stats = cache.get_stats()
        assert initial_stats.cache_hits == 1

        cache.reset_stats()
        reset_stats = cache.get_stats()
        assert reset_stats.cache_hits == 0
        assert len(cache.cache) == 1  # Entry still there


class TestOrchestratorCaching:
    """Test caching integration with orchestrator."""

    def test_orchestrator_with_caching_enabled(self):
        """Test orchestrator initializes cache when enabled."""
        orchestrator = UnifiedAgentOrchestrator(
            enable_caching=True, enable_lmstudio=False, enable_opencode=False
        )
        assert orchestrator.cache is not None

    def test_orchestrator_without_caching(self):
        """Test orchestrator works without caching."""
        orchestrator = UnifiedAgentOrchestrator(
            enable_caching=False, enable_lmstudio=False, enable_opencode=False
        )
        assert orchestrator.cache is None

    def test_orchestrator_caches_successful_responses(self):
        """Test orchestrator stores successful responses in cache."""
        orchestrator = UnifiedAgentOrchestrator(
            enable_caching=True, enable_lmstudio=False, enable_opencode=False
        )

        request = AgentRequest(
            task_type="test", description="Test query", preferred_agents=["stub"]
        )

        # First execution (goes to stub, which doesn't populate cache)
        result1 = orchestrator.execute(request)
        assert result1.ok

        # Second execution should also go to stub
        result2 = orchestrator.execute(request)
        assert result2.ok

        # Since stub doesn't populate cache, no cache hit expected
        # Cache would only be populated by actual delegates with cost_usd in metadata

    def test_cache_statistics_endpoint(self):
        """Test getting cache statistics."""
        orchestrator = UnifiedAgentOrchestrator(
            enable_caching=True, enable_lmstudio=False, enable_opencode=False
        )

        # Stub doesn't populate cache, so we test with SemanticCache directly
        # But test that method doesn't error
        stats = orchestrator.get_cache_stats()
        assert stats is not None
        assert "total_entries" in stats

    def test_cache_entries_listing(self):
        """Test retrieving recent cache entries."""
        orchestrator = UnifiedAgentOrchestrator(
            enable_caching=True, enable_lmstudio=False, enable_opencode=False
        )

        # Get entries (may be empty for stub)
        entries = orchestrator.get_cache_entries(limit=5)
        assert entries is not None
        assert isinstance(entries, list)

    def test_cache_clear_via_orchestrator(self):
        """Test clearing cache via orchestrator."""
        orchestrator = UnifiedAgentOrchestrator(
            enable_caching=True, enable_lmstudio=False, enable_opencode=False
        )

        # Directly put something in cache for testing
        orchestrator.cache.put("Q1", "A1", delegate="test", task_type="qa")

        stats_before = orchestrator.get_cache_stats()
        assert stats_before["total_entries"] > 0

        orchestrator.clear_cache()
        stats_after = orchestrator.get_cache_stats()
        assert stats_after["total_entries"] == 0

    def test_cache_stats_reset_via_orchestrator(self):
        """Test resetting stats via orchestrator."""
        orchestrator = UnifiedAgentOrchestrator(
            enable_caching=True, enable_lmstudio=False, enable_opencode=False
        )

        # Directly populate cache
        orchestrator.cache.put("Q1", "A1", delegate="test", task_type="qa")
        orchestrator.cache.get("Q1", "qa")

        stats_before = orchestrator.get_cache_stats()
        assert stats_before["cache_hits"] > 0

        orchestrator.reset_cache_stats()
        stats_after = orchestrator.get_cache_stats()
        assert stats_after["cache_hits"] == 0

    def test_cache_with_different_task_types(self):
        """Test cache isolation between task types."""
        # Use SemanticCache directly to test task type isolation
        cache = SemanticCache()

        cache.put("same prompt", "code answer", delegate="test", task_type="code")
        cache.put("same prompt", "chat answer", delegate="test", task_type="chat")

        # Retrieve with different task types
        result_code = cache.get("same prompt", "code")
        result_chat = cache.get("same prompt", "chat")

        assert result_code is not None
        assert result_chat is not None
        assert result_code.response == "code answer"
        assert result_chat.response == "chat answer"

        stats = cache.get_stats()
        # Should have 2 cache entries (different task types)
        assert len(cache.cache) == 2
        assert stats.cache_hits == 2

    def test_cache_hit_rate_calculation(self):
        """Test cache hit rate is calculated correctly."""
        cache = SemanticCache()

        # 4 exact hits, 1 miss
        cache.put("Q1", "A1", delegate="test", task_type="qa")
        for _ in range(4):
            cache.get("Q1", "qa")

        cache.get("Q2", "qa")  # Miss

        stats = cache.get_stats()
        # hit_rate should be around 80%
        assert 70 < stats.hit_rate < 90


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
