"""GitHub-specific repository scraping logic."""

import re
from typing import Optional, List, Dict, Any
from loguru import logger
from bs4 import BeautifulSoup


class GitHubScraper:
    """Scrapes GitHub repository metadata and code."""
    
    def __init__(self, zyte_client):
        """Initialize GitHub scraper.
        
        Args:
            zyte_client: Zyte API client
        """
        self.zyte = zyte_client
        self.github_base = "https://github.com"
        
    async def scrape_repo_metadata(self, owner: str, repo: str) -> Optional[Dict[str, Any]]:
        """Scrape repository metadata from GitHub.
        
        Args:
            owner: Repository owner
            repo: Repository name
            
        Returns:
            Dictionary of repo metadata or None on failure
        """
        url = f"{self.github_base}/{owner}/{repo}"
        html = await self.zyte.get_html(url)
        
        if not html:
            return None
            
        try:
            soup = BeautifulSoup(html, "html.parser")
            
            # Extract metadata
            metadata = {
                "owner": owner,
                "name": repo,
                "full_name": f"{owner}/{repo}",
                "url": url,
            }
            
            # Description
            desc_elem = soup.find("p", class_="f4")
            if desc_elem:
                metadata["description"] = desc_elem.text.strip()
                
            # Language
            lang_elem = soup.find("span", itemprop="programmingLanguage")
            if lang_elem:
                metadata["language"] = lang_elem.text.strip()
                
            # Topics
            topics = []
            topic_elems = soup.find_all("a", class_="topic-tag")
            for elem in topic_elems:
                topics.append(elem.text.strip())
            metadata["topics"] = topics
            
            # License
            license_elem = soup.find("a", href=re.compile("/blob/.*/LICENSE"))
            if license_elem:
                metadata["license"] = license_elem.text.strip()
                
            logger.debug(f"Scraped metadata for {owner}/{repo}")
            return metadata
            
        except Exception as e:
            logger.error(f"Failed to scrape {owner}/{repo}: {e}")
            return None
    
    async def scrape_dependencies(self, owner: str, repo: str) -> Dict[str, List[str]]:
        """Extract dependencies from package files.
        
        Args:
            owner: Repository owner
            repo: Repository name
            
        Returns:
            Dictionary mapping file type to dependencies
        """
        deps = {
            "python": [],
            "node": [],
            "other": []
        }
        
        # Python dependencies
        py_deps = await self._scrape_requirements(owner, repo)
        deps["python"].extend(py_deps)
        
        # Node.js dependencies
        node_deps = await self._scrape_package_json(owner, repo)
        deps["node"].extend(node_deps)
        
        return deps
    
    async def _scrape_requirements(self, owner: str, repo: str) -> List[str]:
        """Extract Python requirements from requirements.txt or setup.py."""
        try:
            # Try requirements.txt
            url = f"{self.github_base}/{owner}/{repo}/raw/main/requirements.txt"
            html = await self.zyte.get_html(url)
            
            if html:
                return [line.strip() for line in html.split("\n") if line.strip() and not line.startswith("#")]
                
        except Exception as e:
            logger.debug(f"Failed to scrape requirements: {e}")
            
        return []
    
    async def _scrape_package_json(self, owner: str, repo: str) -> List[str]:
        """Extract Node.js dependencies from package.json."""
        try:
            import json
            
            url = f"{self.github_base}/{owner}/{repo}/raw/main/package.json"
            html = await self.zyte.get_html(url)
            
            if html:
                data = json.loads(html)
                deps = list(data.get("dependencies", {}).keys())
                return deps
                
        except Exception as e:
            logger.debug(f"Failed to scrape package.json: {e}")
            
        return []


__all__ = ["GitHubScraper"]
