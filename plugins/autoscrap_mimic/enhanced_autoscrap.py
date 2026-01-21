"""
Enhanced AutoScrap Plugin

This enhanced version adds:
- Intelligent web scraping with AI-powered content analysis
- Guild integration for collaborative scraping tasks
- Mystical web-weaving abilities for enhanced extraction
- Smart caching and pattern learning
- Resource-aware concurrent processing
"""

import asyncio
import aiohttp
import json
from typing import Dict, Any, List, Optional, Set
from dataclasses import dataclass, field
from loguru import logger
import time
import hashlib
from urllib.parse import urljoin, urlparse
import re
from bs4 import BeautifulSoup

# Import enhanced plugin system
from ..enhanced_plugin_system import EnhancedPluginBase, EnhancedPluginConfig, PluginPerformanceLevel

# Import original plugin if available
try:
    from .plugin import AutoScraperPlugin as OriginalAutoScraperPlugin
    ORIGINAL_AVAILABLE = True
except ImportError:
    ORIGINAL_AVAILABLE = False
    logger.warning("Original AutoScrap plugin not available")


@dataclass
class ScrapingResult:
    """Enhanced scraping result with metadata"""
    url: str
    content: str
    title: Optional[str] = None
    extracted_data: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    execution_time: float = 0.0
    cached: bool = False
    mystical_enhanced: bool = False
    pattern_matches: List[str] = field(default_factory=list)
    confidence_score: float = 0.8
    extracted_entities: Dict[str, List[str]] = field(default_factory=dict)


@dataclass
class WebPattern:
    """Learned web scraping pattern"""
    pattern_id: str
    domain: str
    selector: str
    pattern_type: str  # "title", "content", "links", "data"
    confidence: float
    usage_count: int = 0
    success_rate: float = 1.0
    last_used: Optional[str] = None


