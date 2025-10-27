"""FastAPI server for the offline search engine."""

import logging
from typing import List, Optional, Dict, Any
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query as QueryParam
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from ..indexer.search_engine import SearchEngine
from ..connectors import get_connector_class, list_available_connectors
from ..connectors.base import BaseConnector

logger = logging.getLogger(__name__)


class SearchRequest(BaseModel):
    """Search request model."""
    query: str = Field(..., description="Search query string", min_length=1)
    limit: int = Field(20, description="Maximum number of results", ge=1, le=100)
    fields: Optional[List[str]] = Field(None, description="Fields to search in")


class SearchResult(BaseModel):
    """Search result model."""
    id: str
    title: str
    content: str
    url: str
    source: str
    score: float
    metadata: str = ""


class SearchResponse(BaseModel):
    """Search response model."""
    query: str
    results: List[SearchResult]
    total: int
    took_ms: float


class StatusResponse(BaseModel):
    """Status response model."""
    status: str
    index_stats: Dict[str, Any]
    connectors: Dict[str, Dict[str, Any]]


class ReindexResponse(BaseModel):
    """Reindex response model."""
    status: str
    message: str
    documents_indexed: int
    sources: List[str]


class OfflineSearchAPI:
    """Offline Search Engine API."""
    
    def __init__(self, search_engine: SearchEngine, config: Dict[str, Any]):
        """
        Initialize the API.
        
        Args:
            search_engine: SearchEngine instance
            config: Configuration dictionary
        """
        self.search_engine = search_engine
        self.config = config
        self.connectors: Dict[str, BaseConnector] = {}
        
        # Initialize connectors
        self._initialize_connectors()
    
    def _initialize_connectors(self):
        """Initialize all configured connectors."""
        connector_configs = self.config.get('connectors', {})
        
        for connector_name, connector_config in connector_configs.items():
            if connector_config.get('enabled', False):
                try:
                    connector_class = get_connector_class(connector_name)
                    connector = connector_class(connector_config)
                    self.connectors[connector_name] = connector
                    logger.info(f"Initialized connector: {connector_name}")
                except Exception as e:
                    logger.error(f"Failed to initialize connector {connector_name}: {e}")
    
    async def perform_search(self, query: str, limit: int = 20, fields: Optional[List[str]] = None) -> SearchResponse:
        """Perform a live search query across all enabled connectors."""
        import time
        start_time = time.time()
        
        try:
            all_results = []
            
            # Search across all enabled connectors
            for name, connector in self.connectors.items():
                if connector.is_enabled():
                    try:
                        # Check if connector has search_documents method (live search)
                        if hasattr(connector, 'search_documents'):
                            logger.info(f"Live searching connector: {name}")
                            docs = await connector.search_documents(query, limit=limit)
                            
                            # Convert Document objects to result dicts
                            for rank, doc in enumerate(docs):
                                all_results.append({
                                    'id': doc.id,
                                    'title': doc.title,
                                    'content': doc.content[:500] + '...' if len(doc.content) > 500 else doc.content,
                                    'url': doc.url or '',
                                    'source': doc.source,
                                    'score': 1.0 / (rank + 1),  # Simple ranking score based on position
                                    'metadata': str(doc.metadata) if doc.metadata else '',
                                    'connector_rank': rank,
                                    'connector': name
                                })
                        else:
                            # Fallback: use search engine for connectors without live search
                            logger.info(f"Using indexed search for connector: {name}")
                            indexed_results = await self.search_engine.search(query, limit=limit, fields=fields)
                            all_results.extend(indexed_results)
                    except Exception as e:
                        logger.error(f"Error searching connector {name}: {e}")
                        continue
            
            # If multiple connectors, merge and re-rank results
            # Otherwise, preserve the order from the single connector
            if len([c for c in self.connectors.values() if c.is_enabled()]) > 1:
                # Simple merging: interleave results from different sources
                # You can implement more sophisticated scoring here
                all_results.sort(key=lambda x: (-x['score'], x.get('connector_rank', 999)))
            
            # Limit results
            all_results = all_results[:limit]
            
            took_ms = (time.time() - start_time) * 1000
            
            search_results = [
                SearchResult(
                    id=r['id'],
                    title=r['title'],
                    content=r['content'],
                    url=r['url'],
                    source=r['source'],
                    score=r['score'],
                    metadata=r.get('metadata', '')
                )
                for r in all_results
            ]
            
            return SearchResponse(
                query=query,
                results=search_results,
                total=len(search_results),
                took_ms=took_ms
            )
        except Exception as e:
            logger.error(f"Search error: {e}")
            raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")
    
    async def get_status(self) -> StatusResponse:
        """Get system status."""
        try:
            # Get index stats
            index_stats = self.search_engine.get_stats()
            
            # Get connector statuses
            connector_statuses = {}
            for name, connector in self.connectors.items():
                try:
                    health = await connector.health_check()
                    connector_statuses[name] = {
                        'enabled': connector.is_enabled(),
                        'healthy': health,
                        'config': {k: v for k, v in connector.get_config().items() if k not in ['token', 'password']}
                    }
                except Exception as e:
                    connector_statuses[name] = {
                        'enabled': connector.is_enabled(),
                        'healthy': False,
                        'error': str(e)
                    }
            
            return StatusResponse(
                status="ok",
                index_stats=index_stats,
                connectors=connector_statuses
            )
        except Exception as e:
            logger.error(f"Status check error: {e}")
            raise HTTPException(status_code=500, detail=f"Status check failed: {str(e)}")
    
    async def reindex(self, clear_existing: bool = False) -> ReindexResponse:
        """Reindex all documents from configured connectors."""
        try:
            logger.info("Starting reindex operation")
            
            all_documents = []
            sources = []
            
            # Fetch documents from all enabled connectors
            for name, connector in self.connectors.items():
                if connector.is_enabled():
                    logger.info(f"Fetching documents from {name}")
                    try:
                        docs = await connector.fetch_documents()
                        all_documents.extend(docs)
                        sources.append(name)
                        logger.info(f"Fetched {len(docs)} documents from {name}")
                    except Exception as e:
                        logger.error(f"Error fetching from {name}: {e}")
            
            # Index all documents
            if all_documents:
                await self.search_engine.index_documents(all_documents, clear_existing=clear_existing)
                
                return ReindexResponse(
                    status="success",
                    message=f"Successfully indexed {len(all_documents)} documents",
                    documents_indexed=len(all_documents),
                    sources=sources
                )
            else:
                return ReindexResponse(
                    status="warning",
                    message="No documents found to index",
                    documents_indexed=0,
                    sources=sources
                )
        
        except Exception as e:
            logger.error(f"Reindex error: {e}")
            raise HTTPException(status_code=500, detail=f"Reindex failed: {str(e)}")


