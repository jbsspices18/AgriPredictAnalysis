# AgriPredict RAG System - Specification

**Version:** 1.0
**Date:** March 27, 2026
**Status:** Ready for Implementation

---

## 1. Overview

Integration of a **Retrieval-Augmented Generation (RAG)** system into AgriPredict to enhance chat responses with real-time market data from Mundus Agri. Users can toggle RAG mode to receive answers grounded in recent agricultural articles, with automatic weekly updates.

### Key Features
- Vector embeddings of 100+ market articles (spices, oilseeds)
- Semantic search with **recency bias** (prefer articles from last 7 days)
- **Optional chat toggle** for RAG-enhanced responses
- **Automated weekly sync** that scrapes new articles and updates embeddings
- Incremental indexing (only new articles since last run)
- Zero data loss with MongoDB persistence

---

## 2. Architecture

### 2.1 System Diagram

```
Frontend (Chat UI)
    │
    ├─ [Query Input] ──────────────────┐
    │                                   │
    ├─ [✓ RAG Toggle Button] ◄────────┤
    │                                   │
    └─────────────────────────────┬─────┘
                                  │
                    ┌─────────────▼──────────────┐
                    │  Chat Endpoint             │
                    │  /v1/chat                  │
                    │  • query                   │
                    │  • session_id              │
                    │  • use_rag (NEW)           │
                    └─────────────┬──────────────┘
                                  │
                    ┌─────────────┴──────────────┐
                    │                            │
            ┌───────▼──────────┐         ┌──────▼─────────┐
            │ Agent Graph      │         │ RAG Engine     │
            │ (Existing)       │         │ (NEW)          │
            │                  │         │ • Search       │
            │ • Forecast       │         │ • Rank         │
            │ • Analytics      │         │ • Context      │
            │ • Tools          │         └──────┬─────────┘
            └──────────────────┘                │
                                    ┌───────────┴───────────┐
                                    │                       │
                            ┌───────▼────────┐     ┌────────▼─────┐
                            │ Vector Index   │     │ Article DB   │
                            │ (Pinecone/     │     │ (MongoDB)    │
                            │  Milvus/etc)   │     │              │
                            └───────┬────────┘     └──────────────┘
                                    │
                    ┌───────────────┴───────────────┐
                    │                               │
            ┌───────▼──────────┐          ┌────────▼─────────┐
            │ spices.json      │          │ oilseeds.json    │
            │ ~50 articles     │          │ ~50 articles     │
            │ (Mar 2026)       │          │ (Mar 2026)       │
            └──────────────────┘          └──────────────────┘
```

### 2.2 Weekly Embedding Pipeline

```
[CRON Trigger: Every Monday 00:00 UTC]
           │
           ▼
[GET /v1/embeddings/refresh]
           │
     ┌─────┴──────────────────────┐
     │                             │
┌────▼────────────────┐    ┌──────▼──────────┐
│ 1. Query MongoDB    │    │ 2. Run Scraper  │
│    for last date    │    │    (run_bulk.py)│
│                     │    │    from date→now│
└─────────────────────┘    └──────┬──────────┘
                                  │
                            ┌─────▼──────────┐
                            │ 3. Chunk text  │
                            │ (500 tokens,   │
                            │  50 overlap)   │
                            └─────┬──────────┘
                                  │
                            ┌─────▼──────────┐
                            │ 4. Generate    │
                            │    embeddings  │
                            │    (OpenAI API)│
                            └─────┬──────────┘
                                  │
                        ┌─────────┴────────────┐
                        │                      │
                   ┌────▼──────┐      ┌───────▼──┐
                   │ Pinecone   │      │ MongoDB  │
                   │ (Vectors)  │      │ (Meta)   │
                   └────────────┘      └──────────┘
                        │                      │
                        └─────────┬────────────┘
                                  │
                            ┌─────▼──────────┐
                            │ Update status  │
                            │ collection     │
                            └────────────────┘
```

---

## 3. Data Model

### 3.1 MongoDB Collections

#### `articles_index`
```javascript
{
  "_id": ObjectId,
  "source_url": String,              // Original article URL
  "category": String,                // "spices", "oilseeds", etc
  "title": String,                   // Article title
  "summary": String,                 // Short summary
  "content": String,                 // Full article text
  "published_date": Date,            // Parsed date for recency
  "chunk_index": Number,             // Which chunk (0, 1, 2...)
  "chunk_count": Number,             // Total chunks in article
  "embedding_model": String,         // e.g., "text-embedding-3-small"
  "created_at": Date,                // When indexed
  "updated_at": Date
}
```

