# AgriPredict RAG System - Technical Specification

**Date:** March 27, 2026
**Status:** Design Phase
**Document Version:** 1.0

---

## 1. Executive Summary

This document outlines the architecture, design, and implementation plan for integrating a **Retrieval-Augmented Generation (RAG)** system into AgriPredict. The system will enhance the chat interface with market-aware responses by retrieving relevant articles from Mundus Agri (spices, oilseeds, etc.) and combining them with LLM generation.

**Key Features:**
- Vector embeddings of agricultural market articles
- Weekly automated data scraping and indexing
- Bias towards recent information in retrieval
- Optional RAG toggle in the chat UI
- Incremental indexing (only new articles since last run)

---

## 2. System Architecture

### 2.1 High-Level Components

```
┌─────────────────────────────────────────────────────────────┐
│                    Chat UI (Frontend)                       │
│  [Chat Input] [Query] [RAG Toggle Button]                   │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌──────────────────────────────────────────────────────────────┐
│              Chat Endpoint (Backend)                         │
│  - Stream responses with RAG context if enabled             │
│  - Execute agent graph with optional RAG                    │
└──────────────┬────────────────────────────┬─────────────────┘
               │                            │
        ┌──────▼─────────┐         ┌───────▼──────────┐
        │  Agent Graph   │         │  RAG Engine      │
        │  (Existing)    │         │  (New)           │
        │                │         │  - Retrieval     │
        │                │         │  - Ranking       │
        └────────────────┘         │  - Context build │
                                   └───────┬──────────┘
                                           │
                    ┌──────────────────────┼──────────────────────┐
                    │                      │                      │
            ┌───────▼──────┐      ┌────────▼────────┐    ┌────────▼────────┐
            │ Vector Index │      │  Article DB     │    │  Embedding      │
            │ (Pinecone/   │      │  (MongoDB)      │    │  Service        │
            │ Milvus/etc)  │      │                 │    │  (New)          │
            └───────┬──────┘      └─────────────────┘    └─────────────────┘
                    │
        ┌───────────┴──────────────┐
        │                          │
   ┌────▼──────────┐        ┌─────▼──────────┐
   │  Spices JSON  │        │ Oilseeds JSON  │
   │               │        │                │
   │ Current:      │        │ Current:       │
   │ ~50 articles  │        │ ~50 articles   │
   │ (Mar 2026)    │        │ (Mar 2026)     │
   └────────────────┘       └────────────────┘

Weekly CRON Job:
┌──────────────────────────────────────────┐
│  Embedding Pipeline Service              │
│  (/embeddings/refresh endpoint)          │
│  - Fetch latest stored date              │
│  - Run mundus-agri scraper (run_bulk.py) │
│  - Generate embeddings for new articles  │
│  - Update vector index                   │
│  - Store metadata in MongoDB             │
└──────────────────────────────────────────┘
```

---

## 3. Data Flow & Components

### 3.1 Current Data State

**Existing JSON Files:**
- `/Users/thejas/OFFICE_PROJECTS/NCDEX/spices.json` (~50 articles)
- `/Users/thejas/OFFICE_PROJECTS/NCDEX/oilseeds.json` (~50 articles)

**Article Structure:**
```json
{
  "category": "spices",
  "url": "https://www.mundus-agri.eu/news/...",
  "meta": {
    "title": "Market Title",
    "date": "Mar 24, 2026"
  },
  "article": {
    "title": "Full Title",
    "date": "March 24, 2026 at 4:56 PM",
    "summary": "Brief summary...",
    "image": "https://...",
    "content": "Full article text..."
  }
}
```

### 3.2 MongoDB Collections

