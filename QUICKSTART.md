# Quick Start Guide

## Prerequisites

- Docker and Docker Compose installed
- At least 2GB of free disk space
- (Optional) Kiwix ZIM files for offline content

## Step 1: Download Kiwix Content (Optional)

Download Wikipedia or other offline content from [Kiwix](https://wiki.kiwix.org/wiki/Content_in_all_languages):

```bash
# Create data directory for ZIM files
mkdir -p data/zim

# Example: Download a small Wikipedia snapshot
# Visit https://download.kiwix.org/zim/ to find available content
# Place downloaded .zim files in data/zim/
```

## Step 2: Configure the Search Engine

1. Copy the example environment file:
```bash
cp .env.example .env
```

2. Review and update `config.yaml` if needed. The default configuration works out of the box.

## Step 3: Start All Services

```bash
docker compose up -d
```

This will start:
- **Kiwix Server** on port 8080
- **Search Engine API** on port 8000
- **Open WebUI** on port 3000

## Step 4: Initial Indexing

The search engine will automatically index content on startup. To manually trigger reindexing:

```bash
# Using Docker
docker exec offline-search-engine python main.py reindex --clear

# Or via API
curl -X POST http://localhost:8000/api/reindex
```

## Step 5: Access the Services

1. **Open WebUI**: http://localhost:3000
   - Create an account on first visit
   - Configure web search in settings to use the offline search engine

2. **Search API**: http://localhost:8000
   - API Documentation: http://localhost:8000/docs
   - Direct search: http://localhost:8000/api/search?q=your+query

3. **Kiwix Server**: http://localhost:8080
   - Browse offline Wikipedia directly

## Testing the Search

### Using curl:
```bash
# Search for content
curl "http://localhost:8000/api/search?q=python&limit=5"

# Check status
curl http://localhost:8000/api/status

# Health check
curl http://localhost:8000/health
```

### Using Python:
```python
import requests

# Search
response = requests.get(
    "http://localhost:8000/api/search",
    params={"q": "artificial intelligence", "limit": 10}
)
results = response.json()

for result in results['results']:
    print(f"{result['title']}: {result['content'][:100]}...")
```

## Stopping the Services

```bash
docker compose down
```

To also remove data volumes:
```bash
docker compose down -v
```

## Troubleshooting

### No search results?
1. Check if indexing completed: `curl http://localhost:8000/api/status`
2. Verify Kiwix has content: Visit http://localhost:8080
3. Manually trigger reindex: `curl -X POST http://localhost:8000/api/reindex`

### Kiwix server not starting?
- Ensure you have at least one .zim file in `data/zim/`
- Check logs: `docker compose logs kiwix`

### Search engine API errors?
- Check logs: `docker compose logs search-engine`
- Verify configuration: `cat config.yaml`
- Check connectivity: `docker exec offline-search-engine ping kiwix`

## Next Steps

- Add more data sources in `config.yaml`
- Configure filesystem connector to index local documents
- Customize search settings and limits
- Integrate with other applications via the REST API
