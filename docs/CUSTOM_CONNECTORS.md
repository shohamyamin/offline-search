# Adding Custom Connectors

This guide shows you how to create custom connectors for new data sources.

## Overview

A connector is responsible for:
1. Fetching documents from a data source
2. Converting them to a standardized `Document` format
3. Providing health checks

## Step 1: Create Connector File

Create a new file in `src/connectors/`, for example `src/connectors/custom_connector.py`:

```python
"""Custom connector for your data source."""

import logging
from typing import List, Dict, Any

from .base import BaseConnector, Document

logger = logging.getLogger(__name__)


class CustomConnector(BaseConnector):
    """
    Connector for your custom data source.
    """
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        
        # Extract configuration
        self.api_url = config.get('api_url', 'http://localhost')
        self.api_key = config.get('api_key')
        self.timeout = config.get('timeout', 30)
    
    def get_connector_name(self) -> str:
        """Return unique connector name."""
        return "custom"
    
    async def health_check(self) -> bool:
        """Check if data source is accessible."""
        if not self.enabled:
            return False
        
        try:
            # Implement your health check logic
            # Example: ping the API
            return True
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return False
    
    async def fetch_documents(self) -> List[Document]:
        """Fetch documents from the data source."""
        if not self.enabled:
            logger.info("Custom connector is disabled")
            return []
        
        documents = []
        
        try:
            logger.info("Fetching documents from custom source")
            
            # Implement your fetching logic
            # Example: call an API, read from database, etc.
            
            # Create Document objects
            doc = Document(
                id="unique_doc_id",
                title="Document Title",
                content="Document content goes here...",
                url="https://example.com/doc/1",
                source="custom",
                metadata={
                    'custom_field': 'value',
                    'connector': 'custom'
                }
            )
            documents.append(doc)
            
            logger.info(f"Fetched {len(documents)} documents")
            
        except Exception as e:
            logger.error(f"Error fetching documents: {e}")
        
        return documents
```

## Step 2: Register the Connector

Add your connector to `src/connectors/__init__.py`:

```python
from .custom_connector import CustomConnector

CONNECTOR_REGISTRY: Dict[str, Type[BaseConnector]] = {
    'kiwix': KiwixConnector,
    'filesystem': FileSystemConnector,
    'custom': CustomConnector,  # Add this line
}
```

## Step 3: Configure the Connector

Add configuration in `config.yaml`:

```yaml
connectors:
  custom:
    enabled: true
    api_url: "http://your-api.local"
    api_key: "your_api_key_here"
    timeout: 30
    # Add any custom configuration options
```

## Step 4: Test the Connector

1. Start the search engine:
```bash
python main.py serve
```

2. Check if the connector is registered:
```bash
curl http://localhost:8000/api/connectors
```

3. Trigger indexing:
```bash
curl -X POST http://localhost:8000/api/reindex
```

## Example: Confluence Connector

Here's a more complete example for connecting to Confluence:

```python
"""Confluence connector for Atlassian Confluence."""

import logging
from typing import List, Dict, Any
import httpx
from bs4 import BeautifulSoup

from .base import BaseConnector, Document

logger = logging.getLogger(__name__)


class ConfluenceConnector(BaseConnector):
    """Connector for Atlassian Confluence."""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.url = config.get('url', '').rstrip('/')
        self.username = config.get('username')
        self.password = config.get('password')
        self.spaces = config.get('spaces', [])
        self.timeout = config.get('timeout', 30)
    
    def get_connector_name(self) -> str:
        return "confluence"
    
    async def health_check(self) -> bool:
        if not self.enabled or not self.url:
            return False
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                auth = (self.username, self.password) if self.username else None
                response = await client.get(
                    f"{self.url}/rest/api/space",
                    auth=auth
                )
                return response.status_code == 200
        except Exception as e:
            logger.error(f"Confluence health check failed: {e}")
            return False
    
    async def _get_pages_from_space(self, space_key: str) -> List[Dict[str, Any]]:
        """Get all pages from a Confluence space."""
        pages = []
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                auth = (self.username, self.password) if self.username else None
                
                url = f"{self.url}/rest/api/content"
                params = {
                    'spaceKey': space_key,
                    'expand': 'body.storage,version',
                    'limit': 100
                }
                
                while url:
                    response = await client.get(url, params=params, auth=auth)
                    
                    if response.status_code == 200:
                        data = response.json()
                        pages.extend(data.get('results', []))
                        
                        # Handle pagination
                        links = data.get('_links', {})
                        if 'next' in links:
                            url = f"{self.url}{links['next']}"
                            params = None  # Params are in the next URL
                        else:
                            break
                    else:
                        logger.error(f"Error fetching pages: {response.status_code}")
                        break
        
        except Exception as e:
            logger.error(f"Error getting pages from space {space_key}: {e}")
        
        return pages
    
    async def fetch_documents(self) -> List[Document]:
        if not self.enabled:
            return []
        
        documents = []
        
        try:
            logger.info(f"Fetching documents from Confluence: {self.url}")
            
            for space_key in self.spaces:
                logger.info(f"Processing space: {space_key}")
                pages = await self._get_pages_from_space(space_key)
                
                for page in pages:
                    try:
                        # Extract content
                        title = page.get('title', 'Untitled')
                        page_id = page.get('id')
                        
                        # Parse HTML content
                        body = page.get('body', {}).get('storage', {}).get('value', '')
                        soup = BeautifulSoup(body, 'html.parser')
                        content = soup.get_text(separator=' ', strip=True)
                        
                        # Build URL
                        url = f"{self.url}/pages/viewpage.action?pageId={page_id}"
                        
                        # Create document
                        doc = Document(
                            id=f"confluence_{page_id}",
                            title=title,
                            content=content,
                            url=url,
                            source=f"confluence_{space_key}",
                            metadata={
                                'space': space_key,
                                'page_id': page_id,
                                'version': page.get('version', {}).get('number'),
                                'connector': 'confluence'
                            }
                        )
                        documents.append(doc)
                        
                    except Exception as e:
                        logger.error(f"Error processing page {page.get('id')}: {e}")
                        continue
                
                logger.info(f"Fetched {len(documents)} pages from {space_key}")
            
            logger.info(f"Total documents fetched: {len(documents)}")
            
        except Exception as e:
            logger.error(f"Error fetching from Confluence: {e}")
        
        return documents
```

## Best Practices

1. **Error Handling**: Always wrap API calls in try-except blocks
2. **Logging**: Use the logger to provide visibility into the connector's operation
3. **Pagination**: Handle paginated APIs properly
4. **Rate Limiting**: Implement rate limiting if needed
5. **Authentication**: Store credentials securely, never in code
6. **Content Cleaning**: Remove HTML, scripts, and other non-text content
7. **Metadata**: Store useful metadata for filtering and display

## Testing Your Connector

Create a test script:

```python
import asyncio
from src.connectors.custom_connector import CustomConnector

async def test():
    config = {
        'enabled': True,
        'api_url': 'http://localhost',
    }
    
    connector = CustomConnector(config)
    
    # Test health check
    healthy = await connector.health_check()
    print(f"Health check: {healthy}")
    
    # Test document fetching
    docs = await connector.fetch_documents()
    print(f"Fetched {len(docs)} documents")
    
    for doc in docs[:5]:
        print(f"- {doc.title}")

asyncio.run(test())
```

## Next Steps

- Implement pagination for large datasets
- Add filtering and incremental updates
- Implement caching for better performance
- Add support for attachments or binary content
- Implement delta indexing (only index changed documents)
