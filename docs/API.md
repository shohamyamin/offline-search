# API Documentation

## Base URL

```
http://localhost:8000
```

## Endpoints

### 1. Root
Get basic API information.

**Endpoint:** `GET /`

**Response:**
```json
{
  "name": "Offline Search Engine",
  "version": "1.0.0",
  "status": "running"
}
```

---

### 2. Search (GET)
Search for documents. Compatible with Open WebUI.

**Endpoint:** `GET /api/search`

**Parameters:**
- `q` (string, required): Search query
- `limit` (integer, optional): Maximum results to return (default: 20, max: 100)

**Example:**
```bash
curl "http://localhost:8000/api/search?q=python&limit=10"
```

**Response:**
```json
{
  "query": "python",
  "results": [
    {
      "id": "doc_1",
      "title": "Python Programming",
      "content": "Python is a high-level programming language...",
      "url": "http://localhost:8080/wikipedia/Python",
      "source": "kiwix_wikipedia_en",
      "score": 12.5,
      "metadata": "{'library': 'wikipedia_en'}"
    }
  ],
  "total": 1,
  "took_ms": 45.2
}
```

---

### 3. Search (POST)
Search for documents with more options.

**Endpoint:** `POST /api/search`

**Body:**
```json
{
  "query": "machine learning",
  "limit": 20,
  "fields": ["title", "content"]
}
```

**Response:** Same as GET /api/search

---

### 4. Status
Get system status and statistics.

**Endpoint:** `GET /api/status`

**Example:**
```bash
curl http://localhost:8000/api/status
```

**Response:**
```json
{
  "status": "ok",
  "index_stats": {
    "document_count": 1500,
    "sources": ["kiwix_wikipedia_en", "filesystem"],
    "index_path": "./data/search_index",
    "last_modified": "2025-10-20T10:30:00"
  },
  "connectors": {
    "kiwix": {
      "enabled": true,
      "healthy": true,
      "config": {
        "url": "http://kiwix:8080"
      }
    },
    "filesystem": {
      "enabled": false,
      "healthy": false
    }
  }
}
```

---

### 5. Reindex
Reindex all documents from configured sources.

**Endpoint:** `POST /api/reindex`

**Parameters:**
- `clear_existing` (boolean, optional): Clear existing index before reindexing (default: false)

**Example:**
```bash
# Incremental reindex
curl -X POST http://localhost:8000/api/reindex

# Full reindex (clear and rebuild)
curl -X POST "http://localhost:8000/api/reindex?clear_existing=true"
```

**Response:**
```json
{
  "status": "success",
  "message": "Successfully indexed 1500 documents",
  "documents_indexed": 1500,
  "sources": ["kiwix", "filesystem"]
}
```

---

### 6. List Connectors
List available and configured connectors.

**Endpoint:** `GET /api/connectors`

**Example:**
```bash
curl http://localhost:8000/api/connectors
```

**Response:**
```json
{
  "available": ["kiwix", "filesystem"],
  "configured": ["kiwix"]
}
```

---

### 7. Health Check
Simple health check endpoint.

**Endpoint:** `GET /health`

**Response:**
```json
{
  "status": "healthy"
}
```

---

## Using with Open WebUI

Open WebUI can be configured to use this search engine as a web search provider.

### Configuration Steps:

1. In Open WebUI, go to Settings → Web Search
2. Set the search engine URL to:
   ```
   http://search-engine:8000/api/search?q=<query>
   ```
3. Enable RAG Web Search
4. Set result count as needed

### Environment Variables for Open WebUI:

```yaml
environment:
  - ENABLE_RAG_WEB_SEARCH=true
  - RAG_WEB_SEARCH_ENGINE=searxng
  - RAG_WEB_SEARCH_RESULT_COUNT=10
  - SEARXNG_QUERY_URL=http://search-engine:8000/api/search?q=<query>
```

---

## Error Responses

All endpoints return standard HTTP status codes:

- `200 OK`: Success
- `400 Bad Request`: Invalid parameters
- `404 Not Found`: Resource not found
- `500 Internal Server Error`: Server error

Error response format:
```json
{
  "detail": "Error message describing what went wrong"
}
```

---

## Rate Limiting

Currently, there is no rate limiting implemented. In production environments, consider implementing rate limiting at the reverse proxy level.

---

## Authentication

No authentication is currently implemented. For production use in secure environments, consider adding:

- API key authentication
- OAuth2
- JWT tokens
- IP whitelisting at the network level

---

## CORS

CORS is enabled by default to allow browser-based clients. You can configure CORS settings in `config.yaml`:

```yaml
api:
  cors:
    enabled: true
    allow_origins:
      - "*"
    allow_methods:
      - "GET"
      - "POST"
    allow_headers:
      - "*"
```

---

## Interactive API Documentation

Visit these URLs for interactive API documentation:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