#### `embedding_metadata`
```javascript
{
  "_id": ObjectId,
  "last_indexed_date": Date,         // Latest article processed
  "total_articles": Number,          // Count
  "total_chunks": Number,            // Count of all chunks
  "last_sync": Date,                 // When refresh ran
  "scraper_version": String,         // Version identifier
  "vector_index": String,            // "pinecone:agripredict"
  "statistics": {
    "articles_by_category": {
      "spices": 50,
      "oilseeds": 45
    },
    "avg_chunks_per_article": 3.8,
    "avg_embedding_time_ms": 245
  }
}
```

### 3.2 Vector Index (Pinecone/Milvus)

```
Vector Namespace: "agripredict-prod"

Vector Format:
{
  "id": "spices_ginger_2026-03-24_chunk_1",
  "values": [0.023, -0.156, 0.845, ...],  // 1536 dims
  "metadata": {
    "article_title": "Ginger: mixed picture in China",
    "category": "spices",
    "published_date": "2026-03-24",
    "chunk_index": 1,
    "chunk_count": 3,
    "source_url": "https://mundus-agri.eu/news/..."
  }
}
```

---

## 4. API Specifications

### 4.1 Chat Endpoint (Modified)

**Endpoint:** `POST /v1/chat`

**Request:**
```json
{
  "query": "What's happening in the ginger market?",
  "session_id": "507f1f77bcf86cd799439011",  // optional
  "use_rag": true,                           // NEW: RAG toggle
  "rag_top_k": 5,                            // NEW: top articles
  "rag_recency_weight": 0.3                  // NEW: 0-1 scale
}
```

**Response:** Server-Sent Events stream
```
data: {"type": "session_info", "session_id": "..."}

data: {"type": "rag_results", "count": 5, "articles": [
  {
    "title": "Ginger: mixed picture in China",
    "date": "2026-03-24",
    "score": 0.89,
    "excerpt": "The global ginger market..."
  }
]}

data: {"type": "token", "content": "Based on recent"}

data: {"type": "token", "content": " market data..."}

data: {"type": "done"}
```

### 4.2 Refresh Endpoint (CRON)

**Endpoint:** `POST /v1/embeddings/refresh`

**Request:**
```json
{
  "force_full_reindex": false,  // Reindex ALL articles
  "categories": ["spices", "oilseeds"],
  "dry_run": false              // Preview only
}
```

**Response:**
```json
{
  "status": "success",
  "data": {
    "new_articles_processed": 12,
    "new_chunks_created": 48,
    "last_indexed_date": "2026-03-27T12:30:00Z",
    "vector_index_stats": {
      "total_vectors": 5048,
      "dimension": 1536
    },
    "execution_time_seconds": 67.4,
    "timestamp": "2026-03-27T12:31:07Z"
  }
}
```

### 4.3 Search Endpoint (Debug)

**Endpoint:** `POST /v1/embeddings/search`

**Request:**
```json
{
  "query": "What is the current ginger market situation?",
  "top_k": 5,
  "recency_weight": 0.3
}
```

**Response:**
```json
{
  "status": "success",
  "data": {
    "query": "What is the current ginger market situation?",
    "results": [
      {
        "rank": 1,
        "chunk_id": "spices_ginger_2026-03-24_chunk_1",
        "article_title": "Ginger: mixed picture in China",
        "published_date": "2026-03-24",
        "days_old": 3,
        "similarity_score": 0.89,
        "recency_boost": 0.95,
        "final_score": 0.86,
        "excerpt": "The global ginger market is currently undergoing structural shifts..."
      }
    ]
  }
}
```

### 4.4 Status Endpoint (Monitoring)

**Endpoint:** `GET /v1/embeddings/status`

**Response:**
```json
{
  "status": "success",
  "data": {
    "last_sync": "2026-03-27T12:00:00Z",
    "is_healthy": true,
    "total_articles": 97,
    "total_chunks": 387,
    "articles_by_category": {
      "spices": 50,
      "oilseeds": 47
    },
    "embedding_config": {
      "model": "text-embedding-3-small",
      "dimension": 1536,
      "chunk_size": 500,
      "chunk_overlap": 50
    },
    "vector_index": {
      "type": "pinecone",
      "namespace": "agripredict-prod",
      "total_vectors": 5387
    },
    "next_scheduled_sync": "2026-04-07T00:00:00Z"
  }
}
```

---

## 5. Configuration

### 5.1 Environment Variables

```bash
# === RAG Configuration ===
RAG_ENABLED=true
RAG_VECTOR_DB_TYPE=pinecone              # pinecone | milvus
RAG_VECTOR_DB_URL=https://api.pinecone.io
RAG_VECTOR_DB_API_KEY=${PINECONE_API_KEY}
RAG_INDEX_NAME=agripredict-prod
RAG_EMBEDDING_MODEL=text-embedding-3-small
RAG_EMBEDDING_API_KEY=${OPENAI_API_KEY}

# === Chunking ===
RAG_CHUNK_SIZE=500                       # tokens
RAG_CHUNK_OVERLAP=50                     # tokens

# === Retrieval ===
RAG_TOP_K_DEFAULT=5
RAG_RECENCY_WEIGHT=0.3                   # 0-1: preference for recent

# === Scraper ===
MUNDUS_AGRI_EMAIL=${EMAIL}
MUNDUS_AGRI_PASSWORD=${PASSWORD}
SCRAPER_BATCH_SIZE=10
SCRAPER_TIMEOUT_SECONDS=300

# === Admin ===
BACKEND_ADMIN_TOKEN=${SECURE_TOKEN}     # For CRON protection
```

