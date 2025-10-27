"""Kiwix server connector for offline Wikipedia and other content."""

import logging
from typing import List, Optional, Dict, Any
import httpx
from bs4 import BeautifulSoup

from .base import BaseConnector, Document

logger = logging.getLogger(__name__)


class KiwixConnector(BaseConnector):
    """
    Connector for Kiwix server - provides access to offline Wikipedia
    and other ZIM file content.
    
    This connector uses live search, forwarding queries to Kiwix's search API
    and returning results in Kiwix's ranking order.
    """
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.url = config.get('url', 'http://localhost:8080')
        self.token = config.get('token')
        self.timeout = config.get('timeout', 30)
        self.max_documents = config.get('max_documents', 10000)
        self.libraries = config.get('libraries', [])
        
        # Remove trailing slash from URL
        self.url = self.url.rstrip('/')
    
    def get_connector_name(self) -> str:
        return "kiwix"
    
    async def fetch_documents(self) -> List[Document]:
        """
        Kiwix uses live search, so bulk indexing is not needed.
        Returns empty list to indicate no bulk indexing.
        """
        logger.info("Kiwix connector uses live search, skipping bulk fetch")
        return []
    
    async def health_check(self) -> bool:
        """Check if Kiwix server is accessible."""
        if not self.enabled:
            return False
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                headers = self._get_headers()
                # Just check if the base URL is accessible
                response = await client.get(self.url, headers=headers)
                return response.status_code == 200
        except Exception as e:
            logger.error(f"Kiwix health check failed: {e}")
            return False
    
    def _get_headers(self) -> Dict[str, str]:
        """Get HTTP headers including authentication if configured."""
        headers = {
            "User-Agent": "OfflineSearchEngine/1.0"
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers
    
    async def _get_available_libraries(self) -> List[Dict[str, Any]]:
        """Get list of available content libraries from Kiwix."""
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                headers = self._get_headers()
                response = await client.get(f"{self.url}/catalog/v2/entries", headers=headers)
                
                if response.status_code == 200:
                    data = response.json()
                    return data if isinstance(data, list) else []
                else:
                    logger.warning(f"Failed to get Kiwix libraries: {response.status_code}")
                    return []
        except Exception as e:
            logger.error(f"Error fetching Kiwix libraries: {e}")
            return []
    
    async def search_documents(self, query: str, limit: int = 20) -> List[Document]:
        """
        Perform a live search on Kiwix and return results in Kiwix's order.
        
        Args:
            query: Search query string
            limit: Maximum number of results to return
        
        Returns:
            List of Document objects in Kiwix's ranking order
        """
        if not self.enabled:
            logger.info("Kiwix connector is disabled")
            return []

        documents = []
        try:
            logger.info(f"Searching Kiwix for query: {query}")
            
            # Use Kiwix search endpoint (no library needed - will search all available content)
            search_url = f"{self.url}/search?pattern={query}"
            
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                headers = self._get_headers()
                response = await client.get(search_url, headers=headers, follow_redirects=True)
                
                if response.status_code == 200:
                    soup = BeautifulSoup(response.content, 'html.parser')
                    
                    # Find all article links in search results
                    result_items = soup.find_all('a', href=True)
                    count = 0
                    
                    for link in result_items:
                        href = link.get('href', '')
                        title = link.get_text(strip=True)
                        
                        # Filter out non-content links
                        if href and title and not href.startswith('#') and \
                           not any(x in href.lower() for x in ['static/', 'skin/', 'search?']):
                            
                            # Fetch article content for snippet
                            content = await self._fetch_article_snippet(href)
                            
                            doc = Document(
                                id=f"kiwix_{href}",
                                title=title,
                                content=content,
                                url=f"{self.url}{href}" if href.startswith('/') else href,
                                source="kiwix",
                                metadata={
                                    'connector': 'kiwix',
                                    'kiwix_rank': count
                                }
                            )
                            documents.append(doc)
                            count += 1
                            
                            if count >= limit:
                                break
                    
                    logger.info(f"Found {len(documents)} results from Kiwix")
                else:
                    logger.warning(f"Kiwix search returned status {response.status_code}")
            
            return documents
            
        except Exception as e:
            logger.error(f"Error searching Kiwix: {e}")
            return []
    
    async def _fetch_article_snippet(self, article_path: str, max_length: int = 500) -> str:
        """
        Fetch a snippet of article content.
        
        Args:
            article_path: Path to the article
            max_length: Maximum snippet length
        
        Returns:
            Article content snippet
        """
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                headers = self._get_headers()
                
                # Construct full URL
                if article_path.startswith('http'):
                    url = article_path
                elif article_path.startswith('/'):
                    url = f"{self.url}{article_path}"
                else:
                    url = f"{self.url}/{article_path}"
                
                response = await client.get(url, headers=headers, follow_redirects=True, timeout=5)
                
                if response.status_code == 200:
                    soup = BeautifulSoup(response.content, 'html.parser')
                    
                    # Remove script and style elements
                    for script in soup(["script", "style", "nav", "header", "footer"]):
                        script.decompose()
                    
                    # Try to get main content
                    main_content = None
                    for selector in ['article', 'main', 'div[id="content"]', 'div[class*="content"]']:
                        if selector.startswith('div'):
                            main_content = soup.find('div', id='content') or soup.find('div', class_=lambda x: x and 'content' in x)
                        else:
                            main_content = soup.find(selector)
                        if main_content:
                            break
                    
                    # Get text content
                    if main_content:
                        content = main_content.get_text(separator=' ', strip=True)
                    else:
                        content = soup.get_text(separator=' ', strip=True)
                    
                    # Clean up excessive whitespace
                    content = ' '.join(content.split())
                    
                    # Return snippet
                    if len(content) > max_length:
                        return content[:max_length] + '...'
                    return content
                
        except Exception as e:
            logger.debug(f"Could not fetch snippet for {article_path}: {e}")
        
        return ""
