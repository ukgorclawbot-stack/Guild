"""
Test suite for UnifiedDiscovery system.
"""

import asyncio
import json
from pathlib import Path
from core.unified_discovery import (
    UnifiedDiscovery,
    DiscoverySeed,
    DiscoveryItem,
    LocalScorer,
    FixtureCollector,
    PluginCollector,
    normalize_url,
    slugify,
    stable_id,
    SourceType,
)


def test_url_normalization():
    """Test URL normalization."""
    assert normalize_url("github.com/user/repo") == "https://github.com/user/repo"
    assert normalize_url("https://example.com:443/path") == "https://example.com/path"
    assert normalize_url("  ") == "https://example.invalid/unknown"
    assert normalize_url("") == "https://example.invalid/unknown"
    print("✅ URL normalization working")


def test_slugify():
    """Test slug generation."""
    assert slugify("Hello World!") == "hello-world"
    assert slugify("C# .NET Development") == "c-net-development"
    assert slugify("   ") == "untitled"
    assert slugify("a" * 100, max_length=20) == "a" * 20
    print("✅ Slugify working")


def test_stable_id():
    """Test stable ID generation."""
    id1 = stable_id("test", "component1", "component2")
    id2 = stable_id("test", "component1", "component2")
    id3 = stable_id("test", "component1", "different")
    
    assert id1 == id2  # Same inputs = same ID
    assert id1 != id3  # Different inputs = different ID
    assert id1.startswith("test-")
    print("✅ Stable ID generation working")


def test_local_scorer():
    """Test local scoring algorithm."""
    scorer = LocalScorer()
    
    # Create test item
    item = DiscoveryItem(
        item_id="test-item-1",
        seed_id="test-seed-1",
        title="Python FastAPI Development for AI Applications",
        url="https://github.com/example/fastapi-ai",
        source_type=SourceType.GITHUB_TRENDING,
        snippet="Build modern AI-powered APIs with Python and FastAPI",
    )
    
    context = {
        "aas_lexicon": ["python", "ai", "api", "automation"],
        "topic": "python api development",
    }
    
    scored = scorer.score(item, context)
    
    # Verify scoring
    assert 0.0 <= scored.score <= 1.0
    assert 0.0 <= scored.confidence <= 1.0
    assert len(scored.tags) > 0
    assert "python" in scored.tags or "ai" in scored.tags or "api" in scored.tags
    assert scored.reason  # Has explanation
    
    print(f"✅ Local scorer working (score={scored.score:.3f}, tags={scored.tags})")


def test_fixture_collector(tmp_path: Path):
    """Test fixture collection."""
    fixtures_dir = tmp_path / "fixtures"
    fixtures_dir.mkdir()
    
    # Create test fixture
    fixture_data = {
        "items": [
            {
                "title": "Python FastAPI Guide",
                "url": "https://fastapi.tiangolo.com",
                "snippet": "Modern Python web framework for building APIs",
            },
            {
                "title": "React Documentation",
                "url": "https://react.dev",
                "snippet": "JavaScript library for building user interfaces",
            },
        ]
    }
    
    fixture_file = fixtures_dir / "test_fixture.json"
    with open(fixture_file, "w") as f:
        json.dump(fixture_data, f)
    
    # Test collection
    collector = FixtureCollector(fixtures_dir)
    seed = DiscoverySeed(
        seed_id="test-seed-1",
        topic="python api",
    )
    
    items = collector.collect(seed, max_items=10)
    
    assert len(items) >= 1  # Should find Python item
    assert any("python" in item.title.lower() for item in items)
    
    print(f"✅ Fixture collector working ({len(items)} items collected)")


def test_plugin_collector(tmp_path: Path):
    """Test plugin discovery."""
    plugins_dir = tmp_path / "plugins"
    plugin1_dir = plugins_dir / "test_plugin"
    plugin1_dir.mkdir(parents=True)
    
    # Create test plugin manifest
    manifest = {
        "name": "test_discovery_plugin",
        "version": "1.0.0",
        "description": "Test plugin for discovery validation",
        "capabilities": ["search", "collection"],
    }
    
    manifest_file = plugin1_dir / "manifest.json"
    with open(manifest_file, "w") as f:
        json.dump(manifest, f)
    
    # Test collection
    collector = PluginCollector([plugins_dir])
    seed = DiscoverySeed(
        seed_id="test-plugin-seed",
        topic="discovery",
    )
    
    items = collector.collect(seed, max_items=10)
    
    assert len(items) >= 1
    assert any("test_discovery_plugin" in item.title for item in items)
    assert items[0].metadata.get("capabilities") == ["search", "collection"]
    
    print(f"✅ Plugin collector working ({len(items)} plugins discovered)")