def create_app(search_engine: SearchEngine, config: Dict[str, Any]) -> FastAPI:
    """
    Create and configure the FastAPI application.
    
    Args:
        search_engine: SearchEngine instance
        config: Configuration dictionary
    
    Returns:
        FastAPI application
    """
    
    # Create API instance
    api = OfflineSearchAPI(search_engine, config)
    
    # Lifespan context manager for startup/shutdown
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Startup
        logger.info("Starting Offline Search Engine API")
        
        # Auto-reindex on startup if configured
        if config.get('search_engine', {}).get('auto_reindex_on_startup', False):
            logger.info("Auto-reindex on startup is enabled")
            try:
                await api.reindex(clear_existing=False)
            except Exception as e:
                logger.error(f"Auto-reindex failed: {e}")
        
        yield
        
        # Shutdown
        logger.info("Shutting down Offline Search Engine API")
    
    # Create FastAPI app
    app = FastAPI(
        title="Offline Search Engine",
        description="A modular search engine for air-gapped environments",
        version="1.0.0",
        lifespan=lifespan,
        docs_url="/docs" if config.get('api', {}).get('enable_docs', True) else None,
        redoc_url="/redoc" if config.get('api', {}).get('enable_docs', True) else None
    )
    
    # Configure CORS
    cors_config = config.get('api', {}).get('cors', {})
    if cors_config.get('enabled', True):
        app.add_middleware(
            CORSMiddleware,
            allow_origins=cors_config.get('allow_origins', ['*']),
            allow_credentials=True,
            allow_methods=cors_config.get('allow_methods', ['GET', 'POST']),
            allow_headers=cors_config.get('allow_headers', ['*']),
        )
    
    # Routes
    @app.get("/")
    async def root():
        """Root endpoint."""
        return {
            "name": "Offline Search Engine",
            "version": "1.0.0",
            "status": "running"
        }
    
    @app.get("/api/search", response_model=SearchResponse)
    async def search(
        q: str = QueryParam(..., description="Search query"),
        limit: int = QueryParam(20, ge=1, le=100, description="Maximum results")
    ):
        """
        Search for documents.
        
        Compatible with Open WebUI's search interface.
        """
        return await api.perform_search(q, limit=limit)
    
    @app.get("/api/search/searxng")
    async def search_searxng_compatible(
        q: str = QueryParam(..., description="Search query"),
        format: str = QueryParam("json", description="Response format"),
        limit: int = QueryParam(10, ge=1, le=100, description="Maximum results")
    ):
        """
        SearXNG-compatible search endpoint for Open WebUI.
        """
        try:
            search_result = await api.perform_search(q, limit=limit)
            
            # Format results to match SearXNG response structure
            searxng_results = []
            for result in search_result.results:
                searxng_results.append({
                    "title": result.title,
                    "content": result.content,
                    "url": result.url,
                    "score": result.score,
                    "engine": result.source
                })
            
            return {
                "query": q,
                "number_of_results": len(searxng_results),
                "results": searxng_results,
                "answers": [],
                "corrections": [],
                "infoboxes": [],
                "suggestions": [],
                "unresponsive_engines": []
            }
        except Exception as e:
            logger.error(f"SearXNG-compatible search error: {e}")
            return {
                "query": q,
                "number_of_results": 0,
                "results": [],
                "answers": [],
                "corrections": [],
                "infoboxes": [],
                "suggestions": [],
                "unresponsive_engines": []
            }
    
    @app.post("/api/search", response_model=SearchResponse)
    async def search_post(request: SearchRequest):
        """Search for documents (POST method)."""
        return await api.perform_search(
            request.query,
            limit=request.limit,
            fields=request.fields
        )
    
    @app.get("/api/status", response_model=StatusResponse)
    async def status():
        """Get system status and statistics."""
        return await api.get_status()
    
    @app.post("/api/reindex", response_model=ReindexResponse)
    async def reindex(clear_existing: bool = QueryParam(False, description="Clear existing index")):
        """Reindex all documents from configured sources."""
        return await api.reindex(clear_existing=clear_existing)
    
    @app.get("/api/connectors")
    async def list_connectors():
        """List available and configured connectors."""
        return {
            "available": list_available_connectors(),
            "configured": list(api.connectors.keys())
        }
    
    @app.get("/health")
    async def health():
        """Health check endpoint."""
        return {"status": "healthy"}
    
    return app