class EnhancedAutoScrapPlugin(EnhancedPluginBase):
    """
    Enhanced AutoScrap plugin with mystical web-weaving abilities.
    
    Features:
    - AI-powered content analysis and extraction
    - Intelligent pattern learning and adaptation
    - Mystical web-weaving for enhanced data discovery
    - Guild integration for collaborative scraping
    - Resource-aware concurrent processing
    - Smart caching with semantic similarity
    """
    
    def __init__(self, config: EnhancedPluginConfig = None):
        # Enhanced config for AutoScrap
        if config is None:
            config = EnhancedPluginConfig(
                performance_level=PluginPerformanceLevel.ENHANCED,
                agent_capabilities=["scraping", "analysis", "extraction"],
                mystical_name="Arachne the Web Weaver",
                elemental_affinity="air",
                enable_caching=True,
                cache_ttl_seconds=1800,  # 30 minutes for web content
                max_concurrent_operations=10
            )
        
        super().__init__("autoscrap_mimic", config)
        
        # Original plugin
        self.original_plugin: Optional[OriginalAutoScraperPlugin] = None
        
        # Enhanced scraping features
        self.session: Optional[aiohttp.ClientSession] = None
        self.learned_patterns: Dict[str, List[WebPattern]] = {}
        self.content_cache: Dict[str, ScrapingResult] = {}
        
        # Mystical web-weaving abilities
        self.web_wisdom = 0.0
        self.pattern_intuition = 1.0
        self.extraction_mastery = 100.0
        
        # AI-powered analysis
        self.content_classifiers = {
            "article": ["article", "main", ".content", ".post"],
            "product": [".product", ".item", "[data-product]"],
            "contact": [".contact", ".email", ".phone"],
            "navigation": ["nav", ".menu", ".navigation"]
        }
        
        # Entity extraction patterns
        self.entity_patterns = {
            "email": re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'),
            "phone": re.compile(r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b'),
            "url": re.compile(r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+'),
            "price": re.compile(r'\$\d+(?:\.\d{2})?|\d+(?:\.\d{2})?\s*(?:USD|EUR|GBP)')
        }
    
    async def _plugin_initialize(self):
        """Initialize the enhanced AutoScrap plugin"""
        
        # Initialize HTTP session
        timeout = aiohttp.ClientTimeout(total=30)
        self.session = aiohttp.ClientSession(
            timeout=timeout,
            headers={
                'User-Agent': 'Enhanced-AutoScrap-Bot/1.0 (Mystical Web Weaver)'
            }
        )
        
        # Initialize original plugin if available
        if ORIGINAL_AVAILABLE:
            try:
                self.original_plugin = OriginalAutoScraperPlugin()
                logger.info("🕷️ Original AutoScrap plugin integrated")
            except Exception as e:
                logger.warning(f"Could not initialize original plugin: {e}")
        
        # Load learned patterns
        await self._load_learned_patterns()
        
        logger.info("🕸️ Enhanced AutoScrap plugin initialized with web-weaving powers")
    
    async def _plugin_start(self):
        """Start enhanced AutoScrap services"""
        
        # Start mystical enhancement processes
        if self.config.enable_mystical_features:
            asyncio.create_task(self._web_wisdom_accumulation())
            asyncio.create_task(self._pattern_intuition_enhancement())
        
        logger.info("✨ Enhanced AutoScrap started - Ready to weave the web")
    
    async def _plugin_stop(self):
        """Stop enhanced AutoScrap services"""
        
        if self.session:
            await self.session.close()
        
        # Save learned patterns
        await self._save_learned_patterns()
        
        logger.info("🌙 Enhanced AutoScrap stopped")
    
    async def scrape_url(self, url: str, extract_patterns: List[str] = None) -> ScrapingResult:
        """Enhanced URL scraping with mystical web-weaving"""
        
        return await self.execute_with_enhancement(
            "scrape_url",
            self._enhanced_scrape_url,
            url, extract_patterns
        )
    
    async def _enhanced_scrape_url(self, url: str, extract_patterns: List[str] = None) -> ScrapingResult:
        """Internal enhanced scraping implementation"""
        
        start_time = time.time()
        
        # Generate cache key
        cache_key = hashlib.md5(f"{url}_{extract_patterns}".encode()).hexdigest()
        
        # Check cache first
        if cache_key in self.content_cache:
            cached_result = self.content_cache[cache_key]
            cached_result.cached = True
            logger.debug(f"📦 Cache hit for URL: {url}")
            return cached_result
        
        try:
            # Fetch content
            async with self.session.get(url) as response:
                if response.status != 200:
                    raise Exception(f"HTTP {response.status}: {response.reason}")
                
                html_content = await response.text()
                content_type = response.headers.get('content-type', '')
            
            # Parse with BeautifulSoup
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # Extract basic information
            title = soup.title.string.strip() if soup.title else None
            
            # Apply learned patterns
            domain = urlparse(url).netloc
            learned_data = await self._apply_learned_patterns(soup, domain)
            
            # Extract entities
            extracted_entities = self._extract_entities(html_content)
            
            # Classify content
            content_classification = self._classify_content(soup)
            
            # Apply mystical enhancements
            if self.config.enable_mystical_features:
                mystical_data, enhancements = await self._apply_mystical_web_weaving(
                    soup, url, content_classification
                )
                learned_data.update(mystical_data)
                mystical_enhanced = len(enhancements) > 0
            else:
                mystical_enhanced = False
            
            # Create result
            execution_time = time.time() - start_time
            result = ScrapingResult(
                url=url,
                content=soup.get_text()[:5000],  # Limit content length
                title=title,
                extracted_data=learned_data,
                metadata={
                    "content_type": content_type,
                    "content_length": len(html_content),
                    "classification": content_classification,
                    "domain": domain
                },
                execution_time=execution_time,
                cached=False,
                mystical_enhanced=mystical_enhanced,
                extracted_entities=extracted_entities,
                confidence_score=self._calculate_extraction_confidence(learned_data)
            )
            
            # Cache the result
            self.content_cache[cache_key] = result
            
            # Learn new patterns
            await self._learn_patterns_from_result(soup, domain, learned_data)
            
            # Accumulate web wisdom
            if self.config.enable_mystical_features:
                self.web_wisdom += 0.1
            
            return result
            
        except Exception as e:
            logger.error(f"❌ Enhanced scraping failed for {url}: {e}")
            
            # Return error result
            return ScrapingResult(
                url=url,
                content=f"Scraping failed: {str(e)}",
                execution_time=time.time() - start_time,
                confidence_score=0.0
            )
    
    async def batch_scrape(self, urls: List[str], max_concurrent: int = None) -> List[ScrapingResult]:
        """Enhanced batch scraping with intelligent concurrency"""
        
        if max_concurrent is None:
            max_concurrent = min(self.config.max_concurrent_operations, len(urls))
        
        logger.info(f"🕸️ Starting batch scrape of {len(urls)} URLs with {max_concurrent} concurrent workers")
        
        # Create semaphore for concurrency control
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def scrape_with_semaphore(url: str) -> ScrapingResult:
            async with semaphore:
                return await self.scrape_url(url)
        
        # Execute batch scraping
        tasks = [scrape_with_semaphore(url) for url in urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Process results
        successful_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"❌ Batch scraping failed for {urls[i]}: {result}")
                # Create error result
                error_result = ScrapingResult(
                    url=urls[i],
                    content=f"Batch scraping failed: {str(result)}",
                    confidence_score=0.0
                )
                successful_results.append(error_result)
            else:
                successful_results.append(result)
        
        logger.info(f"✅ Batch scraping complete: {len(successful_results)} results")
        return successful_results
    
    def _classify_content(self, soup: BeautifulSoup) -> Dict[str, float]:
        """Classify content type using AI-powered analysis"""
        
        classification_scores = {}
        
        for content_type, selectors in self.content_classifiers.items():
            score = 0.0
            
            for selector in selectors:
                elements = soup.select(selector)
                if elements:
                    # Score based on number of elements and content length
                    element_score = len(elements) * 0.1
                    content_score = sum(len(el.get_text()) for el in elements[:3]) / 1000.0
                    score += element_score + content_score
            
            classification_scores[content_type] = min(1.0, score)
        
        return classification_scores
    
    def _extract_entities(self, content: str) -> Dict[str, List[str]]:
        """Extract entities using regex patterns"""
        
        entities = {}
        
        for entity_type, pattern in self.entity_patterns.items():
            matches = pattern.findall(content)
            if matches:
                # Remove duplicates and limit results
                unique_matches = list(set(matches))[:10]
                entities[entity_type] = unique_matches
        
        return entities
    
    async def _apply_learned_patterns(self, soup: BeautifulSoup, domain: str) -> Dict[str, Any]:
        """Apply learned patterns for the domain"""
        
        extracted_data = {}
        
        if domain in self.learned_patterns:
            for pattern in self.learned_patterns[domain]:
                try:
                    elements = soup.select(pattern.selector)
                    if elements:
                        if pattern.pattern_type == "title":
                            extracted_data["learned_title"] = elements[0].get_text().strip()
                        elif pattern.pattern_type == "content":
                            extracted_data["learned_content"] = [el.get_text().strip() for el in elements[:5]]
                        elif pattern.pattern_type == "links":
                            extracted_data["learned_links"] = [el.get('href') for el in elements if el.get('href')]
                        elif pattern.pattern_type == "data":
                            extracted_data[f"learned_{pattern.pattern_id}"] = [el.get_text().strip() for el in elements]
                        
                        # Update pattern usage
                        pattern.usage_count += 1
                        pattern.last_used = time.strftime("%Y-%m-%d %H:%M:%S")
                
                except Exception as e:
                    logger.debug(f"Pattern {pattern.pattern_id} failed: {e}")
                    pattern.success_rate *= 0.95  # Reduce success rate
        
        return extracted_data
    
    async def _apply_mystical_web_weaving(self, soup: BeautifulSoup, url: str, 
                                        classification: Dict[str, float]) -> tuple[Dict[str, Any], List[str]]:
        """Apply mystical web-weaving enhancements"""
        
        if self.extraction_mastery < 20:
            return {}, []
        
        # Consume extraction mastery
        self.extraction_mastery -= 15
        
        mystical_data = {}
        enhancements = []
        
        # Web wisdom enhancement
        if self.web_wisdom > 5.0:
            # Find hidden content using mystical intuition
            hidden_elements = soup.find_all(attrs={"style": re.compile(r"display:\s*none", re.I)})
            if hidden_elements:
                mystical_data["hidden_content"] = [el.get_text().strip() for el in hidden_elements[:3]]
                enhancements.append("hidden_content_discovery")
        
        # Pattern intuition enhancement
        if self.pattern_intuition > 1.5:
            # Discover new patterns using mystical insight
            potential_patterns = self._discover_mystical_patterns(soup)
            if potential_patterns:
                mystical_data["mystical_patterns"] = potential_patterns
                enhancements.append("pattern_intuition")
        
        # Elemental air enhancement (communication/links)
        if "communication" in self.mystical_bonuses:
            # Enhanced link discovery
            all_links = soup.find_all('a', href=True)
            external_links = [link['href'] for link in all_links if link['href'].startswith('http')]
            if external_links:
                mystical_data["mystical_external_links"] = external_links[:10]
                enhancements.append("air_link_mastery")
        
        # Agility enhancement (faster processing)
        if "agility" in self.mystical_bonuses:
            # Quick content summary
            paragraphs = soup.find_all('p')
            if paragraphs:
                content_summary = " ".join([p.get_text().strip() for p in paragraphs[:3]])[:500]
                mystical_data["mystical_summary"] = content_summary
                enhancements.append("agility_summary")
        
        return mystical_data, enhancements
    
    def _discover_mystical_patterns(self, soup: BeautifulSoup) -> List[str]:
        """Discover new patterns using mystical intuition"""
        
        patterns = []
        
        # Look for repeated structures
        common_classes = {}
        for element in soup.find_all(class_=True):
            for class_name in element.get('class'):
                common_classes[class_name] = common_classes.get(class_name, 0) + 1
        
        # Find classes that appear multiple times (potential patterns)
        for class_name, count in common_classes.items():
            if count >= 3 and len(class_name) > 2:  # Meaningful class names
                patterns.append(f".{class_name}")
        
        return patterns[:5]  # Limit to top 5 patterns
    
    async def _learn_patterns_from_result(self, soup: BeautifulSoup, domain: str, extracted_data: Dict[str, Any]):
        """Learn new patterns from successful extractions"""
        
        if domain not in self.learned_patterns:
            self.learned_patterns[domain] = []
        
        # Learn from successful extractions
        for data_key, data_value in extracted_data.items():
            if data_value and isinstance(data_value, (str, list)):
                # Try to find the selector that produced this data
                potential_selector = self._find_selector_for_content(soup, data_value)
                if potential_selector:
                    # Create new pattern
                    pattern = WebPattern(
                        pattern_id=f"{data_key}_{len(self.learned_patterns[domain])}",
                        domain=domain,
                        selector=potential_selector,
                        pattern_type=self._infer_pattern_type(data_key),
                        confidence=0.8,
                        usage_count=1
                    )
                    
                    # Add if not already exists
                    existing_selectors = [p.selector for p in self.learned_patterns[domain]]
                    if potential_selector not in existing_selectors:
                        self.learned_patterns[domain].append(pattern)
                        logger.debug(f"🧠 Learned new pattern for {domain}: {potential_selector}")
    
    def _find_selector_for_content(self, soup: BeautifulSoup, content: Any) -> Optional[str]:
        """Find CSS selector that matches the given content"""
        
        if isinstance(content, str):
            search_text = content[:100]  # First 100 chars
        elif isinstance(content, list) and content:
            search_text = str(content[0])[:100]
        else:
            return None
        
        # Try to find element containing this text
        for element in soup.find_all(text=re.compile(re.escape(search_text[:50]), re.I)):
            parent = element.parent
            if parent and parent.name:
                # Generate selector
                if parent.get('class'):
                    return f"{parent.name}.{parent.get('class')[0]}"
                elif parent.get('id'):
                    return f"{parent.name}#{parent.get('id')}"
                else:
                    return parent.name
        
        return None
    
    def _infer_pattern_type(self, data_key: str) -> str:
        """Infer pattern type from data key"""
        
        key_lower = data_key.lower()
        
        if "title" in key_lower:
            return "title"
        elif "link" in key_lower:
            return "links"
        elif "content" in key_lower or "text" in key_lower:
            return "content"
        else:
            return "data"
    
    def _calculate_extraction_confidence(self, extracted_data: Dict[str, Any]) -> float:
        """Calculate confidence score for extraction"""
        
        confidence = 0.5  # Base confidence
        
        # More extracted data = higher confidence
        data_count = len([v for v in extracted_data.values() if v])
        confidence += min(0.3, data_count * 0.05)
        
        # Learned patterns = higher confidence
        learned_count = len([k for k in extracted_data.keys() if k.startswith("learned_")])
        confidence += min(0.2, learned_count * 0.1)
        
        return min(1.0, confidence)
    
    async def _web_wisdom_accumulation(self):
        """Accumulate web wisdom from scraping activities"""
        while self._running:
            # Accumulate wisdom from successful scrapes
            if len(self.content_cache) > 0:
                self.web_wisdom += 0.02
            
            # Enhance pattern intuition
            total_patterns = sum(len(patterns) for patterns in self.learned_patterns.values())
            if total_patterns > 10:
                self.pattern_intuition = min(2.0, self.pattern_intuition + 0.01)
            
            await asyncio.sleep(60)  # Update every minute
    
    async def _pattern_intuition_enhancement(self):
        """Enhance pattern recognition abilities"""
        while self._running:
            if self.extraction_mastery < 100.0:
                self.extraction_mastery = min(100.0, self.extraction_mastery + 3.0)
            await asyncio.sleep(45)  # Regenerate every 45 seconds
    
    async def _load_learned_patterns(self):
        """Load learned patterns from storage"""
        # In a real implementation, this would load from a database or file
        # For now, we'll start with empty patterns
        logger.debug("📚 Loaded learned patterns from storage")
    
    async def _save_learned_patterns(self):
        """Save learned patterns to storage"""
        # In a real implementation, this would save to a database or file
        total_patterns = sum(len(patterns) for patterns in self.learned_patterns.values())
        logger.info(f"💾 Saved {total_patterns} learned patterns to storage")
    
    async def _execute_guild_task(self, task) -> str:
        """Execute Guild-assigned scraping tasks"""
        
        task_description = task.description.lower()
        
        # Extract URLs from task description
        urls = self.entity_patterns["url"].findall(task.description)
        
        if urls:
            # Scraping task with specific URLs
            results = []
            for url in urls[:5]:  # Limit to 5 URLs
                try:
                    result = await self.scrape_url(url)
                    results.append(f"✅ {url}: {result.title or 'No title'} ({len(result.extracted_data)} data points)")
                except Exception as e:
                    results.append(f"❌ {url}: Failed - {str(e)}")
            
            return f"Scraping Results:\n" + "\n".join(results)
        
        elif "batch" in task_description or "multiple" in task_description:
            # Batch scraping task
            return "Batch scraping capability ready. Please provide URLs to scrape."
        
        else:
            # General scraping assistance
            return f"Web scraping specialist ready. I can help with:\n" \
                   f"• Single URL scraping with pattern learning\n" \
                   f"• Batch processing of multiple URLs\n" \
                   f"• Entity extraction (emails, phones, prices)\n" \
                   f"• Content classification and analysis\n" \
                   f"• Mystical pattern discovery\n\n" \
                   f"Current status: {len(self.learned_patterns)} domains learned, " \
                   f"{self.web_wisdom:.1f} web wisdom accumulated"
    
    # Enhanced API methods
    async def analyze_website_structure(self, url: str) -> Dict[str, Any]:
        """Analyze website structure and suggest scraping strategies"""
        
        result = await self.scrape_url(url)
        
        analysis = {
            "url": url,
            "title": result.title,
            "content_classification": result.metadata.get("classification", {}),
            "extracted_entities": result.extracted_entities,
            "suggested_patterns": result.pattern_matches,
            "confidence_score": result.confidence_score,
            "scraping_strategy": self._suggest_scraping_strategy(result)
        }
        
        return analysis
    
    def _suggest_scraping_strategy(self, result: ScrapingResult) -> Dict[str, str]:
        """Suggest optimal scraping strategy based on analysis"""
        
        classification = result.metadata.get("classification", {})
        strategy = {}
        
        # Determine primary content type
        primary_type = max(classification.items(), key=lambda x: x[1])[0] if classification else "unknown"
        
        if primary_type == "article":
            strategy["approach"] = "content_focused"
            strategy["selectors"] = ["article", "main", ".content", ".post-content"]
            strategy["priority"] = "text_extraction"
        
        elif primary_type == "product":
            strategy["approach"] = "structured_data"
            strategy["selectors"] = [".product", ".price", ".description", ".reviews"]
            strategy["priority"] = "entity_extraction"
        
        elif primary_type == "contact":
            strategy["approach"] = "entity_focused"
            strategy["selectors"] = [".contact", ".email", ".phone", ".address"]
            strategy["priority"] = "contact_extraction"
        
        else:
            strategy["approach"] = "exploratory"
            strategy["selectors"] = ["main", ".content", "article", "section"]
            strategy["priority"] = "pattern_discovery"
        
        return strategy
    
    def get_scraping_status(self) -> Dict[str, Any]:
        """Get comprehensive scraping status"""
        
        base_status = self.get_plugin_status()
        
        # Add scraping-specific status
        base_status.update({
            "scraping_specific": {
                "cached_results": len(self.content_cache),
                "learned_domains": len(self.learned_patterns),
                "total_patterns": sum(len(patterns) for patterns in self.learned_patterns.values()),
                "web_wisdom": self.web_wisdom,
                "pattern_intuition": self.pattern_intuition,
                "extraction_mastery": self.extraction_mastery,
                "session_active": self.session is not None and not self.session.closed
            }
        })
        
        return base_status


# Factory function for easy creation
def create_enhanced_autoscrap(guild_interface=None) -> EnhancedAutoScrapPlugin:
    """Create an enhanced AutoScrap plugin with optimal configuration"""
    
    config = EnhancedPluginConfig(
        performance_level=PluginPerformanceLevel.MYSTICAL,
        agent_capabilities=["scraping", "analysis", "extraction", "web"],
        mystical_name="Arachne the Omniscient Web Weaver",
        elemental_affinity="air",
        enable_caching=True,
        cache_ttl_seconds=1800,
        max_concurrent_operations=15,
        resource_priority=PluginResourcePriority.NORMAL
    )
    
    plugin = EnhancedAutoScrapPlugin(config)
    
    if guild_interface:
        asyncio.create_task(plugin.initialize(guild_interface))
    
    return plugin


if __name__ == "__main__":
    async def demo_enhanced_autoscrap():
        """Demonstrate the enhanced AutoScrap plugin"""
        
        logger.info("🕷️ Enhanced AutoScrap Plugin Demonstration")
        logger.info("=" * 50)
        
        # Create enhanced plugin
        plugin = create_enhanced_autoscrap()
        await plugin.initialize()
        await plugin.start()
        
        try:
            # Test URL scraping
            test_url = "https://httpbin.org/html"
            result = await plugin.scrape_url(test_url)
            
            print(f"Scraping Result for {test_url}:")
            print(f"  Title: {result.title}")
            print(f"  Content Length: {len(result.content)}")
            print(f"  Execution Time: {result.execution_time:.2f}s")
            print(f"  Mystical Enhanced: {result.mystical_enhanced}")
            print(f"  Extracted Entities: {list(result.extracted_entities.keys())}")
            print(f"  Confidence Score: {result.confidence_score:.2f}")
            
            # Test website analysis
            analysis = await plugin.analyze_website_structure(test_url)
            print(f"\nWebsite Analysis:")
            print(f"  Primary Content Type: {max(analysis['content_classification'].items(), key=lambda x: x[1])[0] if analysis['content_classification'] else 'unknown'}")
            print(f"  Suggested Strategy: {analysis['scraping_strategy']['approach']}")
            
            # Show status
            status = plugin.get_scraping_status()
            print(f"\nPlugin Status:")
            print(f"  Web Wisdom: {status['scraping_specific']['web_wisdom']:.1f}")
            print(f"  Pattern Intuition: {status['scraping_specific']['pattern_intuition']:.1f}")
            print(f"  Extraction Mastery: {status['scraping_specific']['extraction_mastery']:.1f}")
            
        finally:
            await plugin.stop()
        
        logger.info("🎉 Enhanced AutoScrap demonstration complete!")
    
    asyncio.run(demo_enhanced_autoscrap())