**New Collections:**
```javascript
// Collection: `articles_index`
{
  "_id": ObjectId,
  "source_url": String,                    // Original article URL
  "category": String,                      // "spices", "oilseeds", etc.
  "title": String,
  "summary": String,
  "content": String,                       // Full article text (chunked separately)
  "published_date": Date,                  // Parsed date for recency bias
  "chunk_index": Number,                   // 0, 1, 2... for multi-chunk articles
  "chunk_count": Number,                   // Total chunks for this article
  "embedding_model": String,               // e.g., "text-embedding-3-small"
  "created_at": Date,                      // When indexed
  "updated_at": Date
}

// Collection: `embedding_metadata`
{
  "_id": ObjectId,
  "last_indexed_date": Date,               // Latest article date processed
  "total_articles": Number,
  "total_chunks": Number,
  "last_sync": Date,
  "scraper_version": String,               // Track which scraper version was run
  "vector_index": String,                  // e.g., "pinecone:agripredict"
  "statistics": {
    "articles_by_category": { "spices": 50, "oilseeds": 45, ... }
  }
}
```

---

## 4. Component Specifications

### 4.1 Vector Embedding Service (`/embeddings/*` endpoints)

**Technology Choice:**
- **Embedding Model:** OpenAI `text-embedding-3-small` (1536 dims) or `text-embedding-3-large` (3072 dims)
  - Small: ~$0.02 per 1M tokens, good for MVP
  - Large: ~$0.13 per 1M tokens, better semantic quality
- **Vector Database:** Pinecone (free tier) or Milvus (self-hosted)
  - Pinecone: Easier setup, managed
  - Milvus: Self-hosted, good for high-volume
- **Fallback:** In-memory cosine similarity with numpy (MVP, non-prod)

**New Backend Module:** `app/engines/rag_engine.py`

```python
class RAGEngine:
    async def retrieve_context(
        self,
        query: str,
        top_k: int = 5,
        recency_weight: float = 0.3  # Bias towards recent articles
    ) -> List[ArticleChunk]:
        """
        1. Embed query
        2. Search vector index with recency boost
        3. Return ranked chunks with scores & metadata
        """
        pass

    async def build_rag_context(
        self,
        retrieved_chunks: List[ArticleChunk]
    ) -> str:
        """Format chunks into a system prompt augmentation"""
        pass
```

**New Endpoints:**

**POST `/v1/embeddings/refresh`** (Main CRON endpoint)
```json
Request:
{
  "force_full_reindex": false,  // Optional: reindex all articles
  "categories": ["spices", "oilseeds"],  // Default: all
  "dry_run": false  // Optional: don't actually update
}

Response:
{
  "status": "success",
  "data": {
    "new_articles_processed": 45,
    "new_chunks_created": 180,  // avg 4 chunks per article
    "last_indexed_date": "2026-03-27T12:00:00Z",
    "vector_index_stats": {
      "total_vectors": 5000,
      "dimension": 1536
    },
    "execution_time_seconds": 67.4
  }
}
```

**POST `/v1/embeddings/search`** (Debug endpoint)
```json
Request:
{
  "query": "What is the current ginger market situation?",
  "top_k": 5,
  "recency_weight": 0.3
}

Response:
{
  "status": "success",
  "data": {
    "query_embedding_dim": 1536,
    "results": [
      {
        "chunk_id": "...",
        "article_title": "Ginger: mixed picture in China",
        "published_date": "2026-03-24",
        "excerpt": "The global ginger market is currently...",
        "similarity_score": 0.89,
        "recency_boost": 0.95,
        "final_score": 0.86
      }
    ]
  }
}
```

**POST `/v1/embeddings/status`** (Monitoring)
```json
Response:
{
  "status": "success",
  "data": {
    "last_sync": "2026-03-27T12:00:00Z",
    "total_articles": 95,
    "total_chunks": 380,
    "articles_by_category": { "spices": 50, "oilseeds": 45 },
    "embedding_model": "text-embedding-3-small",
    "vector_index": {
      "type": "pinecone",
      "namespace": "agripredict-prod",
      "dimension": 1536
    }
  }
}
```

### 4.2 Web Scraping Pipeline (`/embeddings/refresh` backend logic)

