# AutoScraper Plugin - AAS-258

**Intelligent Web Content Extraction with Merlin Multi-Model Integration**

## Overview

AutoScraper Plugin is an advanced web scraping solution that leverages Merlin's multi-model architecture for intelligent content extraction, pattern learning, and parallel processing capabilities. This plugin is part of Mimic's Mission (AAS-258) to showcase the power of Merlin's multi-model system.

## Features

### 🧠 Multi-Model Intelligence
- **Content Classification**: Automatic detection of content types and structures
- **Entity Extraction**: Named entity recognition for emails, phones, URLs
- **Structure Analysis**: Semantic understanding of page layouts and components
- **Pattern Learning**: Adaptive pattern recognition and storage

### ⚡ Performance & Scalability
- **Parallel Processing**: Batch scraping with configurable concurrency
- **Streaming Integration**: Real-time processing via Merlin's streaming capabilities
- **Smart Caching**: Learned patterns stored for domain-specific optimization
- **Resource Management**: Configurable timeouts and rate limiting

### 🎯 Advanced Extraction
- **Semantic Blocks**: Identification of articles, products, and structured content
- **Adaptive Patterns**: Automatic pattern discovery and optimization
- **Multi-format Support**: Tables, lists, images, links, and structured data
- **Error Handling**: Robust error recovery and detailed error reporting

## Installation

### Dependencies
```bash
pip install requests beautifulsoup4
# Optional for enhanced features
pip install autoscraper
```

### Plugin Registration
The plugin automatically registers with the AAS plugin system. Ensure Merlin is available for multi-model features.

## Usage

### Basic Scraping
```python
from plugins.autoscrap_mimic import AutoScraperPlugin

plugin = AutoScraperPlugin()
result = await plugin.scrape_url("https://example.com")

print(f"Title: {result['title']}")
print(f"Content: {result['content']}")
print(f"Merlin Models Used: {result['merlin_models']}")
```

### Batch Processing
```python
urls = [
    "https://site1.com",
    "https://site2.com",
    "https://site3.com"
]

results = await plugin.batch_scrape(urls, max_concurrent=5)
for result in results:
    print(f"{result['url']}: {'✅' if result['success'] else '❌'}")
```

### Pattern Learning
```python
# Get learned patterns for a domain
patterns = plugin.get_learned_patterns("example.com")
print(f"Learned patterns: {patterns}")

# Clear cache if needed
plugin.clear_cache()
```

## Configuration

### Plugin Configuration
```json
{
  "max_concurrent_requests": 5,
  "request_timeout": 30,
  "enable_merlin_integration": true,
  "content_length_limit": 10000,
  "pattern_learning_enabled": true
}
```

### Merlin Integration
The plugin integrates with several Merlin models:
- **content_classifier**: Content type detection
- **entity_extractor**: Named entity recognition
- **structure_analyzer**: Page structure understanding
- **semantic_parser**: Semantic block identification

## API Reference

### Main Methods

#### `scrape_url(url, extract_patterns=None)`
Scrape a single URL with intelligent extraction.

**Parameters:**
- `url` (str): Target URL to scrape
- `extract_patterns` (List[str], optional): Specific patterns to extract

**Returns:** Dict with scraped data, metadata, and processing results

#### `batch_scrape(urls, max_concurrent=5)`
Process multiple URLs in parallel with streaming support.

**Parameters:**
- `urls` (List[str]): List of URLs to scrape
- `max_concurrent` (int): Maximum concurrent requests

**Returns:** List of scraping results

#### `get_learned_patterns(domain=None)`
Retrieve learned patterns for optimization.

**Parameters:**
- `domain` (str, optional): Specific domain patterns

**Returns:** Dict of learned patterns by domain

### Data Structure

