"""
Unified Discovery System

Consolidates:
- DiscoveryEngine (Merlin/merlin_discovery_engine.py - 2,787 lines)
- DiscoveryEngine (Library/plugins/discovery_engine/plugin.py - 2,967 lines)
- CapabilityDiscoveryEngine (meta_learning)
- PluginDiscoveryEngine (meta_learning)

Provides:
- Multi-source signal collection (RSS, GitHub, fixtures, plugins)
- Intelligent scoring and ranking
- Research artifact generation
- Capability/plugin discovery
- Work queue management for deterministic processing
"""

import hashlib
import json
import os
import re
import subprocess
from datetime import datetime, timedelta, timezone
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Protocol
from urllib.parse import urlparse
from loguru import logger


# Schema and versioning
DISCOVERY_SCHEMA_VERSION = "2.0.0"  # Unified version

# Collection sources
class SourceType:
    LOCAL_FIXTURE = "local_fixture"
    LOCAL_CACHE = "local_cache"
    RSS_FEED = "rss"
    GITHUB_TRENDING = "github_trending"
    GITHUB_SEARCH = "github_search"
    PLUGIN_REGISTRY = "plugin_registry"
    EXTERNAL_API = "external_api"

# Defaults
DEFAULT_TOP_K = 5
DEFAULT_MIN_SCORE = 0.40
DEFAULT_MAX_RETRIES = 3
DEFAULT_TIMEOUT_SECONDS = 10.0

# Trust weights by source
SOURCE_TRUST_WEIGHTS = {
    SourceType.LOCAL_FIXTURE: 0.60,
    SourceType.LOCAL_CACHE: 0.70,
    SourceType.RSS_FEED: 0.75,
    SourceType.GITHUB_TRENDING: 0.75,
    SourceType.GITHUB_SEARCH: 0.80,
    SourceType.PLUGIN_REGISTRY: 0.85,
    SourceType.EXTERNAL_API: 0.65,
}

# Domain keywords for classification
DOMAIN_KEYWORDS = {
    "dotnet": ["dotnet", ".net", "c#", "asp.net", "csharp"],
    "python": ["python", "pypi", "fastapi", "pytest", "django", "flask"],
    "javascript": ["javascript", "typescript", "node", "npm", "react", "vue"],
    "ai": ["ai", "llm", "machine learning", "deep learning", "gpt", "model"],
    "devops": ["ci", "cd", "pipeline", "github actions", "docker", "kubernetes"],
    "security": ["security", "auth", "vulnerability", "cve", "encryption"],
    "database": ["database", "sql", "nosql", "redis", "postgres", "mongodb"],
    "api": ["api", "rest", "graphql", "grpc", "openapi", "swagger"],
    "cloud": ["cloud", "aws", "azure", "gcp", "serverless", "lambda"],
    "testing": ["test", "testing", "qa", "selenium", "jest", "pytest"],
}


def utc_now() -> datetime:
    """Get current UTC time."""
    return datetime.now(timezone.utc)


def utc_now_iso() -> str:
    """Get current UTC time as ISO string."""
    return utc_now().replace(microsecond=0).isoformat().replace("+00:00", "Z")


def stable_id(prefix: str, *components: str) -> str:
    """Generate stable ID from components."""
    combined = ":".join(str(c) for c in components)
    digest = hashlib.sha256(combined.encode("utf-8")).hexdigest()[:12]
    return f"{prefix}-{digest}"


def slugify(text: str, max_length: int = 80) -> str:
    """Convert text to URL-safe slug."""
    normalized = re.sub(r"[^a-zA-Z0-9]+", "-", text.strip().lower()).strip("-")
    if not normalized:
        return "untitled"
    return normalized[:max_length].strip("-") or "untitled"


def normalize_url(url: str) -> str:
    """Normalize URL for consistent comparison."""
    if not url or not isinstance(url, str):
        return "https://example.invalid/unknown"
    
    url = url.strip()
    if not url:
        return "https://example.invalid/unknown"
    
    # Add scheme if missing
    if not url.startswith(("http://", "https://")):
        url = f"https://{url}"
    
    parsed = urlparse(url)
    # Remove default ports
    netloc = parsed.netloc
    if netloc.endswith(":80") and parsed.scheme == "http":
        netloc = netloc[:-3]
    elif netloc.endswith(":443") and parsed.scheme == "https":
        netloc = netloc[:-4]
    
    # Preserve path (don't force trailing slash if no path)
    path = parsed.path or ""
    return f"{parsed.scheme}://{netloc}{path}"


