"""
Zyte API Integration for Repository Discovery

This module provides a wrapper around the Zyte API for intelligent GitHub repository
discovery with advanced filtering and analysis capabilities.
"""

from typing import Dict, List, Any, Optional
import asyncio
import aiohttp
import time
from dataclasses import dataclass
from loguru import logger


@dataclass
class ZyteSearchCriteria:
    """Search criteria for Zyte repository discovery"""
    language: Optional[str] = None
    topics: List[str] = None
    min_stars: int = 0
    max_age_days: Optional[int] = None
    license_types: List[str] = None
    has_issues: Optional[bool] = None
    has_wiki: Optional[bool] = None
    has_pages: Optional[bool] = None
    fork: Optional[bool] = None
    archived: Optional[bool] = None
    
    def __post_init__(self):
        if self.topics is None:
            self.topics = []
        if self.license_types is None:
            self.license_types = []


class ZyteRepositoryClient:
    """Revolutionary repository discovery using Zyte API"""
    
    def __init__(self, 
                 api_key: Optional[str] = None,
                 timeout: int = 30,
                 max_retries: int = 3,
                 rate_limit_delay: float = 1.0):
        self.api_key = api_key
        self.timeout = timeout
        self.max_retries = max_retries
        self.rate_limit_delay = rate_limit_delay
        self.session: Optional[aiohttp.ClientSession] = None
        
        # Performance tracking
        self.requests_made = 0
        self.successful_requests = 0
        self.failed_requests = 0
        self.total_repositories_discovered = 0
        
        # Rate limiting
        self.last_request_time = 0.0
        
        logger.info(f"🔍 Zyte Repository Client initialized (timeout: {timeout}s, retries: {max_retries})")
    
    async def __aenter__(self):
        """Async context manager entry"""
        await self._ensure_session()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        await self._close_session()
    
    async def _ensure_session(self):
        """Ensure HTTP session is available"""
        if self.session is None or self.session.closed:
            timeout = aiohttp.ClientTimeout(total=self.timeout)
            headers = {
                "User-Agent": "AAS-MetaLearning-PluginDiscovery/1.0",
                "Accept": "application/vnd.github.v3+json"
            }
            
            if self.api_key:
                headers["Authorization"] = f"token {self.api_key}"
            
            self.session = aiohttp.ClientSession(
                timeout=timeout,
                headers=headers
            )
    
    async def _close_session(self):
        """Close HTTP session"""
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None
    
    async def discover_repositories(self,
                                  language: Optional[str] = None,
                                  topics: List[str] = None,
                                  min_stars: int = 0,
                                  max_age_days: Optional[int] = None,
                                  license_types: List[str] = None,
                                  limit: int = 100) -> List[Dict[str, Any]]:
        """Discover repositories using GitHub Search API via Zyte"""
        
        await self._ensure_session()
        
        # Build search query
        query_parts = []
        
        if language:
            query_parts.append(f"language:{language}")
        
        if topics:
            for topic in topics:
                query_parts.append(f"topic:{topic}")
        
        if min_stars > 0:
            query_parts.append(f"stars:>={min_stars}")
        
        if max_age_days:
            from datetime import datetime, timedelta
            cutoff_date = datetime.now() - timedelta(days=max_age_days)
            query_parts.append(f"pushed:>={cutoff_date.strftime('%Y-%m-%d')}")
        
        if license_types:
            license_query = " OR ".join(f"license:{license}" for license in license_types)
            query_parts.append(f"({license_query})")
        
        # Add quality filters
        query_parts.extend([
            "archived:false",  # Exclude archived repositories
            "fork:false",      # Exclude forks by default
            "is:public"        # Only public repositories
        ])
        
        search_query = " ".join(query_parts)
        logger.info(f"🔍 Searching repositories with query: {search_query}")
        
        repositories = []
        page = 1
        per_page = min(100, limit)  # GitHub API limit is 100 per page
        
        try:
            while len(repositories) < limit:
                # Rate limiting
                await self._apply_rate_limit()
                
                # Make request
                url = "https://api.github.com/search/repositories"
                params = {
                    "q": search_query,
                    "sort": "stars",
                    "order": "desc",
                    "page": page,
                    "per_page": per_page
                }
                
                response_data = await self._make_request("GET", url, params=params)
                
                if not response_data or "items" not in response_data:
                    logger.warning("⚠️ No items found in search response")
                    break
                
                page_repositories = response_data["items"]
                repositories.extend(page_repositories)
                
                # Check if we have more pages
                if len(page_repositories) < per_page:
                    break
                
                page += 1
                
                # GitHub API limits search results to 1000 items
                if page > 10:  # 10 pages * 100 per page = 1000 max
                    break
            
            # Limit to requested amount
            repositories = repositories[:limit]
            
            self.total_repositories_discovered += len(repositories)
            logger.info(f"📊 Discovered {len(repositories)} repositories")
            
            return repositories
            
        except Exception as e:
            logger.error(f"❌ Repository discovery failed: {e}")
            self.failed_requests += 1
            raise
    
    async def get_repository_details(self, full_name: str) -> Dict[str, Any]:
        """Get detailed information about a specific repository"""
        
        await self._ensure_session()
        
        try:
            await self._apply_rate_limit()
            
            url = f"https://api.github.com/repos/{full_name}"
            response_data = await self._make_request("GET", url)
            
            if response_data:
                logger.debug(f"📋 Retrieved details for {full_name}")
                return response_data
            else:
                logger.warning(f"⚠️ No details found for {full_name}")
                return {}
                
        except Exception as e:
            logger.error(f"❌ Failed to get repository details for {full_name}: {e}")
            raise
    
    async def get_repository_contents(self, full_name: str, path: str = "") -> List[Dict[str, Any]]:
        """Get repository contents for analysis"""
        
        await self._ensure_session()
        
        try:
            await self._apply_rate_limit()
            
            url = f"https://api.github.com/repos/{full_name}/contents/{path}"
            response_data = await self._make_request("GET", url)
            
            if isinstance(response_data, list):
                logger.debug(f"📁 Retrieved {len(response_data)} items from {full_name}/{path}")
                return response_data
            elif isinstance(response_data, dict):
                return [response_data]
            else:
                return []
                
        except Exception as e:
            logger.warning(f"⚠️ Failed to get repository contents for {full_name}/{path}: {e}")
            return []
    
    async def _make_request(self, method: str, url: str, **kwargs) -> Optional[Dict[str, Any]]:
        """Make HTTP request with retry logic"""
        
        self.requests_made += 1
        
        for attempt in range(self.max_retries + 1):
            try:
                async with self.session.request(method, url, **kwargs) as response:
                    if response.status == 200:
                        self.successful_requests += 1
                        return await response.json()
                    elif response.status == 403:
                        # Rate limit exceeded
                        reset_time = response.headers.get("X-RateLimit-Reset")
                        if reset_time:
                            wait_time = int(reset_time) - int(time.time()) + 1
                            logger.warning(f"⏳ Rate limit exceeded, waiting {wait_time}s")
                            await asyncio.sleep(wait_time)
                            continue
                    elif response.status == 404:
                        logger.debug(f"🔍 Resource not found: {url}")
                        return None
                    else:
                        logger.warning(f"⚠️ HTTP {response.status} for {url}")
                        
                        if attempt < self.max_retries:
                            wait_time = 2 ** attempt  # Exponential backoff
                            logger.debug(f"🔄 Retrying in {wait_time}s (attempt {attempt + 1}/{self.max_retries})")
                            await asyncio.sleep(wait_time)
                        else:
                            self.failed_requests += 1
                            return None
                            
            except asyncio.TimeoutError:
                logger.warning(f"⏰ Request timeout for {url}")
                if attempt < self.max_retries:
                    await asyncio.sleep(2 ** attempt)
                else:
                    self.failed_requests += 1
                    return None
                    
            except Exception as e:
                logger.error(f"❌ Request failed for {url}: {e}")
                if attempt < self.max_retries:
                    await asyncio.sleep(2 ** attempt)
                else:
                    self.failed_requests += 1
                    return None
        
        return None
    
    async def _apply_rate_limit(self):
        """Apply rate limiting between requests"""
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        
        if time_since_last < self.rate_limit_delay:
            wait_time = self.rate_limit_delay - time_since_last
            await asyncio.sleep(wait_time)
        
        self.last_request_time = time.time()
    
    def get_stats(self) -> Dict[str, Any]:
        """Get client performance statistics"""
        
        success_rate = (
            self.successful_requests / self.requests_made 
            if self.requests_made > 0 else 0
        )
        
        return {
            "requests_made": self.requests_made,
            "successful_requests": self.successful_requests,
            "failed_requests": self.failed_requests,
            "success_rate": success_rate,
            "total_repositories_discovered": self.total_repositories_discovered,
            "configuration": {
                "timeout": self.timeout,
                "max_retries": self.max_retries,
                "rate_limit_delay": self.rate_limit_delay,
                "has_api_key": bool(self.api_key)
            }
        }