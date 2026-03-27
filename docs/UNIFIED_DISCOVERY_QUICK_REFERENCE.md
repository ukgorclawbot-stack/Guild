# UnifiedDiscovery Quick Reference

## Basic Usage

```python
# Access via hub
discovery = hub.unified_discovery

# Simple discovery
results = await discovery.discover(topic="python api frameworks")

# Advanced discovery
results = await discovery.discover(
    topic="machine learning libraries",
    sources=[SourceType.RSS_FEED, SourceType.GITHUB_TRENDING],
    max_items_per_source=10,
    min_score=0.50,  # Higher threshold
)

# Plugin discovery
plugins = await discovery.discover_plugins()
ai_plugins = await discovery.discover_plugins(query="ai")

# Generate research artifact
artifact = await discovery.generate_research_artifact(
    topic="Modern Python APIs",
    scored_items=results,
    top_k=5,
)

# Save artifact
filepath = await discovery.save_artifact(artifact)
```

## Source Types

```python
from core.unified_discovery import SourceType

SourceType.LOCAL_FIXTURE      # Local test fixtures
SourceType.LOCAL_CACHE         # Cached discoveries
SourceType.RSS_FEED           # RSS/Atom feeds
SourceType.GITHUB_TRENDING    # GitHub trending
SourceType.GITHUB_SEARCH      # GitHub search
SourceType.PLUGIN_REGISTRY    # Plugin manifests
SourceType.EXTERNAL_API       # External APIs
```

## Data Models

```python
# Discovery item
class DiscoveryItem:
    item_id: str
    title: str
    url: str
    source_type: str
    snippet: str
    content: str

# Scored result
class ScoredItem:
    item: DiscoveryItem
    score: float        # 0.0-1.0
    confidence: float   # 0.0-1.0
    tags: List[str]     # ["python", "api", "ai"]
    reason: str         # "trust=0.75, tags=python,api"

# Research artifact
class ResearchArtifact:
    artifact_id: str
    title: str
    markdown: str
    confidence: float
    supporting_items: List[ScoredItem]
```

## Scoring Formula

```
score = 0.45 × trust + 0.40 × relevance + 0.15 × novelty

trust:     Source reliability (0.60-0.85)
relevance: Lexicon + domain tags (0.0-1.0)
novelty:   Tag diversity + freshness (0.0-1.0)
```

## Domain Tags

Auto-classified into: `dotnet`, `python`, `javascript`, `ai`, `devops`, `security`, `database`, `api`, `cloud`, `testing`, `general`

## Migration Examples

### From Merlin
```python
# OLD
from Merlin.merlin_discovery_engine import DiscoveryEngine
engine = DiscoveryEngine(merlin_mode="local")
results = engine.discovery_run(seed)

# NEW
results = await hub.unified_discovery.discover(
    topic=seed.topic,
    sources=[SourceType.LOCAL_FIXTURE],
)
```

### From Library
```python
# OLD
from Library.plugins.discovery_engine.plugin import DiscoveryEngine
engine = DiscoveryEngine(root=workspace)
items = engine.collect_fixture_items(query)

# NEW
results = await hub.unified_discovery.discover(
    topic=query,
    sources=[SourceType.LOCAL_FIXTURE],
)
```

### From Meta-Learning
```python
# OLD
plugins = hub.plugin_discovery_engine.discover()

# NEW
plugins = await hub.unified_discovery.discover_plugins()
```

## Directory Structure

```
artifacts/discovery/
├── fixtures/          # Test fixtures (*.json)
├── cache/            # Cached discoveries
├── queue/            # Work queue items
└── research/         # Generated artifacts (*.md)
```

## Fixture Format

```json
{
  "items": [
    {
      "title": "Item Title",
      "url": "https://example.com/item",
      "snippet": "Brief description",
      "content": "Full content (optional)",
      "published_at": "2026-03-09T12:00:00Z"
    }
  ]
}
```

## Plugin Manifest Format

```json
{
  "name": "my_plugin",
  "version": "1.0.0",
  "description": "Plugin description",
  "capabilities": ["search", "collection"]
}
```

## Defaults

```python
DEFAULT_TOP_K = 5                 # Top items in artifacts
DEFAULT_MIN_SCORE = 0.40          # Minimum relevance score
DEFAULT_MAX_RETRIES = 3           # Retry count for failures
DEFAULT_TIMEOUT_SECONDS = 10.0    # HTTP timeout
```

## Consolidates

- Merlin/merlin_discovery_engine.py (2,787 lines)
- Library/plugins/discovery_engine/plugin.py (2,967 lines)
- CapabilityDiscoveryEngine (meta-learning)
- PluginDiscoveryEngine (meta-learning)

**Total Reduction**: ~6,000 lines → 653 lines (89% reduction)