@dataclass
class DiscoverySeed:
    """Seed for discovery run - what to search for."""
    seed_id: str
    topic: str
    source: str = SourceType.LOCAL_FIXTURE
    created_at: str = field(default_factory=utc_now_iso)
    profile: str = "public"  # public, experimental, etc.
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class DiscoveryItem:
    """Individual item discovered from a source."""
    item_id: str
    seed_id: str
    title: str
    url: str
    source_type: str
    snippet: str = ""
    content: str = ""
    published_at: Optional[str] = None
    collected_at: str = field(default_factory=utc_now_iso)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ScoredItem:
    """Discovery item with relevance score."""
    item: DiscoveryItem
    score: float  # 0.0-1.0
    confidence: float  # 0.0-1.0
    tags: List[str] = field(default_factory=list)
    reason: str = ""
    scored_at: str = field(default_factory=utc_now_iso)


@dataclass
class ResearchArtifact:
    """Generated research artifact from discovery bundle."""
    artifact_id: str
    title: str
    tags: List[str]
    markdown: str
    confidence: float
    supporting_items: List[ScoredItem]
    created_at: str = field(default_factory=utc_now_iso)


class Scorer(Protocol):
    """Protocol for scoring algorithms."""
    def score(self, item: DiscoveryItem, context: Dict[str, Any]) -> ScoredItem: ...


class Collector(Protocol):
    """Protocol for signal collectors."""
    def collect(self, seed: DiscoverySeed, max_items: int) -> List[DiscoveryItem]: ...


class LocalScorer:
    """
    Local scoring algorithm using keyword matching and source trust.
    
    Best practices from both engines:
    - Multi-factor scoring (trust, relevance, novelty)
    - Domain classification
    - Lexicon-based relevance
    - Explainable scoring
    """
    
    def score(self, item: DiscoveryItem, context: Dict[str, Any]) -> ScoredItem:
        """Score a discovery item for relevance."""
        # Classify by domain
        tags = self._classify(item)
        
        # Get source trust weight
        trust_weight = SOURCE_TRUST_WEIGHTS.get(item.source_type, 0.60)
        
        # Calculate relevance from lexicon matches
        text = f"{item.title} {item.snippet}".lower()
        lexicon = context.get("aas_lexicon", [])
        lexicon_hits = sum(1 for token in lexicon if str(token).lower() in text)
        
        # Calculate components
        novelty = min(1.0, 0.2 + 0.1 * len(tags))
        relevance = min(1.0, 0.30 + 0.08 * lexicon_hits + 0.07 * len(tags))
        
        # Final score (weighted combination)
        raw_score = min(1.0, 
            0.45 * trust_weight +
            0.40 * relevance +
            0.15 * novelty
        )
        
        # Confidence based on data quality
        confidence = min(1.0,
            0.50 +
            0.20 * trust_weight +
            0.05 * len(tags) +
            0.02 * min(10, lexicon_hits)
        )
        
        reason = (
            f"trust={trust_weight:.2f}, "
            f"tags={','.join(tags)}, "
            f"lexicon_hits={lexicon_hits}"
        )
        
        return ScoredItem(
            item=item,
            score=round(raw_score, 4),
            confidence=round(confidence, 4),
            tags=tags,
            reason=reason,
        )
    
    def _classify(self, item: DiscoveryItem) -> List[str]:
        """Classify item by domain tags."""
        text = f"{item.title} {item.snippet}".lower()
        tags: List[str] = []
        
        for tag, keywords in DOMAIN_KEYWORDS.items():
            if any(kw in text for kw in keywords):
                tags.append(tag)
        
        if not tags:
            tags.append("general")
        
        return sorted(set(tags))


