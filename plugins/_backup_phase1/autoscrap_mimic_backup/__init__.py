"""
AutoScraper Plugin for AAS-258
Intelligent web content extraction with Merlin multi-model integration.

This plugin provides:
- Intelligent web scraping with pattern learning
- Multi-model analysis via Merlin integration
- Parallel processing capabilities
- Entity extraction and structured data
- Adaptive content recognition
"""

from .plugin import (
    AutoScraperPlugin,
    get_plugin,
    MerlinAutoScraperPlugin,
    get_merlin_plugin,
)

__version__ = "1.0.0"
__author__ = "Mimic's Mission - AAS-258"
__description__ = (
    "Intelligent web content extraction with Merlin multi-model integration"
)

__all__ = [
    "AutoScraperPlugin",
    "get_plugin",
    "MerlinAutoScraperPlugin",
    "get_merlin_plugin",
]
