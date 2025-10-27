"""Main entry point for the offline search engine."""

import logging
import sys
import argparse

import yaml
import uvicorn
from dotenv import load_dotenv

from src.indexer import SearchEngine
from src.api import create_app

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)


def load_config(config_path: str = "config.yaml") -> dict:
    """Load configuration from YAML file."""
    try:
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
        logger.info(f"Loaded configuration from {config_path}")
        return config
    except Exception as e:
        logger.error(f"Failed to load config from {config_path}: {e}")
        sys.exit(1)


def main():
    """Main entry point."""
    # Load environment variables
    load_dotenv()
    
    # Parse command line arguments
    parser = argparse.ArgumentParser(description="Offline Search Engine")
    parser.add_argument(
        'command',
        choices=['serve', 'reindex', 'status'],
        help='Command to execute'
    )
    parser.add_argument(
        '--config',
        default='config.yaml',
        help='Path to configuration file (default: config.yaml)'
    )
    parser.add_argument(
        '--host',
        help='API server host (overrides config)'
    )
    parser.add_argument(
        '--port',
        type=int,
        help='API server port (overrides config)'
    )
    parser.add_argument(
        '--clear',
        action='store_true',
        help='Clear existing index before reindexing'
    )
    
    args = parser.parse_args()
    
    # Load configuration
    config = load_config(args.config)
    
    # Get index path from config
    index_path = config.get('search_engine', {}).get('index_path', './data/search_index')
    
    # Initialize search engine
    logger.info("Initializing search engine...")
    search_engine = SearchEngine(index_path)
    
    if args.command == 'serve':
        # Get API configuration
        api_config = config.get('api', {})
        host = args.host or api_config.get('host', '0.0.0.0')
        port = args.port or api_config.get('port', 8000)
        
        # Create FastAPI app
        app = create_app(search_engine, config)
        
        # Run server
        logger.info(f"Starting API server on {host}:{port}")
        uvicorn.run(
            app,
            host=host,
            port=port,
            log_level="info"
        )
    
    elif args.command == 'reindex':
        # Run reindexing
        import asyncio
        from src.api import OfflineSearchAPI
        
        async def run_reindex():
            api = OfflineSearchAPI(search_engine, config)
            result = await api.reindex(clear_existing=args.clear)
            logger.info(f"Reindex result: {result.message}")
            logger.info(f"Documents indexed: {result.documents_indexed}")
            logger.info(f"Sources: {', '.join(result.sources)}")
        
        asyncio.run(run_reindex())
    
    elif args.command == 'status':
        # Show status
        stats = search_engine.get_stats()
        
        print("\n=== Offline Search Engine Status ===")
        print(f"Document count: {stats['document_count']}")
        print(f"Sources: {', '.join(stats['sources']) if stats['sources'] else 'None'}")
        print(f"Index path: {stats['index_path']}")
        if stats.get('last_modified'):
            print(f"Last modified: {stats['last_modified']}")
        print("====================================\n")


if __name__ == "__main__":
    main()