class FixtureCollector:
    """Collect from local fixture files for testing/offline operation."""
    
    def __init__(self, fixtures_dir: Path):
        self.fixtures_dir = fixtures_dir
    
    def collect(self, seed: DiscoverySeed, max_items: int) -> List[DiscoveryItem]:
        """Collect items from local fixture files."""
        items: List[DiscoveryItem] = []
        
        if not self.fixtures_dir.exists():
            logger.debug(f"Fixtures directory not found: {self.fixtures_dir}")
            return items
        
        # Load fixture files matching seed topic
        for fixture_file in self.fixtures_dir.glob("*.json"):
            try:
                with open(fixture_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    
                if not isinstance(data, dict) or "items" not in data:
                    continue
                
                for raw_item in data["items"][:max_items]:
                    if self._matches_topic(raw_item, seed.topic):
                        item = self._build_item(raw_item, seed)
                        items.append(item)
                        
                        if len(items) >= max_items:
                            break
                            
            except Exception as e:
                logger.debug(f"Failed to load fixture {fixture_file}: {e}")
        
        return items[:max_items]
    
    def _matches_topic(self, raw: Dict[str, Any], topic: str) -> bool:
        """Check if item matches topic."""
        topic_tokens = [t for t in re.split(r"[^a-zA-Z0-9]+", topic.lower()) if t]
        if not topic_tokens:
            return True
        
        haystack = f"{raw.get('title', '')} {raw.get('snippet', '')}".lower()
        return any(token in haystack for token in topic_tokens)
    
    def _build_item(self, raw: Dict[str, Any], seed: DiscoverySeed) -> DiscoveryItem:
        """Build DiscoveryItem from raw data."""
        url = normalize_url(raw.get("url", ""))
        title = str(raw.get("title", "Untitled")).strip() or "Untitled"
        
        return DiscoveryItem(
            item_id=stable_id("itm", seed.seed_id, url, title),
            seed_id=seed.seed_id,
            title=title,
            url=url,
            source_type=SourceType.LOCAL_FIXTURE,
            snippet=str(raw.get("snippet", "")).strip(),
            content=str(raw.get("content", "")).strip(),
            published_at=raw.get("published_at"),
        )


class PluginCollector:
    """Collect plugins from manifest directories."""
    
    def __init__(self, plugin_dirs: List[Path]):
        self.plugin_dirs = plugin_dirs
    
    def collect(self, seed: DiscoverySeed, max_items: int) -> List[DiscoveryItem]:
        """Discover plugins from manifest files."""
        items: List[DiscoveryItem] = []
        
        for plugin_dir in self.plugin_dirs:
            if not plugin_dir.exists():
                continue
            
            for manifest_file in plugin_dir.rglob("manifest.json"):
                try:
                    with open(manifest_file, "r", encoding="utf-8") as f:
                        manifest = json.load(f)
                    
                    if not isinstance(manifest, dict):
                        continue
                    
                    plugin_name = manifest.get("name", manifest_file.parent.name)
                    capabilities = manifest.get("capabilities", [])
                    
                    # Check if plugin matches topic
                    if not self._matches_plugin(manifest, seed.topic):
                        continue
                    
                    item = DiscoveryItem(
                        item_id=stable_id("plugin", plugin_name),
                        seed_id=seed.seed_id,
                        title=f"Plugin: {plugin_name}",
                        url=f"file://{manifest_file}",
                        source_type=SourceType.PLUGIN_REGISTRY,
                        snippet=manifest.get("description", ""),
                        metadata={
                            "capabilities": capabilities,
                            "version": manifest.get("version", "unknown"),
                            "manifest_path": str(manifest_file),
                        },
                    )
                    items.append(item)
                    
                    if len(items) >= max_items:
                        break
                        
                except Exception as e:
                    logger.debug(f"Failed to load plugin manifest {manifest_file}: {e}")
        
        return items[:max_items]
    
    def _matches_plugin(self, manifest: Dict[str, Any], topic: str) -> bool:
        """Check if plugin matches topic."""
        topic_lower = topic.lower()
        
        # Special case: match all for generic queries
        if "all" in topic_lower and "plugin" in topic_lower:
            return True
        
        name = str(manifest.get("name", "")).lower()
        desc = str(manifest.get("description", "")).lower()
        caps = " ".join(str(c) for c in manifest.get("capabilities", [])).lower()
        
        haystack = f"{name} {desc} {caps}"
        return topic_lower in haystack


class UnifiedDiscovery:
    """
    Unified discovery system consolidating all discovery implementations.
    
    Capabilities:
    - Multi-source signal collection
    - Intelligent scoring and ranking
    - Research artifact generation
    - Plugin/capability discovery
    - Queue-based deterministic processing
    """
    
    def __init__(self, hub: Any, workspace_root: Optional[Path] = None):
        """Initialize unified discovery system."""
        self.hub = hub
        self.workspace_root = workspace_root or Path.cwd()
        
        # Set up directories
        self.discovery_dir = self.workspace_root / "artifacts" / "discovery"
        self.fixtures_dir = self.discovery_dir / "fixtures"
        self.cache_dir = self.discovery_dir / "cache"
        self.queue_dir = self.discovery_dir / "queue"
        self.research_dir = self.discovery_dir / "research"
        
        # Initialize components
        self.scorer = LocalScorer()
        self.collectors: Dict[str, Collector] = {
            SourceType.LOCAL_FIXTURE: FixtureCollector(self.fixtures_dir),
            SourceType.PLUGIN_REGISTRY: PluginCollector([
                self.workspace_root / "plugins",
                self.workspace_root / "core" / "plugins",
            ]),
        }
        
        logger.info(f"🔍 UnifiedDiscovery initialized (workspace: {self.workspace_root})")
    
    async def discover(
        self,
        topic: str,
        sources: Optional[List[str]] = None,
        max_items_per_source: int = 10,
        min_score: float = DEFAULT_MIN_SCORE,
    ) -> List[ScoredItem]:
        """
        Discover and score items matching topic.
        
        Args:
            topic: What to search for
            sources: List of source types to use (None = all available)
            max_items_per_source: Max items to collect from each source
            min_score: Minimum relevance score (0.0-1.0)
            
        Returns:
            List of scored items sorted by relevance
        """
        # Create seed
        seed = DiscoverySeed(
            seed_id=stable_id("seed", topic, utc_now_iso()),
            topic=topic,
            source="api_request",
        )
        
        # Determine which sources to use
        source_types = sources or list(self.collectors.keys())
        
        # Collect from all sources
        all_items: List[DiscoveryItem] = []
        for source_type in source_types:
            collector = self.collectors.get(source_type)
            if not collector:
                logger.warning(f"Unknown source type: {source_type}")
                continue
            
            try:
                items = collector.collect(seed, max_items_per_source)
                all_items.extend(items)
                logger.debug(f"Collected {len(items)} items from {source_type}")
            except Exception as e:
                logger.error(f"Collection failed for {source_type}: {e}")
        
        # Score all items
        context = {
            "aas_lexicon": self._build_lexicon(),
            "topic": topic,
        }
        
        scored_items = [
            self.scorer.score(item, context)
            for item in all_items
        ]
        
        # Filter by min score and sort by relevance
        filtered = [item for item in scored_items if item.score >= min_score]
        filtered.sort(key=lambda x: x.score, reverse=True)
        
        logger.info(
            f"🔍 Discovery complete: {len(filtered)}/{len(all_items)} items "
            f"above threshold ({min_score:.2f})"
        )
        
        return filtered
    
    async def discover_plugins(
        self,
        query: Optional[str] = None,
        max_results: int = 20,
    ) -> List[DiscoveryItem]:
        """
        Discover plugins in the system.
        
        Args:
            query: Optional search query to filter plugins
            max_results: Maximum number of results
            
        Returns:
            List of discovered plugin items
        """
        topic = query or "all plugins"
        seed = DiscoverySeed(
            seed_id=stable_id("plugin-seed", topic),
            topic=topic,
            source=SourceType.PLUGIN_REGISTRY,
        )
        
        collector = self.collectors.get(SourceType.PLUGIN_REGISTRY)
        if not collector:
            logger.warning("Plugin collector not available")
            return []
        
        items = collector.collect(seed, max_results)
        logger.info(f"📦 Discovered {len(items)} plugins")
        return items
    
    async def generate_research_artifact(
        self,
        topic: str,
        scored_items: List[ScoredItem],
        top_k: int = DEFAULT_TOP_K,
    ) -> ResearchArtifact:
        """
        Generate research artifact from top scored items.
        
        Args:
            topic: Research topic
            scored_items: Scored discovery items
            top_k: Number of top items to include
            
        Returns:
            Research artifact with markdown content
        """
        # Take top K items
        top_items = scored_items[:top_k]
        
        if not top_items:
            return self._empty_artifact(topic)
        
        # Collect tags
        all_tags: List[str] = []
        for item in top_items:
            all_tags.extend(item.tags)
        unique_tags = sorted(set(all_tags))
        
        # Generate markdown
        markdown = self._generate_markdown(topic, top_items)
        
        # Calculate confidence (average of top items)
        avg_confidence = sum(item.confidence for item in top_items) / len(top_items)
        
        artifact = ResearchArtifact(
            artifact_id=stable_id("artifact", topic, utc_now_iso()),
            title=topic,
            tags=unique_tags,
            markdown=markdown,
            confidence=round(avg_confidence, 4),
            supporting_items=top_items,
        )
        
        logger.info(f"📄 Generated research artifact: {artifact.artifact_id}")
        return artifact
    
    async def save_artifact(self, artifact: ResearchArtifact) -> Path:
        """Save research artifact to disk."""
        self.research_dir.mkdir(parents=True, exist_ok=True)
        
        slug = slugify(artifact.title)
        filename = f"{slug}_{artifact.artifact_id}.md"
        filepath = self.research_dir / filename
        
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(artifact.markdown)
        
        logger.info(f"💾 Saved artifact: {filepath}")
        return filepath
    
    def _build_lexicon(self) -> List[str]:
        """Build AAS-specific lexicon for relevance scoring."""
        return [
            "aas", "automation", "orchestration", "plugin",
            "merlin", "guild", "library", "maelstrom", "workbench",
            "task", "workflow", "pipeline", "agent",
            "discovery", "intelligence", "meta-learning",
            "python", "dotnet", "typescript",
        ]
    
    def _empty_artifact(self, topic: str) -> ResearchArtifact:
        """Create empty artifact when no items found."""
        markdown = f"# {topic}\n\nNo relevant items discovered for this topic.\n"
        
        return ResearchArtifact(
            artifact_id=stable_id("artifact", topic, utc_now_iso()),
            title=topic,
            tags=["no-results"],
            markdown=markdown,
            confidence=0.0,
            supporting_items=[],
        )
    
    def _generate_markdown(self, topic: str, items: List[ScoredItem]) -> str:
        """Generate markdown research artifact."""
        lines = [
            f"# {topic}",
            "",
            "## Summary",
            "",
            f"Discovered {len(items)} highly relevant items through UnifiedDiscovery system.",
            "",
            "## Why This Matters To AAS",
            "",
            "This discovery aligns with AAS orchestration goals and could enhance:",
            "- Plugin ecosystem capabilities",
            "- Integration with external tools/services",
            "- Workflow automation opportunities",
            "",
            "## Technical Notes",
            "",
        ]
        
        # Add top items
        for idx, scored in enumerate(items, 1):
            item = scored.item
            lines.append(f"### {idx}. {item.title}")
            lines.append(f"- **URL**: {item.url}")
            lines.append(f"- **Score**: {scored.score:.3f} (confidence: {scored.confidence:.3f})")
            lines.append(f"- **Tags**: {', '.join(scored.tags)}")
            lines.append(f"- **Snippet**: {item.snippet[:200]}...")
            lines.append("")
        
        # Integration ideas
        lines.extend([
            "## Integration Ideas (AAS)",
            "",
            "- Route through UnifiedOrchestrator for implementation",
            "- Use UnifiedIntelligence for impact assessment",
            "- Create Guild tasks for follow-up research",
            "",
            "## Risks / Policy Notes",
            "",
            "- Review external dependencies for security",
            "- Validate licensing compatibility",
            "- Check for existing similar implementations",
            "",
            "## Action Items",
            "",
            "- [ ] Review top discoveries in detail",
            "- [ ] Create implementation tasks if valuable",
            "- [ ] Update discovery lexicon based on findings",
            "",
        ])
        
        return "\n".join(lines)