**File:** `app/services/scraper_service.py`

```python
class ScraperService:
    async def get_latest_sync_date(self) -> datetime:
        """Fetch from embedding_metadata collection"""
        pass

    async def fetch_new_articles(
        self,
        from_date: datetime,
        categories: List[str]
    ) -> List[Article]:
        """
        Uses existing run_bulk.py pattern:
        - Authenticates to mundus-agri.eu
        - Fetches only articles after from_date
        - Returns structured article objects
        """
        pass

    async def generate_embeddings_batch(
        self,
        articles: List[Article]
    ) -> List[Tuple[List[float], ArticleMetadata]]:
        """Call OpenAI embedding API with batching"""
        pass

    async def store_in_vector_db(
        self,
        embeddings: List[Tuple[...]]
    ) -> str:
        """Upsert to Pinecone/Milvus with namespaces"""
        pass
```

**Process Flow:**

```
1. CRON Job Trigger (weekly, e.g., Monday 00:00 UTC)
   └─> GET /embeddings/refresh

2. Backend Handler:
   a. Fetch last_indexed_date from embedding_metadata
   b. Call ScraperService.fetch_new_articles(last_indexed_date)
   c. For each new article:
      - Chunk text (e.g., sliding window of ~500 tokens, 50 overlap)
      - Generate embedding for each chunk
      - Store in vector DB with metadata
      - Store in MongoDB articles_index collection
   d. Update embedding_metadata with new last_indexed_date
   e. Return summary

3. Error Handling:
   - Log failures but don't stop entire job
   - Retry failed chunks on next run
   - Alert if no new articles found (scraper issue?)
```

### 4.3 RAG Integration into Chat

**File:** `app/api/endpoints.py` - Modify `/chat` endpoint

```python
@router.post("/chat")
async def chat(
    query: str,
    session_id: Optional[str] = None,
    use_rag: bool = False,  # NEW: User toggle
    rag_top_k: int = 5,     # NEW: Tunable
    current_user = Depends(get_current_user),
    db = Depends(get_database)
):
    """
    Streaming chat with optional RAG.
    If use_rag=True:
    1. Retrieve relevant articles
    2. Inject as context into agent graph
    3. Stream responses with RAG metadata
    """

    async def event_stream():
        # ... existing session setup ...

        # NEW: Retrieve RAG context if enabled
        rag_context = None
        if use_rag:
            from app.engines.rag_engine import rag_engine
            retrieved_chunks = await rag_engine.retrieve_context(
                query,
                top_k=rag_top_k,
                recency_weight=0.3
            )
            rag_context = rag_engine.build_rag_context(retrieved_chunks)

            # Emit retrieval results
            yield f"data: {json.dumps({
                'type': 'rag_results',
                'count': len(retrieved_chunks),
                'articles': [
                    {
                        'title': chunk.article_title,
                        'date': chunk.published_date,
                        'score': chunk.final_score,
                        'excerpt': chunk.excerpt
                    }
                    for chunk in retrieved_chunks
                ]
            })}\n\n"

        # Modify inputs for graph
        inputs = {
            "user_query": query,
            "rag_context": rag_context,  # Pass to agent
            "messages": previous_messages_for_graph
        }

        # ... rest of existing streaming logic ...
```

**Agent Graph Modification:**

The existing `app/agents/graph.py` should be updated to accept optional `rag_context`:
```python
# In agent state
class AgentState(TypedDict):
    user_query: str
    rag_context: Optional[str]  # NEW
    messages: List[dict]
    ...

# In system prompt node
system_msg = """You are an agricultural market analyst...

[OPTIONAL - Included if RAG enabled:]
## Recent Market Information
{rag_context}

When answering questions, prefer information from the recent market data above."""
```

### 4.4 Article Chunking Strategy

**Implementation:** `app/services/chunking_service.py`

