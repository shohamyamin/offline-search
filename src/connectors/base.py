"""Base connector interface for data sources."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Optional, Dict, Any
from datetime import datetime


@dataclass
class Document:
    """Represents a document from any data source."""
    
    id: str
    title: str
    content: str
    url: Optional[str] = None
    source: str = ""
    metadata: Dict[str, Any] = None
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}
        if self.timestamp is None:
            self.timestamp = datetime.now()


class BaseConnector(ABC):
    """
    Abstract base class for all data source connectors.
    
    All connectors must implement this interface to be compatible
    with the search engine.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize the connector with configuration.
        
        Args:
            config: Connector-specific configuration dictionary
        """
        self.config = config
        self.enabled = config.get('enabled', False)
    
    @abstractmethod
    async def fetch_documents(self) -> List[Document]:
        """
        Fetch documents from the data source for bulk indexing.
        
        This is used for connectors that require pre-indexing (e.g., filesystem).
        For live search connectors (e.g., Kiwix), this can return an empty list.
        
        Returns:
            List of Document objects
        """
        pass
    
    async def search_documents(self, query: str, limit: int = 20) -> List[Document]:
        """
        Perform a live search on the data source.
        
        This is optional. Connectors that support live search should override this.
        Connectors without live search will rely on fetch_documents + indexing.
        
        Args:
            query: Search query string
            limit: Maximum number of results
        
        Returns:
            List of Document objects in the source's ranking order
        """
        # Default implementation: not supported
        return []
    
    @abstractmethod
    def get_connector_name(self) -> str:
        """
        Get the unique name of this connector.
        
        Returns:
            Connector name as string
        """
        pass
    
    async def health_check(self) -> bool:
        """
        Check if the data source is accessible.
        
        Returns:
            True if healthy, False otherwise
        """
        try:
            return self.enabled
        except Exception:
            return False
    
    def get_config(self) -> Dict[str, Any]:
        """Get the connector configuration."""
        return self.config
    
    def is_enabled(self) -> bool:
        """Check if the connector is enabled."""
        return self.enabled
