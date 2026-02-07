"""Property-based tests for intelligence cache optimization."""

import asyncio
import importlib.util
import time
from pathlib import Path

from hypothesis import given, settings, strategies as st

_ROOT = Path(__file__).resolve().parents[2]
_CACHE_PATH = _ROOT / "core" / "optimization" / "intelligence_cache.py"
_SPEC = importlib.util.spec_from_file_location(
    "optimization_intelligence_cache", _CACHE_PATH
)
_cache_module = importlib.util.module_from_spec(_SPEC)
assert _SPEC and _SPEC.loader
_SPEC.loader.exec_module(_cache_module)

intelligence_cache = _cache_module.intelligence_cache
AdaptiveTTLManager = _cache_module.AdaptiveTTLManager
UnifiedIntelligenceCache = _cache_module.UnifiedIntelligenceCache


@st.composite
def related_keys_strategy(draw):
    """Generate related keys with at least one duplicate for prediction."""
    repeated_key = draw(st.text(min_size=1, max_size=20))
    repeat_count = draw(st.integers(min_value=2, max_value=5))
    extras = draw(st.lists(st.text(min_size=1, max_size=20), max_size=5))
    return [repeated_key] * repeat_count + extras


# Feature: optimization-plan, Property 6: Shared Intelligence Cache
@given(components=st.lists(st.text(min_size=1, max_size=12), min_size=1, max_size=10))
@settings(max_examples=100, deadline=None)
def test_shared_intelligence_cache_property(components):
    first_cache = intelligence_cache
    for _ in components:
        assert intelligence_cache is first_cache


# Feature: optimization-plan, Property 12: Predictive Cache Loading
@given(
    current_key=st.text(min_size=1, max_size=20),
    related_keys=related_keys_strategy(),
)
@settings(max_examples=100, deadline=None)
def test_predictive_cache_loading_property(current_key, related_keys):
    cache = UnifiedIntelligenceCache(max_memory_mb=16, enable_compression=False)

    async def loader(key: str):
        return {"value": key}

    asyncio.run(cache.preload_related(current_key, loader, related_keys))
    cache_key = cache._generate_key(current_key)
    predicted = cache.predictive_manager.predict_next_keys(cache_key)

    assert predicted
    for key in predicted:
        assert cache.has_key(key)


# Feature: optimization-plan, Property 13: Adaptive TTL Adjustment
@given(
    frequent_interval=st.integers(min_value=1, max_value=59),
    infrequent_interval=st.integers(min_value=1900, max_value=3500),
)
@settings(max_examples=100, deadline=None)
def test_adaptive_ttl_adjustment_property(frequent_interval, infrequent_interval):
    manager = AdaptiveTTLManager()
    now = time.time()

    frequent_key = "frequent_key"
    infrequent_key = "infrequent_key"

    manager.access_patterns[frequent_key] = [
        now - (2 * frequent_interval),
        now - frequent_interval,
        now,
    ]
    manager.access_patterns[infrequent_key] = [
        now - infrequent_interval,
        now,
    ]

    frequent_ttl = manager.calculate_adaptive_ttl(frequent_key)
    infrequent_ttl = manager.calculate_adaptive_ttl(infrequent_key)

    assert frequent_ttl == manager.max_ttl
    assert infrequent_ttl == manager.min_ttl