```python
class ChunkingService:
    @staticmethod
    def chunk_article(
        article: Article,
        chunk_size: int = 500,  # tokens
        overlap: int = 50       # tokens
    ) -> List[Chunk]:
        """
        Sliding window chunking to preserve context:

        Article: "The market opened strong... sales declined... exports rose..."

        Chunk 0: [tokens 0-500]
        Chunk 1: [tokens 450-950]  (50 token overlap)
        Chunk 2: [tokens 900-1400]
        ...

        Returns chunks with:
        - Original article title & URL
        - Published date (for recency scoring)
        - Section context (if headers detected)
        - Chunk index for reconstruction
        """
        pass
```

**Example Chunk Metadata:**
```json
{
  "chunk_id": "spices_ginger_2026-03-24_chunk_1",
  "article_id": "spices_ginger_2026-03-24",
  "title": "Ginger: mixed picture in China",
  "published_date": "2026-03-24",
  "category": "spices",
  "chunk_index": 1,
  "chunk_count": 3,
  "text": "...chunk text...",
  "section_header": "High supply meets rising costs in China"
}
```

---

## 5. Frontend Integration

### 5.1 Chat UI Modifications

**Location:** Frontend chat component (assuming React/Vue)

```jsx
// New UI Element
<div className="chat-options">
  <label>
    <input
      type="checkbox"
      checked={useRAG}
      onChange={(e) => setUseRAG(e.target.checked)}
    />
    <span>📚 Include Market Context (RAG)</span>
  </label>
  <p className="subtitle">Uses latest Mundus Agri market articles</p>
</div>

// Handle RAG results in event stream
if (event.type === 'rag_results') {
  // Display retrieved articles with scores
  // Show in a collapsible panel
  displayRAGPanel(event.articles);
}
```

**UX Considerations:**
- RAG toggle visible near query input
- Collapsible "Market Sources" panel showing retrieved articles
- Score/relevance indicators
- Publication date badges
- Link to original article

---

## 6. CRON Job Setup

### 6.1 Weekly Scheduler Configuration

**Option A: GitHub Actions (Recommended for Cloud)**
```yaml
# .github/workflows/weekly-embedding-refresh.yml
name: Weekly Embedding Refresh
on:
  schedule:
    - cron: '0 0 * * 1'  # Every Monday at 00:00 UTC

jobs:
  refresh-embeddings:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - name: Call refresh endpoint
        run: |
          curl -X POST \
            -H "Authorization: Bearer ${{ secrets.BACKEND_ADMIN_TOKEN }}" \
            https://agripredict.api/v1/embeddings/refresh
```

**Option B: System CRON (Self-hosted)**
```bash
# /etc/cron.d/agripredict-embeddings
# Every Monday at 00:00 UTC
0 0 * * 1 root curl -X POST \
  -H "Authorization: Bearer ${AGRIPREDICT_ADMIN_TOKEN}" \
  http://localhost:8000/v1/embeddings/refresh
```

**Option C: APScheduler (In-app)**
```python
# app/services/scheduler.py
from apscheduler.schedulers.asyncio import AsyncIOScheduler

scheduler = AsyncIOScheduler()

@scheduler.scheduled_job('cron', day_of_week='mon', hour=0, minute=0)
async def refresh_embeddings():
    await scraper_service.refresh_all()

scheduler.start()
```

### 6.2 Monitoring & Alerting

**Endpoint:** `POST /v1/embeddings/status`

Track:
- Last sync timestamp
- Success/failure status
- New articles processed
- Embedding generation latency
- Vector DB connection health

**Alert Conditions:**
- No new articles for 2+ weeks
- Embedding API errors
- Vector DB unavailable
- CRON job timeout

---

## 7. Configuration & Environment Variables