---

## 6. Technical Decisions

| Component | Choice | Rationale |
|-----------|--------|-----------|
| **Embedding Model** | OpenAI text-embedding-3-small | $0.02/1M tokens, 1536-dim, good semantics |
| **Vector DB** | Pinecone | Managed, fast, built-in similarity search |
| **Chunking** | 500 tokens, 50 overlap | Preserves context, avoids boundary loss |
| **Recency Weighting** | Linear decay over 14 days | Simple, effective, tunable |
| **Storage** | MongoDB + Pinecone | Metadata in Mongo, vectors in Pinecone |
| **Scraping** | Async Playwright (existing) | Reuse existing run_bulk.py pattern |
| **CRON** | GitHub Actions + backend admin token | Cloud-native, auditable, secure |

---

## 7. Performance Targets

| Metric | Target | Notes |
|--------|--------|-------|
| **Search Latency (p99)** | <500ms | Query embedding + vector search + ranking |
| **Indexing Speed** | 100+ articles/hour | 4 chunks/article = 400 chunks/hour |
| **Vector DB Uptime** | 99.9% | SLA by Pinecone |
| **Embedding API Success** | >99% | With retry logic |
| **Weekly Sync Duration** | <5 minutes | Scrape + embed + index |
| **Memory Usage** | <500MB | Vector index cached in memory |
| **Concurrent RAG Searches** | 100+ | Handled by vector DB |

---

## 8. Security

- **Authentication:** All endpoints require JWT (existing)
- **Authorization:**
  - Refresh endpoint protected by `BACKEND_ADMIN_TOKEN` header
  - RAG search available to all authenticated users
- **Data:**
  - Articles are public (from mundus-agri.eu)
  - No PII in embeddings
  - Vector DB in private VPC
- **API Keys:**
  - Stored in secure environment variables
  - Rotated quarterly
  - Never logged

---

## 9. Testing

### Unit Tests
- Chunking logic (boundary conditions, overlaps)
- Recency weighting algorithm
- Embedding service mocking
- Vector ranking logic

### Integration Tests
- Chat endpoint with RAG enabled
- Refresh pipeline end-to-end
- MongoDB persistence
- Pinecone upsert

### E2E Tests
- User clicks RAG toggle → sees market articles
- Articles appear in results within 1 week of publication
- Older articles ranked lower
- Error recovery (scraper failure)

---

## 10. Success Criteria

✅ **MVP (Week 4)**
- [ ] RAG toggle visible in chat UI
- [ ] Retrieved articles are relevant (manual QA)
- [ ] Recency bias working (recent > old)
- [ ] Weekly sync completes without errors
- [ ] Search latency <500ms
- [ ] No data corruption

✅ **Production (Week 6)**
- [ ] 99.9% uptime
- [ ] Automated monitoring & alerts
- [ ] Load test passed (100 concurrent users)
- [ ] User feedback >4/5 stars
- [ ] Documentation complete
- [ ] Team trained

---

## 11. Dependencies

**New Python Packages:**
```
openai>=1.3.0
pinecone-client>=3.0.0
tiktoken>=0.5.0
```

**External Services:**
- OpenAI API (embeddings)
- Pinecone (vector DB)
- Mundus Agri (article source)
- MongoDB (existing)

---

## 12. Risks & Mitigation

| Risk | Impact | Mitigation |
|------|--------|-----------|
| Scraper breaks (mundus-agri changes HTML) | High | Weekly health check, alerts, fallback to cached data |
| OpenAI API rate limit | Medium | Batch requests, exponential backoff |
| Vector DB downtime | High | Circuit breaker, read-only mode without RAG |
| Article irrelevance | Medium | A/B test recency_weight, collect feedback |
| Privacy concern (indexing articles) | Low | Articles are public, document this clearly |

---

## 13. Future Enhancements

1. **Hybrid Search:** BM25 keywords + vector semantics
2. **Real-time Updates:** WebSocket stream of new articles
3. **Feedback Loop:** Track which results users found helpful
4. **Fine-tuned Model:** Domain-specific embeddings for agriculture
5. **Commodity Filters:** RAG + "only spices" filter
6. **Image Embeddings:** Include charts and photos from articles
7. **Multi-language:** Support Hindi, Spanish, etc.

---