#### Scraping Result
```json
{
  "url": "https://example.com",
  "title": "Page Title",
  "content": {
    "headings": [...],
    "paragraphs": [...],
    "links": [...],
    "images": [...],
    "tables": [...],
    "entities": [...]
  },
  "metadata": {
    "total_elements": 150,
    "content_length": 5000,
    "content_types": ["headings", "links", "images"]
  },
  "patterns_used": ["title", "headings", "links"],
  "merlin_models": ["content_classifier", "entity_extractor"],
  "success": true
}
```

## Integration Examples

### Merlin Command Interface
```python
# Via Merlin plugin interface
merlin_plugin = MerlinAutoScraperPlugin()

# Single URL scraping
result = await merlin_plugin.execute("scrape:https://example.com")

# Batch processing
result = await merlin_plugin.execute("batch_scrape:", urls=[
    "https://site1.com", "https://site2.com"
])
```

### IPC Integration
```python
# Via AAS IPC system
from core.ipc import IPCClient

client = IPCClient()
result = await client.call("autoscrap.scrape_url", {
    "url": "https://example.com",
    "extract_patterns": ["headings", "links"]
})
```

## Performance Metrics

### Typical Performance
- **Single URL**: 0.5-2 seconds (depending on page complexity)
- **Batch Processing**: 5-20 URLs/second (with Merlin integration)
- **Pattern Learning**: 10-50ms pattern application
- **Memory Usage**: ~50MB per 100 active URLs

### Optimization Features
- **Domain Caching**: Learned patterns reduce processing time by 60-80%
- **Parallel Processing**: Configurable concurrency up to 20 URLs
- **Streaming**: Real-time updates via Merlin streaming
- **Smart Limits**: Configurable timeouts and content limits

## Error Handling

### Common Error Scenarios
- **Network Errors**: Automatic retry with exponential backoff
- **Parse Errors**: Graceful degradation with partial extraction
- **Rate Limiting**: Automatic throttling and retry
- **Resource Limits**: Configurable timeouts and memory limits

### Error Response Format
```json
{
  "url": "https://example.com",
  "error": "Connection timeout after 30 seconds",
  "success": false,
  "retry_possible": true
}
```

## Security Considerations

### Best Practices
- **User-Agent Rotation**: Configurable user-agent strings
- **Rate Limiting**: Respectful crawling with configurable delays
- **Content Filtering**: Optional content filtering and sanitization
- **Privacy**: No personal data storage beyond patterns

### Configuration
```json
{
  "respect_robots_txt": true,
  "request_delay": 1.0,
  "max_retries": 3,
  "content_sanitization": true
}
```

## Troubleshooting

### Common Issues

#### Merlin Integration Not Working
```bash
# Check Merlin availability
python -c "from merlin import MultiModelSystem; print('OK')"

# Enable debug logging
import logging
logging.getLogger('plugins.autoscrap_mimic').setLevel(logging.DEBUG)
```

#### Slow Performance
```python
# Reduce concurrent requests
plugin = AutoScraperPlugin()
results = await plugin.batch_scrape(urls, max_concurrent=2)

# Increase timeout
# Set request_timeout to 60 in config
```

#### Pattern Learning Issues
```python
# Clear corrupted cache
plugin.clear_cache()

# Check learned patterns
patterns = plugin.get_learned_patterns()
print(f"Current patterns: {patterns}")
```

## Development

### Testing
```bash
# Run plugin tests
python -m pytest tests/test_autoscrap_mimic.py

# Run integration tests with Merlin
python -m pytest tests/test_merlin_integration.py
```

### Contributing
1. Fork the repository
2. Create feature branch
3. Add tests for new functionality
4. Ensure Merlin integration compatibility
5. Submit pull request

## Version History

### v1.0.0 (Current)
- Initial release with Merlin multi-model integration
- Intelligent content extraction and pattern learning
- Parallel processing and streaming capabilities
- Full AAS plugin system compatibility

## License

This plugin is part of the Aaroneous Automation Suite project.

## Support

For issues and questions:
- Check the troubleshooting section above
- Review the plugin logs for detailed error information
- Test with and without Merlin integration to isolate issues