```bash
# .env / settings.py

# RAG Configuration
RAG_ENABLED=true
RAG_VECTOR_DB_TYPE="pinecone"  # or "milvus"
RAG_VECTOR_DB_URL="https://api.pinecone.io"
RAG_VECTOR_DB_KEY="${PINECONE_API_KEY}"
RAG_INDEX_NAME="agripredict-prod"
RAG_EMBEDDING_MODEL="text-embedding-3-small"
RAG_EMBEDDING_API_KEY="${OPENAI_API_KEY}"
RAG_CHUNK_SIZE=500  # tokens
RAG_CHUNK_OVERLAP=50
RAG_RECENCY_WEIGHT=0.3  # 0-1, higher = prefer recent
RAG_TOP_K_DEFAULT=5

# Scraper Configuration
SCRAPER_MUNDUS_AGRI_EMAIL="${MUNDUS_AGRI_EMAIL}"
SCRAPER_MUNDUS_AGRI_PASSWORD="${MUNDUS_AGRI_PASSWORD}"
SCRAPER_BATCH_SIZE=10
SCRAPER_TIMEOUT_SECONDS=300

# Admin Token for CRON jobs
BACKEND_ADMIN_TOKEN="${SECURE_TOKEN}"

# Feature Flags
RAG_SEARCH_ENABLED=true
RAG_INDEXING_ENABLED=true
```

---

## 8. Security & Privacy

### 8.1 Access Control

- **RAG Search:** Available to all authenticated users
- **RAG Refresh:** Protected by admin token (CRON only)
- **Embedding API Keys:** Stored in secure environment variables
- **Vector DB:** Private namespaces per environment (prod/staging/dev)

### 8.2 Data Handling

- Articles are public (from mundus-agri.eu)
- No PII in embeddings
- Vector embeddings discarded after vector DB sync (disk cleanup)
- MongoDB backups follow existing policy

---

## 9. Performance Metrics & SLOs

| Metric | Target | Notes |
|--------|--------|-------|
| Search latency (p99) | <500ms | Query embed + vector search + ranking |
| Indexing throughput | 100+ articles/hour | 4 chunks/article → 400 chunks/hour |
| Vector DB uptime | 99.9% | Depends on chosen vendor |
| Embedding API success rate | >99% | With retry logic |
| Weekly sync duration | <5 minutes | End-to-end scrape + embed + index |
| UI toggle responsiveness | <100ms | Frontend toggle |

---

## 10. Testing Strategy

### 10.1 Unit Tests

- `test_chunking_service.py`: Verify chunking logic
- `test_embedding_service.py`: Mock OpenAI API
- `test_rag_engine.py`: Mock vector DB, verify retrieval ranking

### 10.2 Integration Tests

- `test_chat_with_rag.py`: Full chat flow with RAG enabled
- `test_refresh_endpoint.py`: Mock scraper, verify indexing
- `test_recency_bias.py`: Verify recent articles ranked higher

### 10.3 Load Tests

- Simulate 100 concurrent RAG searches
- Benchmark embedding generation at scale
- Vector DB query performance under load

### 10.4 Functional Tests (Manual)

1. Toggle RAG on/off in chat UI
2. Verify retrieved articles are relevant
3. Check scraped articles appear in RAG results within 1 week
4. Validate date parsing and recency ranking
5. Test error handling (API failures, malformed articles)

---

## 11. Implementation Phases

### Phase 1: Foundation (Week 1)
- [ ] Set up MongoDB collections (articles_index, embedding_metadata)
- [ ] Implement chunking service
- [ ] Create RAGEngine class with mock vector DB (cosine similarity)
- [ ] Add `/embeddings/search` debug endpoint
- [ ] Basic unit tests

### Phase 2: Vector Integration (Week 2)
- [ ] Choose vector DB (Pinecone vs Milvus)
- [ ] Implement embedding API integration (OpenAI)
- [ ] Update RAGEngine to use real vector DB
- [ ] Implement recency weighting in ranking
- [ ] Integration tests

### Phase 3: Scraper Pipeline (Week 3)
- [ ] Implement ScraperService (use existing run_bulk.py pattern)
- [ ] Create `/embeddings/refresh` endpoint
- [ ] Batch embedding generation
- [ ] Incremental indexing logic
- [ ] Error handling & retries
- [ ] Monitoring endpoints (`/embeddings/status`)

