"""Search engine core using Whoosh for fast indexing and querying."""

import logging
import os
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime

from whoosh import index
from whoosh.fields import Schema, TEXT, ID, DATETIME, KEYWORD
from whoosh.qparser import MultifieldParser
from whoosh.writing import AsyncWriter

from ..connectors.base import Document

logger = logging.getLogger(__name__)


class SearchEngine:
    """
    Core search engine using Whoosh for indexing and querying documents.
    """
    
    def __init__(self, index_path: str):
        """
        Initialize the search engine.
        
        Args:
            index_path: Path to store the search index
        """
        self.index_path = Path(index_path)
        self.index_path.mkdir(parents=True, exist_ok=True)
        
        # Define schema
        self.schema = Schema(
            doc_id=ID(stored=True, unique=True),
            title=TEXT(stored=True, field_boost=100.0),  # Much higher boost for title matches
            content=TEXT(stored=True),
            url=TEXT(stored=True),
            source=KEYWORD(stored=True, commas=True),
            metadata=TEXT(stored=True),
            timestamp=DATETIME(stored=True)
        )
        
        # Initialize or open index
        self.index = self._get_or_create_index()
    
    def _get_or_create_index(self):
        """Get existing index or create a new one."""
        if index.exists_in(str(self.index_path)):
            logger.info(f"Opening existing index at {self.index_path}")
            return index.open_dir(str(self.index_path))
        else:
            logger.info(f"Creating new index at {self.index_path}")
            return index.create_in(str(self.index_path), self.schema)
    
    async def index_documents(self, documents: List[Document], clear_existing: bool = False):
        """
        Index a list of documents.
        
        Args:
            documents: List of Document objects to index
            clear_existing: If True, clear existing index before indexing
        """
        if clear_existing:
            logger.info("Clearing existing index")
            # Recreate index
            self.index = index.create_in(str(self.index_path), self.schema)
        
        if not documents:
            logger.warning("No documents to index")
            return
        
        logger.info(f"Indexing {len(documents)} documents")
        
        try:
            writer = AsyncWriter(self.index)
            
            for i, doc in enumerate(documents):
                try:
                    # Convert metadata to string for storage
                    metadata_str = str(doc.metadata) if doc.metadata else ""
                    
                    writer.add_document(
                        doc_id=doc.id,
                        title=doc.title,
                        content=doc.content,
                        url=doc.url or "",
                        source=doc.source,
                        metadata=metadata_str,
                        timestamp=doc.timestamp
                    )
                    
                    if (i + 1) % 100 == 0:
                        logger.info(f"Indexed {i + 1}/{len(documents)} documents")
                
                except Exception as e:
                    logger.error(f"Error indexing document {doc.id}: {e}")
                    continue
            
            logger.info("Committing index changes...")
            writer.commit()
            logger.info(f"Successfully indexed {len(documents)} documents")
            
        except Exception as e:
            logger.error(f"Error during indexing: {e}")
            raise
    
    async def search(
        self,
        query: str,
        limit: int = 20,
        fields: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Search the index for documents matching the query.
        
        Args:
            query: Search query string
            limit: Maximum number of results to return
            fields: Fields to search in (default: title, content)
        
        Returns:
            List of search results as dictionaries
        """
        if not query or not query.strip():
            logger.warning("Empty query provided")
            return []
        
        if fields is None:
            fields = ['title', 'content']
        
        try:
            with self.index.searcher() as searcher:
                # Create multi-field parser
                parser = MultifieldParser(fields, schema=self.schema)
                
                # Parse query
                parsed_query = parser.parse(query)
                
                logger.info(f"Searching for: {query}")
                
                # Execute search with more results to allow for re-ranking
                results = searcher.search(parsed_query, limit=limit * 3)
                
                # Convert results to list of dicts
                search_results = []
                query_lower = query.lower()
                
                for hit in results:
                    title_lower = hit['title'].lower()
                    
                    # Boost score for exact or close title matches
                    score = hit.score
                    if query_lower == title_lower:
                        # Exact match - huge boost
                        score *= 10.0
                    elif title_lower.startswith(query_lower):
                        # Starts with query - big boost
                        score *= 5.0
                    elif query_lower in title_lower:
                        # Contains query - medium boost
                        score *= 2.0
                    
                    result = {
                        'id': hit['doc_id'],
                        'title': hit['title'],
                        'content': hit['content'][:500] + '...' if len(hit['content']) > 500 else hit['content'],
                        'url': hit['url'],
                        'source': hit['source'],
                        'score': score,
                        'metadata': hit.get('metadata', ''),
                    }
                    search_results.append(result)
                
                # Re-sort by adjusted score
                search_results.sort(key=lambda x: x['score'], reverse=True)
                
                # Return only the requested limit
                search_results = search_results[:limit]
                
                logger.info(f"Found {len(search_results)} results")
                return search_results
        
        except Exception as e:
            logger.error(f"Search error: {e}")
            return []
    
    def get_stats(self) -> Dict[str, Any]:
        """Get statistics about the search index."""
        try:
            with self.index.searcher() as searcher:
                doc_count = searcher.doc_count_all()
                
                # Get unique sources
                sources = set()
                for doc_num in range(doc_count):
                    doc = searcher.stored_fields(doc_num)
                    if 'source' in doc:
                        sources.add(doc['source'])
                
                return {
                    'document_count': doc_count,
                    'sources': list(sources),
                    'index_path': str(self.index_path),
                    'last_modified': datetime.fromtimestamp(
                        os.path.getmtime(self.index_path)
                    ).isoformat() if self.index_path.exists() else None
                }
        except Exception as e:
            logger.error(f"Error getting stats: {e}")
            return {
                'document_count': 0,
                'sources': [],
                'index_path': str(self.index_path),
                'error': str(e)
            }
    
    def clear_index(self):
        """Clear all documents from the index."""
        logger.info("Clearing index")
        self.index = index.create_in(str(self.index_path), self.schema)
        logger.info("Index cleared")
