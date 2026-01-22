"""
Web Intelligence Wrapper

Wraps existing plugins with web intelligence capabilities using Mimic's scraping.
"""

import asyncio
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from loguru import logger

from .integration_utils import WebSource, IntelligenceLevel, PerformanceMetrics


@dataclass
class IntelligentSource:
    """Configuration for an intelligent data source"""
    url: str
    extraction_patterns: List[Dict[str, Any]]
    update_frequency: str
    quality_threshold: float
    priority: int
    merlin_models: List[str]
    last_update: Optional[datetime] = None
    update_count: int = 0
    success_rate: float = 1.0


@dataclass
class WebIntelligenceConfig:
    """Configuration for web intelligence enhancement"""
    intelligence_level: IntelligenceLevel
    merlin_models: List[str]
    update_frequency: str
    quality_threshold: float
    pattern_learning_enabled: bool
    cache_ttl_hours: int


class WebIntelligenceWrapper:
    """Enhances plugins with intelligent web scraping capabilities"""
    
    def __init__(
        self,
        base_plugin: Any,
        mimic_scraper: Any,
        intelligence_config: WebIntelligenceConfig,
        enhancement_id: str
    ):
        self.base_plugin = base_plugin
        self.mimic_scraper = mimic_scraper
        self.intelligence_config = intelligence_config
        self.enhancement_id = enhancement_id
        
        # State
        self.intelligent_sources: Dict[str, IntelligentSource] = {}
        self.data_cache: Dict[str, Any] = {}
        self.performance_metrics: Optional[PerformanceMetrics] = None
        self.merlin_models: Dict[str, Any] = {}
        
        # Background tasks
        self._update_tasks: Dict[str, asyncio.Task] = {}
        self._running = False
        
        logger.info(f"🕸️ Created WebIntelligenceWrapper: {enhancement_id}")
    
    async def add_intelligent_source(
        self,
        url: str,
        extraction_patterns: List[Dict[str, Any]],
        update_frequency: str,
        quality_threshold: float,
        priority: int,
        merlin_models: List[str]
    ):
        """Add an intelligent data source"""
        source = IntelligentSource(
            url=url,
            extraction_patterns=extraction_patterns,
            update_frequency=update_frequency,
            quality_threshold=quality_threshold,
            priority=priority,
            merlin_models=merlin_models
        )
        
        self.intelligent_sources[url] = source
        
        # Start background update task if running
        if self._running:
            await self._start_source_updates(url, source)
        
        logger.info(f"📡 Added intelligent source: {url}")
    
    async def enable_merlin_integration(self, merlin_models: List[str]):
        """Enable Merlin multi-model integration"""
        logger.info(f"🧠 Enabling Merlin models: {merlin_models}")
        
        for model_name in merlin_models:
            self.merlin_models[model_name] = {
                "enabled": True,
                "config": {},
                "stats": {
                    "calls": 0,
                    "errors": 0,
                    "avg_time": 0.0
                }
            }
    
    async def configure_merlin_model(
        self,
        model_name: str,
        config: Dict[str, Any]
    ):
        """Configure a specific Merlin model"""
        if model_name in self.merlin_models:
            self.merlin_models[model_name]["config"] = config
            logger.info(f"⚙️ Configured Merlin model: {model_name}")
    
    async def start(self):
        """Start the web intelligence wrapper"""
        self._running = True
        
        # Start update tasks for all sources
        for url, source in self.intelligent_sources.items():
            await self._start_source_updates(url, source)
        
        logger.info(f"🚀 Started WebIntelligenceWrapper: {self.enhancement_id}")
    
    async def stop(self):
        """Stop the web intelligence wrapper"""
        self._running = False
        
        # Cancel all update tasks
        for task in self._update_tasks.values():
            task.cancel()
        
        await asyncio.gather(*self._update_tasks.values(), return_exceptions=True)
        self._update_tasks.clear()
        
        logger.info(f"⏹️ Stopped WebIntelligenceWrapper: {self.enhancement_id}")
    
    async def _start_source_updates(self, url: str, source: IntelligentSource):
        """Start background updates for a source"""
        # Parse update frequency
        interval_seconds = self._parse_update_frequency(source.update_frequency)
        
        async def update_loop():
            while self._running:
                try:
                    await self._update_source_data(url, source)
                    await asyncio.sleep(interval_seconds)
                except asyncio.CancelledError:
                    break
                except Exception as e:
                    logger.error(f"❌ Source update error for {url}: {e}")
                    await asyncio.sleep(60)  # Wait 1 minute before retry
        
        task = asyncio.create_task(update_loop())
        self._update_tasks[url] = task
    
    async def _update_source_data(self, url: str, source: IntelligentSource):
        """Update data from a source"""
        try:
            # Use mimic scraper with extraction patterns
            data = await self.mimic_scraper.scrape_with_patterns(
                url=url,
                patterns=source.extraction_patterns,
                quality_threshold=source.quality_threshold
            )
            
            # Apply Merlin enhancements
            if source.merlin_models:
                data = await self._apply_merlin_enhancements(data, source.merlin_models)
            
            # Cache the data
            self.data_cache[url] = {
                "data": data,
                "timestamp": datetime.now(),
                "source": url
            }
            
            # Update source stats
            source.last_update = datetime.now()
            source.update_count += 1
            source.success_rate = (source.success_rate * (source.update_count - 1) + 1.0) / source.update_count
            
            logger.debug(f"✅ Updated data from {url}")
            
        except Exception as e:
            logger.warning(f"⚠️ Failed to update {url}: {e}")
            source.success_rate = (source.success_rate * source.update_count) / (source.update_count + 1)
    
    async def _apply_merlin_enhancements(
        self,
        data: Dict[str, Any],
        model_names: List[str]
    ) -> Dict[str, Any]:
        """Apply Merlin model enhancements to data"""
        enhanced_data = data.copy()
        
        for model_name in model_names:
            if model_name not in self.merlin_models:
                continue
            
            model_info = self.merlin_models[model_name]
            if not model_info["enabled"]:
                continue
            
            try:
                # Apply model-specific enhancement
                if model_name == "content_classifier":
                    enhanced_data["classifications"] = await self._classify_content(data)
                elif model_name == "entity_extractor":
                    enhanced_data["entities"] = await self._extract_entities(data)
                elif model_name == "structure_analyzer":
                    enhanced_data["structure"] = await self._analyze_structure(data)
                elif model_name == "semantic_parser":
                    enhanced_data["semantics"] = await self._parse_semantics(data)
                
                # Update stats
                model_info["stats"]["calls"] += 1
                
            except Exception as e:
                logger.warning(f"⚠️ Merlin model {model_name} failed: {e}")
                model_info["stats"]["errors"] += 1
        
        return enhanced_data
    
    async def _classify_content(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Classify content using Merlin"""
        # Placeholder - would integrate with actual Merlin
        return {"category": "unknown", "confidence": 0.5}
    
    async def _extract_entities(self, data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Extract entities using Merlin"""
        # Placeholder - would integrate with actual Merlin
        return []
    
    async def _analyze_structure(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze structure using Merlin"""
        # Placeholder - would integrate with actual Merlin
        return {"type": "unknown", "depth": 0}
    
    async def _parse_semantics(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Parse semantics using Merlin"""
        # Placeholder - would integrate with actual Merlin
        return {"relationships": []}
    
    def _parse_update_frequency(self, frequency: str) -> int:
        """Parse update frequency string to seconds"""
        frequency = frequency.lower()
        
        if "hour" in frequency:
            hours = int(''.join(filter(str.isdigit, frequency)) or "1")
            return hours * 3600
        elif "minute" in frequency:
            minutes = int(''.join(filter(str.isdigit, frequency)) or "15")
            return minutes * 60
        elif "daily" in frequency:
            return 86400
        elif "adaptive" in frequency:
            return 3600  # Default to hourly for adaptive
        else:
            return 3600  # Default to hourly
    
    def get_cached_data(self, url: Optional[str] = None) -> Dict[str, Any]:
        """Get cached data from sources"""
        if url:
            return self.data_cache.get(url, {})
        return self.data_cache
    
    def get_performance_stats(self) -> Dict[str, Any]:
        """Get performance statistics"""
        total_sources = len(self.intelligent_sources)
        active_sources = len(self._update_tasks)
        
        # Calculate average success rate
        avg_success_rate = sum(
            source.success_rate
            for source in self.intelligent_sources.values()
        ) / total_sources if total_sources > 0 else 0.0
        
        return {
            "enhancement_id": self.enhancement_id,
            "total_sources": total_sources,
            "active_sources": active_sources,
            "avg_success_rate": avg_success_rate,
            "cache_size": len(self.data_cache),
            "merlin_models": {
                name: info["stats"]
                for name, info in self.merlin_models.items()
            },
            "source_stats": {
                url: {
                    "updates": source.update_count,
                    "success_rate": source.success_rate,
                    "last_update": source.last_update.isoformat() if source.last_update else None
                }
                for url, source in self.intelligent_sources.items()
            }
        }