async def test_unified_discovery_integration(tmp_path: Path):
    """Test full UnifiedDiscovery system."""
    
    # Set up test environment
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    
    fixtures_dir = workspace / "artifacts" / "discovery" / "fixtures"
    fixtures_dir.mkdir(parents=True)
    
    # Create fixture
    fixture_data = {
        "items": [
            {
                "title": "AAS Plugin Development Guide",
                "url": "https://example.com/aas-plugins",
                "snippet": "Learn to build automation plugins for AAS orchestration",
            },
        ]
    }
    
    fixture_file = fixtures_dir / "aas_guides.json"
    with open(fixture_file, "w") as f:
        json.dump(fixture_data, f)
    
    # Mock hub
    class MockHub:
        pass
    
    hub = MockHub()
    
    # Create discovery system
    discovery = UnifiedDiscovery(hub, workspace_root=workspace)
    
    # Test discovery
    results = await discovery.discover(
        topic="aas plugin automation",
        max_items_per_source=10,
        min_score=0.0,  # Accept all for testing
    )
    
    assert len(results) > 0
    assert all(hasattr(r, "score") for r in results)
    assert all(hasattr(r, "confidence") for r in results)
    
    print(f"✅ Discovery integration working ({len(results)} results)")
    
    # Test artifact generation
    artifact = await discovery.generate_research_artifact(
        topic="AAS Plugin Development",
        scored_items=results,
        top_k=min(3, len(results)),
    )
    
    assert artifact.title == "AAS Plugin Development"
    assert len(artifact.markdown) > 0
    assert "## Summary" in artifact.markdown
    assert len(artifact.supporting_items) > 0
    
    print(f"✅ Artifact generation working (confidence={artifact.confidence:.3f})")
    
    # Test artifact saving
    filepath = await discovery.save_artifact(artifact)
    assert filepath.exists()
    assert filepath.suffix == ".md"
    
    print(f"✅ Artifact saving working ({filepath.name})")


async def test_plugin_discovery_api(tmp_path: Path):
    """Test plugin-specific discovery API."""
    workspace = tmp_path / "workspace"
    plugins_dir = workspace / "plugins"
    plugins_dir.mkdir(parents=True)
    
    # Create test plugins
    for i in range(3):
        plugin_dir = plugins_dir / f"plugin_{i}"
        plugin_dir.mkdir()
        
        manifest = {
            "name": f"test_plugin_{i}",
            "version": "1.0.0",
            "description": f"Test plugin {i} for validation",
            "capabilities": ["test", "validation"],
        }
        
        with open(plugin_dir / "manifest.json", "w") as f:
            json.dump(manifest, f)
    
    # Mock hub
    class MockHub:
        pass
    
    hub = MockHub()
    discovery = UnifiedDiscovery(hub, workspace_root=workspace)
    
    # Discover all plugins
    plugins = await discovery.discover_plugins()
    
    assert len(plugins) >= 3  # At least the 3 we created
    assert any("test_plugin" in p.title for p in plugins)
    
    print(f"✅ Plugin discovery API working ({len(plugins)} plugins found)")


def run_all_tests():
    """Run all tests."""
    print("\n🧪 Testing UnifiedDiscovery System\n")
    
    # Sync tests
    test_url_normalization()
    test_slugify()
    test_stable_id()
    test_local_scorer()
    
    # Tests requiring file system
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        
        test_fixture_collector(tmp_path)
        test_plugin_collector(tmp_path)
        
        # Async tests
        asyncio.run(test_unified_discovery_integration(tmp_path))
        asyncio.run(test_plugin_discovery_api(tmp_path))
    
    print("\n✅ All UnifiedDiscovery tests passed!\n")


if __name__ == "__main__":
    run_all_tests()
