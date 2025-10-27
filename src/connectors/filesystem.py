"""Filesystem connector for indexing local files."""

import logging
import os
from pathlib import Path
from typing import List, Dict, Any

from .base import BaseConnector, Document

logger = logging.getLogger(__name__)


class FileSystemConnector(BaseConnector):
    """
    Connector for local filesystem - indexes documents from specified directories.
    """
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.paths = config.get('paths', [])
        self.file_extensions = config.get('file_extensions', ['.txt', '.md'])
        self.recursive = config.get('recursive', True)
        self.max_file_size_mb = config.get('max_file_size_mb', 10)
        self.max_file_size = self.max_file_size_mb * 1024 * 1024  # Convert to bytes
    
    def get_connector_name(self) -> str:
        return "filesystem"
    
    async def health_check(self) -> bool:
        """Check if configured paths exist."""
        if not self.enabled:
            return False
        
        if not self.paths:
            logger.warning("No paths configured for filesystem connector")
            return False
        
        # Check if at least one path exists
        for path in self.paths:
            if os.path.exists(path):
                return True
        
        logger.error("None of the configured paths exist")
        return False
    
    def _read_file_content(self, file_path: Path) -> str:
        """Read content from a file."""
        try:
            # Check file size
            file_size = file_path.stat().st_size
            if file_size > self.max_file_size:
                logger.warning(f"File too large, skipping: {file_path} ({file_size / 1024 / 1024:.2f} MB)")
                return ""
            
            # Try to read as text
            encodings = ['utf-8', 'latin-1', 'cp1252']
            
            for encoding in encodings:
                try:
                    with open(file_path, 'r', encoding=encoding) as f:
                        return f.read()
                except UnicodeDecodeError:
                    continue
            
            logger.warning(f"Could not decode file: {file_path}")
            return ""
            
        except Exception as e:
            logger.error(f"Error reading file {file_path}: {e}")
            return ""
    
    def _should_index_file(self, file_path: Path) -> bool:
        """Check if a file should be indexed."""
        # Check extension
        if self.file_extensions:
            if file_path.suffix.lower() not in self.file_extensions:
                return False
        
        # Check if it's a regular file
        if not file_path.is_file():
            return False
        
        # Skip hidden files
        if file_path.name.startswith('.'):
            return False
        
        return True
    
    async def fetch_documents(self) -> List[Document]:
        """Fetch documents from the filesystem."""
        if not self.enabled:
            logger.info("Filesystem connector is disabled")
            return []
        
        documents = []
        
        try:
            logger.info(f"Indexing filesystem paths: {self.paths}")
            
            for base_path in self.paths:
                path = Path(base_path)
                
                if not path.exists():
                    logger.warning(f"Path does not exist: {path}")
                    continue
                
                if path.is_file():
                    # Index single file
                    if self._should_index_file(path):
                        content = self._read_file_content(path)
                        if content:
                            doc = Document(
                                id=f"fs_{path.absolute()}",
                                title=path.name,
                                content=content,
                                url=f"file://{path.absolute()}",
                                source="filesystem",
                                metadata={
                                    'path': str(path.absolute()),
                                    'extension': path.suffix,
                                    'size': path.stat().st_size,
                                    'connector': 'filesystem'
                                }
                            )
                            documents.append(doc)
                
                elif path.is_dir():
                    # Index directory
                    if self.recursive:
                        pattern = '**/*'
                    else:
                        pattern = '*'
                    
                    for file_path in path.glob(pattern):
                        if self._should_index_file(file_path):
                            content = self._read_file_content(file_path)
                            if content:
                                # Get relative path for cleaner display
                                try:
                                    rel_path = file_path.relative_to(path)
                                except ValueError:
                                    rel_path = file_path
                                
                                doc = Document(
                                    id=f"fs_{file_path.absolute()}",
                                    title=str(rel_path),
                                    content=content,
                                    url=f"file://{file_path.absolute()}",
                                    source="filesystem",
                                    metadata={
                                        'path': str(file_path.absolute()),
                                        'extension': file_path.suffix,
                                        'size': file_path.stat().st_size,
                                        'connector': 'filesystem'
                                    }
                                )
                                documents.append(doc)
                                
                                if len(documents) % 100 == 0:
                                    logger.info(f"Indexed {len(documents)} files from filesystem")
            
            logger.info(f"Successfully indexed {len(documents)} documents from filesystem")
            
        except Exception as e:
            logger.error(f"Error indexing filesystem: {e}")
        
        return documents
