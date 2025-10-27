# Offline Search Engine

A modular offline search engine designed for air-gapped environments with no internet access.

## Features

- **Modular Architecture**: Easy-to-extend connector system for various data sources
- **Kiwix Integration**: Search Wikipedia and other offline content from Kiwix server
- **Fast Indexing**: Lightweight Whoosh-based search index for quick results
- **REST API**: Compatible with Open WebUI for seamless integration
- **Self-Contained**: No external internet dependencies required
- **Docker Support**: Complete docker-compose setup with all services

## Architecture

```
┌─────────────────┐
│   Open WebUI    │
└────────┬────────┘
         │ REST API
┌────────▼────────────────────┐
│  Offline Search Engine      │
│  ┌──────────────────────┐   │
│  │   API Layer          │   │
│  └──────────┬───────────┘   │
│  ┌──────────▼───────────┐   │
│  │  Search Engine Core  │   │
│  └──────────┬───────────┘   │
│  ┌──────────▼───────────┐   │
│  │   Data Connectors    │   │
│  │  • Kiwix            │   │
│  │  • File System      │   │
│  │  • (Future: More)   │   │
│  └──────────────────────┘   │
└─────────────────────────────┘
         │
┌────────▼────────┐
│  Kiwix Server   │
│  (Offline Wiki) │
└─────────────────┘
```

## Quick Start

### Using Docker Compose (Recommended)

1. Configure your data sources in `config.yaml`:
```yaml
connectors:
  kiwix:
    enabled: true
    url: "http://kiwix:8080"
```

2. Start all services:
```bash
docker compose up -d
```

3. Access services:
   - Search API: http://localhost:8000
   - Kiwix Server: http://localhost:8080
   - Open WebUI: http://localhost:3000

### Manual Installation

1. Install Python dependencies:
```bash
pip install -r requirements.txt
```

2. Configure your environment:
```bash
cp .env.example .env
# Edit .env with your settings
```

3. Configure data sources in `config.yaml`

4. Run the search engine:
```bash
python main.py serve
```

## Configuration

### config.yaml

The main configuration file for data sources and search settings:

```yaml
search_engine:
  index_path: "./data/search_index"
  max_results: 20
  
connectors:
  kiwix:
    enabled: true
    url: "http://localhost:8080"
    # token: "optional_token"  # If authentication is required
    
  filesystem:
    enabled: false
    paths:
      - "/path/to/documents"
    # file_extensions: [".txt", ".md", ".pdf"]
```

## API Endpoints

### Search
```
GET /api/search?q=query&limit=10
```

### Index Status
```
GET /api/status
```

### Reindex
```
POST /api/reindex
```

## Adding New Connectors

To add a new data source connector:

1. Create a new file in `src/connectors/` (e.g., `confluence_connector.py`)
2. Inherit from `BaseConnector`
3. Implement required methods:
   - `fetch_documents()`
   - `get_connector_name()`
4. Add configuration in `config.yaml`
5. Register in `src/connectors/__init__.py`

Example:
```python
from src.connectors.base import BaseConnector, Document

class MyConnector(BaseConnector):
    def fetch_documents(self) -> List[Document]:
        # Implement your logic
        return documents
    
    def get_connector_name(self) -> str:
        return "my_connector"
```

## Development

### Project Structure

```
offline-search/
├── src/
│   ├── connectors/          # Data source connectors
│   │   ├── base.py         # Base connector interface
│   │   ├── kiwix.py        # Kiwix connector
│   │   └── filesystem.py   # File system connector
│   ├── indexer/            # Search indexing
│   │   └── search_engine.py
│   └── api/                # REST API
│       └── server.py
├── config.yaml             # Configuration
├── docker-compose.yml      # Docker setup
├── Dockerfile             # Search engine container
├── requirements.txt       # Python dependencies
└── main.py               # Entry point
```

## License

MIT License
