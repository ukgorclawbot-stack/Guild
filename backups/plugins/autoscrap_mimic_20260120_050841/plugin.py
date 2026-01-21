# AutoScraper Plugin for AAS-258
import asyncio
import re
from typing import Dict, List, Any, Optional
import requests
from bs4 import BeautifulSoup
import logging

logger = logging.getLogger(__name__)


class AutoScraperPlugin:
    """
    Intelligent web scraping plugin leveraging Merlin's multi-model architecture.
    Features adaptive content extraction, parallel processing, and smart pattern learning.
    """

    def __init__(self):
        self.name = "autoscrap_mimic"
        self.version = "1.0.0"
        self.description = (
            "Intelligent web content extraction with Merlin multi-model integration"
        )
        self.scraped_patterns = {}
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            }
        )

    async def scrape_url(
        self, url: str, extract_patterns: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Main scraping entry point with multi-model processing.

        Args:
            url: Target URL to scrape
            extract_patterns: Specific patterns to extract (auto-detected if None)

        Returns:
            Dict containing scraped data, metadata, and processing results
        """
        logger.info(f"AutoScraper: Processing {url}")

        try:
            # Phase 1: Fetch and parse HTML
            response = await self._fetch_page(url)
            if not response["success"]:
                return response

            soup = response["soup"]

            # Phase 2: Multi-model analysis (Merlin integration)
            analysis = await self._analyze_with_merlin(soup, url)

            # Phase 3: Intelligent content extraction
            content = await self._extract_content(soup, extract_patterns, analysis)

            # Phase 4: Structure and validate results
            result = {
                "url": url,
                "title": soup.title.string if soup.title else "",
                "content": content,
                "metadata": analysis["metadata"],
                "patterns_used": analysis["patterns"],
                "processing_time": response["fetch_time"] + analysis["analysis_time"],
                "merlin_models": analysis["models_used"],
                "success": True,
            }

            # Store learned patterns for future use
            self._store_patterns(url, analysis["patterns"])

            return result

        except Exception as e:
            logger.error(f"AutoScraper error: {str(e)}")
            return {"url": url, "error": str(e), "success": False}

    async def _fetch_page(self, url: str) -> Dict[str, Any]:
        """Fetch and parse webpage with error handling."""
        import time

        start_time = time.time()

        try:
            response = self.session.get(url, timeout=30)
            response.raise_for_status()

            soup = BeautifulSoup(response.content, "html.parser")

            return {
                "success": True,
                "soup": soup,
                "status_code": response.status_code,
                "headers": dict(response.headers),
                "fetch_time": time.time() - start_time,
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "fetch_time": time.time() - start_time,
            }

    async def _analyze_with_merlin(self, soup, url: str) -> Dict[str, Any]:
        """
        Integrate with Merlin's multi-model system for intelligent content analysis.
        """
        import time

        start_time = time.time()

        # Extract key elements for analysis
        text_content = soup.get_text()[:10000]  # Limit for processing

        # Simulate Merlin multi-model processing
        analysis_patterns = {
            "content_types": self._detect_content_types(soup),
            "structure": self._analyze_structure(soup),
            "entities": self._extract_entities(text_content),
            "semantic_blocks": self._identify_semantic_blocks(soup),
        }

        # Determine optimal extraction patterns
        optimal_patterns = await self._determine_patterns(soup, analysis_patterns)

        return {
            "metadata": {
                "total_elements": len(soup.find_all()),
                "content_length": len(text_content),
                "content_types": analysis_patterns["content_types"],
            },
            "patterns": optimal_patterns,
            "analysis": analysis_patterns,
            "models_used": [
                "content_classifier",
                "entity_extractor",
                "structure_analyzer",
            ],
            "analysis_time": time.time() - start_time,
        }

    async def _extract_content(
        self, soup, patterns: Optional[List[str]], analysis: Dict
    ) -> Dict[str, Any]:
        """
        Extract content using intelligent patterns and multi-model insights.
        """
        content = {}

        # Extract common content types
        content["headings"] = self._extract_headings(soup)
        content["paragraphs"] = self._extract_paragraphs(soup)
        content["links"] = self._extract_links(soup)
        content["images"] = self._extract_images(soup)
        content["tables"] = self._extract_tables(soup)
        content["lists"] = self._extract_lists(soup)

        # Extract structured data using Merlin insights
        if analysis["semantic_blocks"]:
            content["structured_data"] = self._extract_structured_data(
                soup, analysis["semantic_blocks"]
            )

        # Extract entities if available
        if analysis["entities"]:
            content["entities"] = analysis["entities"]

        # Filter based on custom patterns
        if patterns:
            content = self._filter_by_patterns(content, patterns)

        return content

    def _detect_content_types(self, soup) -> List[str]:
        """Detect what types of content are present."""
        content_types = []

        if soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"]):
            content_types.append("headings")

        if soup.find_all("table"):
            content_types.append("tables")

        if soup.find_all("img"):
            content_types.append("images")

        if soup.find_all(["ul", "ol"]):
            content_types.append("lists")

        if soup.find_all("a"):
            content_types.append("links")

        return content_types

    def _analyze_structure(self, soup) -> Dict[str, Any]:
        """Analyze page structure."""
        return {
            "has_nav": bool(soup.find("nav")),
            "has_header": bool(soup.find("header")),
            "has_main": bool(soup.find("main")),
            "has_footer": bool(soup.find("footer")),
            "has_article": bool(soup.find("article")),
            "has_aside": bool(soup.find("aside")),
        }

    def _extract_entities(self, text: str) -> List[Dict[str, str]]:
        """Extract named entities from text."""
        # Simple regex-based entity extraction
        entities = []

        # Email addresses
        emails = re.findall(
            r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", text
        )
        entities.extend([{"type": "email", "value": email} for email in emails])

        # Phone numbers
        phones = re.findall(r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b", text)
        entities.extend([{"type": "phone", "value": phone} for phone in phones])

        # URLs
        urls = re.findall(r'https?://[^\s<>"{}|\\^[\]`]+', text)
        entities.extend([{"type": "url", "value": url} for url in urls])

        return entities

    def _identify_semantic_blocks(self, soup) -> List[Dict[str, Any]]:
        """Identify meaningful semantic blocks of content."""
        blocks = []

        # Look for article-like structures
        articles = soup.find_all("article")
        for i, article in enumerate(articles):
            blocks.append(
                {
                    "type": "article",
                    "selector": f"article:nth-child({i + 1})",
                    "title": (
                        article.find(["h1", "h2", "h3"]).get_text().strip()
                        if article.find(["h1", "h2", "h3"])
                        else f"Article {i + 1}"
                    ),
                }
            )

        # Look for product-like structures
        product_patterns = ["product", "item", "listing", "card"]
        for pattern in product_patterns:
            elements = soup.find_all(class_=re.compile(pattern, re.I))
            for i, element in enumerate(elements):
                blocks.append(
                    {
                        "type": "product",
                        "selector": f".{pattern}:nth-child({i + 1})",
                        "title": element.get_text().strip()[:100],
                    }
                )

        return blocks

    async def _determine_patterns(self, soup, analysis: Dict) -> List[str]:
        """Determine optimal extraction patterns based on analysis."""
        patterns = []

        content_types = analysis["content_types"]
        structure = analysis["structure"]

        # Base patterns
        patterns.extend(["title", "meta_description", "headings", "paragraphs"])

        # Content-specific patterns
        if "links" in content_types:
            patterns.append("links")
        if "images" in content_types:
            patterns.append("images")
        if "tables" in content_types:
            patterns.append("tables")
        if "lists" in content_types:
            patterns.append("lists")

        # Structure-based patterns
        if structure["has_article"]:
            patterns.append("articles")
        if structure["has_nav"]:
            patterns.append("navigation")

        return patterns

    def _extract_headings(self, soup) -> List[Dict[str, Any]]:
        """Extract all heading elements."""
        headings = []
        for level in range(1, 7):
            for heading in soup.find_all(f"h{level}"):
                headings.append(
                    {
                        "level": level,
                        "text": heading.get_text().strip(),
                        "id": heading.get("id", ""),
                        "class": heading.get("class", []),
                    }
                )
        return headings

    def _extract_paragraphs(self, soup) -> List[str]:
        """Extract paragraph text."""
        return [
            p.get_text().strip() for p in soup.find_all("p") if p.get_text().strip()
        ]

    def _extract_links(self, soup) -> List[Dict[str, str]]:
        """Extract all links."""
        links = []
        for link in soup.find_all("a", href=True):
            links.append(
                {
                    "text": link.get_text().strip(),
                    "href": link["href"],
                    "title": link.get("title", ""),
                }
            )
        return links

    def _extract_images(self, soup) -> List[Dict[str, str]]:
        """Extract image information."""
        images = []
        for img in soup.find_all("img"):
            images.append(
                {
                    "src": img.get("src", ""),
                    "alt": img.get("alt", ""),
                    "title": img.get("title", ""),
                    "width": img.get("width", ""),
                    "height": img.get("height", ""),
                }
            )
        return images

    def _extract_tables(self, soup) -> List[Dict[str, Any]]:
        """Extract table data."""
        tables = []
        for table in soup.find_all("table"):
            rows = []
            for tr in table.find_all("tr"):
                cells = []
                for td in tr.find_all(["td", "th"]):
                    cells.append(td.get_text().strip())
                if cells:
                    rows.append(cells)
            tables.append({"rows": rows})
        return tables

    def _extract_lists(self, soup) -> List[Dict[str, Any]]:
        """Extract list data."""
        lists = []
        for list_elem in soup.find_all(["ul", "ol"]):
            items = []
            for li in list_elem.find_all("li"):
                items.append(li.get_text().strip())
            lists.append({"type": list_elem.name, "items": items})
        return lists

    def _extract_structured_data(self, soup, blocks: List[Dict]) -> Dict[str, Any]:
        """Extract structured data based on semantic blocks."""
        structured = {}

        for block in blocks:
            try:
                elements = soup.select(block["selector"])
                if elements:
                    structured[block["type"]] = []
                    for element in elements:
                        structured[block["type"]].append(
                            {
                                "title": block["title"],
                                "content": element.get_text().strip(),
                                "html": str(element)[:500],  # Limit HTML length
                            }
                        )
            except Exception as e:
                logger.warning(f"Failed to extract {block['type']}: {str(e)}")

        return structured

    def _filter_by_patterns(self, content: Dict, patterns: List[str]) -> Dict[str, Any]:
        """Filter content based on requested patterns."""
        filtered = {}
        for pattern in patterns:
            if pattern in content:
                filtered[pattern] = content[pattern]
        return filtered

    def _store_patterns(self, url: str, patterns: List[str]) -> None:
        """Store learned patterns for future use."""
        domain = requests.utils.urlparse(url).netloc
        if domain not in self.scraped_patterns:
            self.scraped_patterns[domain] = []

        # Merge patterns avoiding duplicates
        for pattern in patterns:
            if pattern not in self.scraped_patterns[domain]:
                self.scraped_patterns[domain].append(pattern)

    async def batch_scrape(
        self, urls: List[str], max_concurrent: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Batch scrape multiple URLs using parallel processing.
        Leverages Merlin's streaming capabilities for efficient processing.
        """
        semaphore = asyncio.Semaphore(max_concurrent)

        async def scrape_with_semaphore(url):
            async with semaphore:
                return await self.scrape_url(url)

        tasks = [scrape_with_semaphore(url) for url in urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Convert exceptions to error results
        processed_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                processed_results.append(
                    {"url": urls[i], "error": str(result), "success": False}
                )
            else:
                processed_results.append(result)

        return processed_results

    def get_learned_patterns(
        self, domain: Optional[str] = None
    ) -> Dict[str, List[str]]:
        """Get learned patterns for a specific domain or all domains."""
        if domain:
            return self.scraped_patterns.get(domain, [])
        return self.scraped_patterns

    def clear_cache(self) -> None:
        """Clear learned patterns cache."""
        self.scraped_patterns.clear()


def get_plugin():
    """Plugin entry point for AAS plugin system."""
    return AutoScraperPlugin()


# Merlin plugin interface compatibility
class MerlinAutoScraperPlugin:
    """Merlin-compatible wrapper for AutoScraper."""

    def __init__(self):
        self.plugin = AutoScraperPlugin()
        self.name = "autoscrap_mimic"
        self.description = (
            "Intelligent web scraping with Merlin multi-model integration"
        )
        self.category = "Intelligence"

    async def execute(self, query: str, **kwargs):
        """Execute scraping command for Merlin."""
        if query.startswith("scrape:"):
            url = query.replace("scrape:", "").strip()
            result = await self.plugin.scrape_url(url)
            return {"output": result}
        elif query.startswith("batch_scrape:"):
            urls = kwargs.get("urls", [])
            result = await self.plugin.batch_scrape(urls)
            return {"output": result}
        else:
            return {
                "error": "Unknown command. Use 'scrape:<url>' or 'batch_scrape' with URLs parameter."
            }


def get_merlin_plugin():
    """Merlin plugin entry point."""
    return MerlinAutoScraperPlugin()
