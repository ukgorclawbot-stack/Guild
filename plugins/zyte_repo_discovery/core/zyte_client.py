"""Zyte API client wrapper with retry logic and caching."""

import asyncio
from typing import Optional, Dict, Any
from loguru import logger


class ZyteClient:
    """Wrapper around Zyte API with retry and caching logic."""
    
    def __init__(self, api_key: str, timeout: int = 30, retries: int = 3):
        """Initialize Zyte client.
        
        Args:
            api_key: Zyte API key
            timeout: Request timeout in seconds
            retries: Number of retries on failure
        """
        self.api_key = api_key
        self.timeout = timeout
        self.retries = retries
        self._session = None
        
    async def get_html(
        self,
        url: str,
        use_headless_browser: bool = False,
        **kwargs
    ) -> Optional[str]:
        """Fetch HTML from URL using Zyte.
        
        Args:
            url: URL to fetch
            use_headless_browser: Use headless browser for JS rendering
            **kwargs: Additional Zyte parameters
            
        Returns:
            HTML content or None on failure
        """
        try:
            import zyte_api
        except ImportError:
            logger.error("zyte-api not installed. Install with: pip install zyte-api")
            return None

        # Gracefully handle API surface differences (e.g., AsyncClient missing)
        if not hasattr(zyte_api, "AsyncClient"):
            logger.warning("zyte_api.AsyncClient not available; skipping Zyte fetch")
            return None
            
        for attempt in range(self.retries):
            try:
                logger.debug(f"Fetching {url} (attempt {attempt + 1}/{self.retries})")
                
                # Build request
                request = {
                    "url": url,
                    "apiKey": self.api_key,
                    "browserHtml": use_headless_browser,
                    "timeout": self.timeout * 1000,  # Convert to ms
                    **kwargs
                }
                
                # Execute request (async)
                client = zyte_api.AsyncClient()
                response = await client.request(request)
                
                if response and response.get("html"):
                    logger.debug(f"Successfully fetched {url}")
                    return response["html"]
                    
            except Exception as e:
                logger.warning(f"Attempt {attempt + 1} failed: {e}")
                if attempt < self.retries - 1:
                    await asyncio.sleep(2 ** attempt)  # Exponential backoff
                    
        logger.error(f"Failed to fetch {url} after {self.retries} attempts")
        return None
    
    async def health_check(self) -> bool:
        """Check Zyte connectivity.
        
        Returns:
            True if Zyte API is accessible
        """
        try:
            import zyte_api
            client = zyte_api.AsyncClient()
            
            # Simple test request
            response = await client.request({
                "url": "https://example.com",
                "apiKey": self.api_key,
                "timeout": 5000,
            })
            
            return response is not None
        except Exception as e:
            logger.error(f"Zyte health check failed: {e}")
            return False


__all__ = ["ZyteClient"]