### Phase 4: Chat Integration (Week 4)
- [ ] Modify chat endpoint to support `use_rag` parameter
- [ ] Update agent graph to accept RAG context
- [ ] Implement RAG results streaming in chat
- [ ] Frontend: Add RAG toggle button
- [ ] Frontend: Display retrieved articles panel
- [ ] End-to-end testing

### Phase 5: Production Deployment (Week 5)
- [ ] CRON job setup
- [ ] Alerting & monitoring
- [ ] Load testing
- [ ] Documentation
- [ ] User training

---

## 12. Success Criteria

✅ **MVP Success:**
1. RAG toggle works in chat UI
2. Retrieved articles are relevant (manual spot check)
3. Recency bias works (recent articles ranked higher)
4. Weekly sync processes new articles without errors
5. Search latency <500ms
6. No data loss or corruption

✅ **Production Ready:**
1. 99.9% uptime of RAG services
2. Automated monitoring & alerting
3. Load test passed (100 concurrent users)
4. User feedback on relevance > 4/5
5. Documentation complete
6. Team trained & self-sufficient

---

## 13. Future Enhancements (Post-MVP)

1. **Multi-modal RAG:** Include images from articles
2. **Real-time streaming:** Use WebSockets for live market updates
3. **Feedback loop:** Track which retrieved articles users found helpful
4. **Advanced filtering:** RAG + temporal + commodity filters
5. **Cross-commodity analysis:** Link related market movements
6. **Semantic caching:** Cache embeddings of common queries
7. **Hybrid search:** BM25 + vector search (keyword + semantic)
8. **Fine-tuned embeddings:** Domain-specific embedding model

---

## 14. Appendix: Directory Structure

```
AGRIPREDICT_BACKEND/
├── app/
│   ├── api/
│   │   ├── endpoints.py          [MODIFY: Add RAG to /chat]
│   │   └── api.py                [MODIFY: Register RAG routes]
│   ├── agents/
│   │   ├── graph.py              [MODIFY: Accept rag_context]
│   │   └── state.py              [MODIFY: Add rag_context field]
│   ├── engines/
│   │   ├── rag_engine.py          [NEW]
│   │   └── ...
│   ├── services/
│   │   ├── scraper_service.py     [NEW]
│   │   ├── chunking_service.py    [NEW]
│   │   ├── embedding_service.py   [NEW]
│   │   └── scheduler.py           [NEW]
│   ├── db/
│   │   └── session.py             [MODIFY: Add RAG collections]
│   ├── schemas/
│   │   └── rag.py                 [NEW: RAG schemas]
│   ├── core/
│   │   └── config.py              [MODIFY: Add RAG env vars]
│   └── main.py
├── tests/
│   ├── test_rag_engine.py         [NEW]
│   ├── test_chunking_service.py   [NEW]
│   ├── test_embedding_service.py  [NEW]
│   └── test_scraper_service.py    [NEW]
└── requirements.txt               [ADD: pinecone, openai]

NCDEX/
├── spices.json
├── oilseeds.json
└── run_bulk.py                    [REFERENCE: Existing scraper]
```

---

## 15. References & Dependencies

**Libraries:**
```
openai==1.x                    # Embedding API
pinecone-client==3.x           # Vector DB (if chosen)
pymongo==4.x                   # MongoDB
tiktoken==0.x                  # Token counting for chunking
apscheduler==3.x               # CRON scheduling (optional)
beautifulsoup4==4.x            # Article parsing
playwright==1.x                # Browser automation (existing)
```

**External Services:**
- OpenAI API (embeddings)
- Pinecone (vector DB) or self-hosted Milvus
- Mundus Agri (scraping target)
- MongoDB (existing)

---

**Document prepared for:** Team review and implementation planning
**Next step:** Review feedback, freeze spec, begin Phase 1 implementation

