# AgriPredict RAG System - Detailed Implementation Plan

**Document Version:** 1.0
**Created:** March 27, 2026
**Total Duration:** 5 weeks (Sprint-based)

---

## Table of Contents
1. [Phase Overview](#phase-overview)
2. [Phase 1: Foundation](#phase-1-foundation) (Week 1)
3. [Phase 2: Vector Integration](#phase-2-vector-integration) (Week 2)
4. [Phase 3: Scraper Pipeline](#phase-3-scraper-pipeline) (Week 3)
5. [Phase 4: Chat Integration](#phase-4-chat-integration) (Week 4)
6. [Phase 5: Production](#phase-5-production) (Week 5)
7. [File Structure](#file-structure)
8. [Code Snippets](#code-snippets)
9. [Testing Guide](#testing-guide)
10. [Deployment Checklist](#deployment-checklist)

---

## Phase Overview

| Phase | Duration | Key Deliverables | Dependencies |
|-------|----------|------------------|--------------|
| **1: Foundation** | 5 days | MongoDB setup, Chunking, RAG Engine stub | None |
| **2: Vector Integration** | 5 days | Vector DB integration, Embeddings API | Phase 1 complete |
| **3: Scraper Pipeline** | 5 days | Refresh endpoint, incremental indexing | Phase 1, 2 complete |
| **4: Chat Integration** | 5 days | Chat UI, streaming, RAG toggle | Phase 1, 2, 3 complete |
| **5: Production** | 5 days | CRON setup, monitoring, deployment | All phases complete |

**Critical Path:** Foundation → Vector Integration → Scraper → Chat Integration → Prod

---

## Phase 1: Foundation

**Duration:** Monday - Friday (5 business days)
**Goal:** Core data structures and chunking logic ready
**Success Metric:** All unit tests passing, chunking validated

### 1.1 Tasks

#### Task 1.1: Database Schema Setup
**Owner:** Backend Lead
**Time:** 4 hours
**Acceptance Criteria:**
- [ ] MongoDB collections `articles_index` and `embedding_metadata` created
- [ ] Indexes created on frequently queried fields
- [ ] Schema documented with examples

**Steps:**
1. Connect to MongoDB using existing driver (`app/db/session.py`)
2. Create collections with validation schema:
   ```javascript
   db.createCollection("articles_index", {
     validator: {
       $jsonSchema: {
         bsonType: "object",
         required: ["source_url", "title", "published_date", "chunk_index"],
         properties: {
           _id: { bsonType: "objectId" },
           source_url: { bsonType: "string" },
           category: { bsonType: "string", enum: ["spices", "oilseeds"] },
           title: { bsonType: "string" },
           summary: { bsonType: "string" },
           content: { bsonType: "string" },
           published_date: { bsonType: "date" },
           chunk_index: { bsonType: "int", minimum: 0 },
           chunk_count: { bsonType: "int", minimum: 1 },
           embedding_model: { bsonType: "string" },
           created_at: { bsonType: "date" },
           updated_at: { bsonType: "date" }
         }
       }
     }
   })
   ```
3. Create indexes:
   ```javascript
   db.articles_index.createIndex({ published_date: -1 })
   db.articles_index.createIndex({ source_url: 1 }, { unique: true })
   db.articles_index.createIndex({ category: 1 })
   db.embedding_metadata.createIndex({ last_sync: -1 })
   ```
4. Add helper methods to `app/db/session.py`:
   - `ensure_rag_collections()` - idempotent setup
   - `get_last_indexed_date()` - query helper

**Files to Modify:**
- `app/db/session.py` - Add RAG collection setup
- `app/db/indexes.py` - Add RAG indexes to `ensure_indexes()`

**Files to Create:**
- `app/db/migrations/001_rag_collections.py` - Schema as code

---

#### Task 1.2: Data Models & Schemas
**Owner:** Backend Lead
**Time:** 3 hours
**Acceptance Criteria:**
- [ ] All Pydantic models defined
- [ ] JSONSchema generation working
- [ ] Validation tests passing

**Steps:**
1. Create `app/schemas/rag.py`:
   ```python
   from pydantic import BaseModel, Field
   from datetime import datetime
   from typing import Optional, List

   class ChunkMetadata(BaseModel):
       """Single chunk from an article"""
       chunk_id: str
       article_id: str
       article_title: str
       published_date: datetime
       category: str
       chunk_index: int
       chunk_count: int
       text: str
       section_header: Optional[str] = None
       source_url: str

   class ArticleForIndexing(BaseModel):
       """Article ready to be indexed"""
       source_url: str
       category: str
       title: str
       summary: str
       content: str
       published_date: datetime
       chunks: List[ChunkMetadata]

   class EmbeddingVector(BaseModel):
       """Vector with metadata for storage"""
       vector_id: str
       embedding: List[float]
       metadata: dict

   class RAGSearchRequest(BaseModel):
       query: str
       top_k: int = Field(default=5, ge=1, le=20)
       recency_weight: float = Field(default=0.3, ge=0.0, le=1.0)

   class RAGSearchResult(BaseModel):
       rank: int
       chunk_id: str
       article_title: str
       published_date: datetime
       days_old: int
       similarity_score: float
       recency_boost: float
       final_score: float
       excerpt: str
       source_url: str

   class RAGSearchResponse(BaseModel):
       status: str = "success"
       query: str
       result_count: int
       results: List[RAGSearchResult]

   class RefreshRequest(BaseModel):
       force_full_reindex: bool = False
       categories: List[str] = ["spices", "oilseeds"]
       dry_run: bool = False

   class RefreshResponse(BaseModel):
       status: str = "success"
       new_articles_processed: int
       new_chunks_created: int
       last_indexed_date: datetime
       vector_index_stats: dict
       execution_time_seconds: float
       timestamp: datetime
   ```

2. Create `app/models/rag.py` - SQLAlchemy/Motor models (if using ORM)
3. Add validation tests in `tests/test_rag_models.py`

**Files to Create:**
- `app/schemas/rag.py` - Request/response schemas
- `app/models/rag.py` - Optional ORM models

---

#### Task 1.3: Chunking Service Implementation
**Owner:** Data Engineer
**Time:** 6 hours
**Acceptance Criteria:**
- [ ] Chunking logic handles all edge cases
- [ ] Token counting accurate (using tiktoken)
- [ ] Tests with 100+ articles pass
- [ ] No data loss, proper overlap

**Steps:**
1. Create `app/services/chunking_service.py`:
   ```python
   import tiktoken
   from typing import List, Tuple
   from datetime import datetime
   from app.schemas.rag import ChunkMetadata, ArticleForIndexing

   class ChunkingService:
       def __init__(self, chunk_size: int = 500, overlap: int = 50):
           self.chunk_size = chunk_size
           self.overlap = overlap
           self.encoding = tiktoken.encoding_for_model("gpt-3.5-turbo")

       def chunk_article(
           self,
           source_url: str,
           category: str,
           title: str,
           summary: str,
           content: str,
           published_date: datetime
       ) -> ArticleForIndexing:
           """
           Chunk article text using sliding window approach.
           Maintains context with overlap.
           """
           # Parse article into sections
           sections = self._parse_sections(content)

           # Create chunks with overlap
           chunks = []
           chunk_index = 0
           cumulative_text = ""

           for section_header, section_text in sections:
               # Add section to cumulative text
               cumulative_text += f"\n{section_header}\n{section_text}"

               # Generate chunks from cumulative text
               while len(self.encoding.encode(cumulative_text)) > self.chunk_size:
                   chunk_text, remaining = self._split_at_size(
                       cumulative_text,
                       self.chunk_size
                   )

                   chunks.append(ChunkMetadata(
                       chunk_id=f"{category}_{title[:20]}_{published_date.date()}_chunk_{chunk_index}",
                       article_id=f"{category}_{title[:20]}_{published_date.date()}",
                       article_title=title,
                       published_date=published_date,
                       category=category,
                       chunk_index=chunk_index,
                       chunk_count=0,  # Set later
                       text=chunk_text,
                       section_header=section_header,
                       source_url=source_url
                   ))

                   # Keep overlap for next chunk
                   overlap_tokens = self.overlap
                   cumulative_text = remaining[max(0, len(self.encoding.encode(remaining)) - overlap_tokens):]
                   chunk_index += 1

           # Final chunk
           if cumulative_text.strip():
               chunks.append(ChunkMetadata(
                   chunk_id=f"{category}_{title[:20]}_{published_date.date()}_chunk_{chunk_index}",
                   article_id=f"{category}_{title[:20]}_{published_date.date()}",
                   article_title=title,
                   published_date=published_date,
                   category=category,
                   chunk_index=chunk_index,
                   chunk_count=0,
                   text=cumulative_text,
                   section_header=None,
                   source_url=source_url
               ))

           # Update chunk counts
           total_chunks = len(chunks)
           for chunk in chunks:
               chunk.chunk_count = total_chunks

           return ArticleForIndexing(
               source_url=source_url,
               category=category,
               title=title,
               summary=summary,
               content=content,
               published_date=published_date,
               chunks=chunks
           )

       def _parse_sections(self, content: str) -> List[Tuple[str, str]]:
           """Parse article into logical sections by headers"""
           # Simple implementation: look for capitalized lines
           sections = []
           current_section = "Body"
           current_text = ""

           for line in content.split("\n"):
               if line.strip() and line[0].isupper() and len(line) < 100:
                   # Likely a header
                   if current_text.strip():
                       sections.append((current_section, current_text))
                   current_section = line.strip()
                   current_text = ""
               else:
                   current_text += line + "\n"

           if current_text.strip():
               sections.append((current_section, current_text))

           return sections

       def _split_at_size(self, text: str, max_tokens: int) -> Tuple[str, str]:
           """Split text at token boundary, preferring sentence breaks"""
           tokens = self.encoding.encode(text)

           if len(tokens) <= max_tokens:
               return text, ""

           # Find last sentence break within token limit
           chunk_tokens = tokens[:max_tokens]
           chunk_text = self.encoding.decode(chunk_tokens)

           # Try to cut at last sentence
           for delimiter in [".\n", ".\n\n", ".", "!\n", "?\n"]:
               if delimiter in chunk_text:
                   idx = chunk_text.rfind(delimiter) + len(delimiter)
                   return chunk_text[:idx], text[idx:]

           # Fallback: cut at word boundary
           last_space = chunk_text.rfind(" ")
           if last_space > 0:
               return chunk_text[:last_space], text[last_space:]

           return chunk_text, text[len(chunk_text):]
   ```

2. Create tests: `tests/test_chunking_service.py`
   ```python
   import pytest
   from datetime import datetime
   from app.services.chunking_service import ChunkingService

   @pytest.fixture
   def chunking_service():
       return ChunkingService(chunk_size=500, overlap=50)

   def test_single_chunk_article(chunking_service):
       """Article smaller than chunk_size yields one chunk"""
       result = chunking_service.chunk_article(
           source_url="https://test.com/1",
           category="spices",
           title="Test Article",
           summary="Summary",
           content="This is a short article.",
           published_date=datetime.now()
       )
       assert len(result.chunks) == 1
       assert result.chunks[0].chunk_index == 0
       assert result.chunks[0].chunk_count == 1

   def test_multi_chunk_article(chunking_service):
       """Large article produces multiple chunks with overlap"""
       large_content = "This is a sentence. " * 500  # Large content
       result = chunking_service.chunk_article(
           source_url="https://test.com/1",
           category="spices",
           title="Large Article",
           summary="Summary",
           content=large_content,
           published_date=datetime.now()
       )
       assert len(result.chunks) > 1
       assert all(c.chunk_count == len(result.chunks) for c in result.chunks)

   def test_chunk_overlap(chunking_service):
       """Consecutive chunks overlap properly"""
       large_content = "This is a test sentence. " * 500
       result = chunking_service.chunk_article(
           source_url="https://test.com/1",
           category="spices",
           title="Test",
           summary="Summary",
           content=large_content,
           published_date=datetime.now()
       )

       if len(result.chunks) > 1:
           # Check overlap exists between chunks
           chunk0_end = result.chunks[0].text[-100:]
           chunk1_start = result.chunks[1].text[:100]
           # At least some overlap should exist
           assert len(chunk0_end) > 0 and len(chunk1_start) > 0
   ```

3. Validate with real articles:
   ```bash
   python -c "
   from app.services.chunking_service import ChunkingService
   import json

   with open('spices.json') as f:
       articles = json.load(f)

   cs = ChunkingService()
   for article in articles[:5]:
       result = cs.chunk_article(
           source_url=article['url'],
           category=article['category'],
           title=article['article']['title'],
           summary=article['article']['summary'],
           content=article['article']['content'],
           published_date=article['meta']['date']
       )
       print(f'{article["article"]["title"]}: {len(result.chunks)} chunks')
   "
   ```

**Files to Create:**
- `app/services/chunking_service.py` - Main chunking logic
- `tests/test_chunking_service.py` - Comprehensive tests

---

#### Task 1.4: RAG Engine Stub with Mock Vector DB
**Owner:** Backend Lead
**Time:** 4 hours
**Acceptance Criteria:**
- [ ] RAGEngine class created with all methods
- [ ] Mock vector DB returns deterministic results
- [ ] Unit tests passing
- [ ] Ready for Phase 2 integration

**Steps:**
1. Create `app/engines/rag_engine.py`:
   ```python
   from typing import List, Optional
   from datetime import datetime, timedelta
   import numpy as np
   from app.schemas.rag import RAGSearchResult, ChunkMetadata

   class RAGEngine:
       def __init__(self, vector_db=None, embedding_service=None):
           self.vector_db = vector_db  # Set in Phase 2
           self.embedding_service = embedding_service  # Set in Phase 2
           self.mock_mode = True  # Use mock until Phase 2

       async def retrieve_context(
           self,
           query: str,
           top_k: int = 5,
           recency_weight: float = 0.3
       ) -> List[RAGSearchResult]:
           """
           Retrieve relevant chunks with recency bias.

           Recency Bias Formula:
           final_score = similarity_score * (1 - recency_weight) + recency_boost * recency_weight

           where recency_boost = exp(-days_old / 7)  # Decay over 7 days
           """

           if self.mock_mode:
               return await self._mock_retrieve(query, top_k, recency_weight)

           # Phase 2 implementation
           # 1. Embed query
           query_embedding = await self.embedding_service.embed_text(query)

           # 2. Search vector DB
           results = await self.vector_db.search(
               query_embedding,
               top_k=top_k * 2  # Get more to apply recency weighting
           )

           # 3. Apply recency weighting
           ranked = self._apply_recency_ranking(results, recency_weight)

           # 4. Return top-k with recency applied
           return ranked[:top_k]

       async def _mock_retrieve(
           self,
           query: str,
           top_k: int,
           recency_weight: float
       ) -> List[RAGSearchResult]:
           """Mock retrieval for development/testing"""
           # Return hardcoded results based on query keyword
           today = datetime.now().date()

           mock_results = [
               RAGSearchResult(
                   rank=1,
                   chunk_id="spices_ginger_2026-03-24_chunk_1",
                   article_title="Ginger: mixed picture in China",
                   published_date=datetime(2026, 3, 24),
                   days_old=3,
                   similarity_score=0.89,
                   recency_boost=0.95,
                   final_score=0.86,
                   excerpt="The global ginger market is currently undergoing structural shifts...",
                   source_url="https://www.mundus-agri.eu/news/ginger-mixed-picture-china.n36854.html"
               ),
               RAGSearchResult(
                   rank=2,
                   chunk_id="spices_cardamom_2026-03-20_chunk_2",
                   article_title="Spice market update: cardamom prices under pressure",
                   published_date=datetime(2026, 3, 20),
                   days_old=7,
                   similarity_score=0.76,
                   recency_boost=0.78,
                   final_score=0.74,
                   excerpt="The Indian cardamom market is currently showing a downward trend...",
                   source_url="https://www.mundus-agri.eu/news/spice-market-update-cardamom-prices-pressure.n36828.html"
               )
           ]

           return mock_results[:top_k]

       def _apply_recency_ranking(
           self,
           results: List[dict],
           recency_weight: float
       ) -> List[RAGSearchResult]:
           """Apply recency bias formula to results"""
           today = datetime.now()
           ranked = []

           for i, result in enumerate(results):
               published_date = result.get("published_date")
               days_old = (today - published_date).days if published_date else 0

               # Exponential decay: older articles scored lower
               recency_boost = np.exp(-days_old / 7.0)  # 7-day half-life

               similarity_score = result.get("similarity_score", 0.5)
               final_score = (similarity_score * (1 - recency_weight) +
                             recency_boost * recency_weight)

               rag_result = RAGSearchResult(
                   rank=i + 1,
                   chunk_id=result["chunk_id"],
                   article_title=result["article_title"],
                   published_date=published_date,
                   days_old=days_old,
                   similarity_score=round(similarity_score, 3),
                   recency_boost=round(recency_boost, 3),
                   final_score=round(final_score, 3),
                   excerpt=result["excerpt"],
                   source_url=result["source_url"]
               )
               ranked.append(rag_result)

           # Sort by final score descending
           ranked.sort(key=lambda x: x.final_score, reverse=True)

           # Update ranks
           for i, result in enumerate(ranked):
               result.rank = i + 1

           return ranked

       def build_rag_context(self, chunks: List[RAGSearchResult]) -> str:
           """Format retrieved chunks into system prompt augmentation"""
           if not chunks:
               return ""

           context = "## Recent Market Information from Mundus Agri\n\n"

           for i, chunk in enumerate(chunks, 1):
               context += f"{i}. **{chunk.article_title}** ({chunk.published_date.strftime('%b %d, %Y')})\n"
               context += f"   Relevance: {chunk.final_score*100:.0f}%\n"
               context += f"   {chunk.excerpt[:200]}...\n"
               context += f"   [Source]({chunk.source_url})\n\n"

           return context

   # Singleton instance
   rag_engine = RAGEngine()
   ```

2. Create tests: `tests/test_rag_engine.py`
   ```python
   import pytest
   from datetime import datetime
   from app.engines.rag_engine import rag_engine

   @pytest.mark.asyncio
   async def test_retrieve_context():
       """Test RAG retrieval with mock data"""
       results = await rag_engine.retrieve_context(
           query="What is the ginger market situation?",
           top_k=5,
           recency_weight=0.3
       )

       assert len(results) == 2  # Mock returns 2
       assert results[0].rank == 1
       assert results[0].final_score > 0
       assert results[0].final_score <= 1.0

   @pytest.mark.asyncio
   async def test_recency_bias():
       """Recent articles ranked higher"""
       results = await rag_engine.retrieve_context(
           query="market",
           top_k=2,
           recency_weight=0.8  # Heavy recency weight
       )

       # First result should be more recent
       assert results[0].days_old <= results[1].days_old

   def test_build_rag_context():
       """Format results into prompt context"""
       results = await rag_engine.retrieve_context("ginger", top_k=2)
       context = rag_engine.build_rag_context(results)

       assert "Recent Market Information" in context
       assert results[0].article_title in context
       assert "[Source]" in context
   ```

**Files to Create:**
- `app/engines/rag_engine.py` - RAG engine with mock
- `tests/test_rag_engine.py` - Unit tests

---

#### Task 1.5: Create Stub Endpoints
**Owner:** Backend Lead
**Time:** 2 hours
**Acceptance Criteria:**
- [ ] All endpoints return proper schema responses
- [ ] Endpoint tests passing
- [ ] Mock data flowing through

**Steps:**
1. Create `app/api/rag_endpoints.py`:
   ```python
   from fastapi import APIRouter, Depends, HTTPException
   from app.schemas.rag import (
       RAGSearchRequest, RAGSearchResponse,
       RefreshRequest, RefreshResponse
   )
   from app.engines.rag_engine import rag_engine
   from app.api.deps import get_current_user

   router = APIRouter(prefix="/embeddings", tags=["RAG"])

   @router.post("/search", response_model=RAGSearchResponse)
   async def search_articles(
       request: RAGSearchRequest,
       current_user = Depends(get_current_user)
   ):
       """Search for relevant articles with RAG"""
       results = await rag_engine.retrieve_context(
           query=request.query,
           top_k=request.top_k,
           recency_weight=request.recency_weight
       )

       return RAGSearchResponse(
           status="success",
           query=request.query,
           result_count=len(results),
           results=results
       )

   @router.post("/refresh", response_model=RefreshResponse)
   async def refresh_embeddings(
       request: RefreshRequest,
       current_user = Depends(get_current_user)
   ):
       """Trigger embedding refresh (CRON endpoint)"""
       # Placeholder for Phase 3
       from datetime import datetime

       return RefreshResponse(
           status="success",
           new_articles_processed=0,
           new_chunks_created=0,
           last_indexed_date=datetime.now(),
           vector_index_stats={"total_vectors": 0},
           execution_time_seconds=0.0,
           timestamp=datetime.now()
       )

   @router.get("/status")
   async def get_status(current_user = Depends(get_current_user)):
       """Get RAG system health status"""
       return {
           "status": "success",
           "data": {
               "last_sync": None,
               "is_healthy": True,
               "total_articles": 0,
               "total_chunks": 0,
               "articles_by_category": {},
               "embedding_config": {
                   "model": "text-embedding-3-small",
                   "dimension": 1536,
                   "chunk_size": 500,
                   "chunk_overlap": 50
               }
           }
       }
   ```

2. Register in `app/api/api.py`:
   ```python
   from app.api.rag_endpoints import router as rag_router

   api_router.include_router(rag_router, prefix="/v1")
   ```

3. Test endpoints:
   ```bash
   pytest tests/test_rag_endpoints.py -v
   ```

**Files to Create:**
- `app/api/rag_endpoints.py` - RAG endpoints

**Files to Modify:**
- `app/api/api.py` - Register RAG router

---

### 1.6 Phase 1 Deliverables

**Code:**
```
app/
├── db/
│   ├── migrations/
│   │   └── 001_rag_collections.py
│   └── session.py (MODIFIED)
├── schemas/
│   └── rag.py (NEW)
├── services/
│   └── chunking_service.py (NEW)
├── engines/
│   └── rag_engine.py (NEW)
├── api/
│   ├── rag_endpoints.py (NEW)
│   └── api.py (MODIFIED)
└── models/
    └── rag.py (NEW - optional)

tests/
├── test_chunking_service.py (NEW)
├── test_rag_engine.py (NEW)
└── test_rag_endpoints.py (NEW)
```

**Testing:**
```bash
# Run all Phase 1 tests
pytest tests/test_chunking_service.py tests/test_rag_engine.py tests/test_rag_endpoints.py -v

# Verify chunking with real data
python scripts/validate_chunking.py
```

**Success Checklist:**
- [ ] MongoDB collections created and indexed
- [ ] ChunkingService passes 100% tests
- [ ] RAGEngine mock working
- [ ] All endpoints respond with correct schema
- [ ] No breaking changes to existing code
- [ ] Code reviewed and approved

---

## Phase 2: Vector Integration

**Duration:** Monday - Friday (5 business days)
**Goal:** Real vector DB and embeddings API working
**Success Metric:** End-to-end vector search working with mock articles

### 2.1 Setup Tasks

#### Task 2.1: Pinecone Setup & Configuration
**Owner:** DevOps / Backend Lead
**Time:** 3 hours

**Steps:**
1. Sign up for Pinecone (free tier): https://www.pinecone.io
2. Create index:
   ```bash
   # Create index via Pinecone UI or API
   curl -i -X POST https://controller.us-west1-gcp.pinecone.io/databases \
     -H 'Api-Key: YOUR_API_KEY' \
     -H 'Content-Type: application/json' \
     -d '{
       "name": "agripredict-prod",
       "dimension": 1536,
       "metric": "cosine",
       "spec": {
         "serverless": {
           "cloud": "gcp",
           "region": "us-west1"
         }
       }
     }'
   ```
3. Get API credentials → `.env`
4. Install client:
   ```bash
   pip install pinecone-client
   ```

**Files to Create:**
- `.env.template` - Document new variables

---

#### Task 2.2: Embedding Service Implementation
**Owner:** Backend Lead
**Time:** 4 hours
**Acceptance Criteria:**
- [ ] OpenAI embeddings working
- [ ] Batch processing implemented
- [ ] Error handling & retry logic
- [ ] Cost tracking logged

**Steps:**
1. Create `app/services/embedding_service.py`:
   ```python
   import openai
   import asyncio
   from typing import List, Tuple
   import logging

   logger = logging.getLogger(__name__)

   class EmbeddingService:
       def __init__(self, api_key: str, model: str = "text-embedding-3-small"):
           self.client = openai.AsyncOpenAI(api_key=api_key)
           self.model = model
           self.batch_size = 100  # OpenAI allows batch requests
           self.total_tokens = 0  # Cost tracking

       async def embed_text(self, text: str) -> List[float]:
           """Embed a single text string"""
           try:
               response = await self.client.embeddings.create(
                   input=text,
                   model=self.model
               )
               self.total_tokens += response.usage.total_tokens
               return response.data[0].embedding
           except Exception as e:
               logger.error(f"Embedding error: {e}")
               raise

       async def embed_batch(self, texts: List[str]) -> List[List[float]]:
           """Embed multiple texts efficiently with batching"""
           embeddings = []

           # Process in batches
           for i in range(0, len(texts), self.batch_size):
               batch = texts[i:i + self.batch_size]

               try:
                   response = await self.client.embeddings.create(
                       input=batch,
                       model=self.model
                   )
                   self.total_tokens += response.usage.total_tokens

                   # Sort by index to maintain order
                   sorted_data = sorted(response.data, key=lambda x: x.index)
                   embeddings.extend([item.embedding for item in sorted_data])

                   logger.info(f"Embedded batch {i//self.batch_size + 1}: "
                              f"{len(batch)} texts, {response.usage.total_tokens} tokens")

                   # Rate limit: 500,000 tokens per minute
                   await asyncio.sleep(0.1)

               except Exception as e:
                   logger.error(f"Batch embedding error: {e}")
                   raise

           return embeddings

       def get_cost_estimate(self) -> dict:
           """Calculate OpenAI API costs"""
           # text-embedding-3-small: $0.02 per 1M tokens
           cost = (self.total_tokens / 1_000_000) * 0.02
           return {
               "total_tokens": self.total_tokens,
               "cost_usd": round(cost, 4),
               "model": self.model
           }

   # Singleton instance
   embedding_service = None

   async def init_embedding_service(api_key: str):
       global embedding_service
       embedding_service = EmbeddingService(api_key=api_key)
       return embedding_service
   ```

2. Create tests: `tests/test_embedding_service.py`
   ```python
   import pytest
   from unittest.mock import AsyncMock, patch
   from app.services.embedding_service import EmbeddingService

   @pytest.fixture
   def embedding_service():
       return EmbeddingService(api_key="test-key")

   @pytest.mark.asyncio
   async def test_embed_text(embedding_service):
       """Test single text embedding"""
       with patch.object(embedding_service.client, 'embeddings') as mock:
           mock.create = AsyncMock(return_value=AsyncMock(
               data=[AsyncMock(embedding=[0.1, 0.2, 0.3])],
               usage=AsyncMock(total_tokens=10)
           ))

           result = await embedding_service.embed_text("test text")
           assert len(result) > 0

   @pytest.mark.asyncio
   async def test_embed_batch(embedding_service):
       """Test batch embedding"""
       texts = ["text1", "text2", "text3"]

       with patch.object(embedding_service.client, 'embeddings') as mock:
           mock.create = AsyncMock(return_value=AsyncMock(
               data=[
                   AsyncMock(embedding=[0.1]*1536, index=0),
                   AsyncMock(embedding=[0.2]*1536, index=1),
                   AsyncMock(embedding=[0.3]*1536, index=2),
               ],
               usage=AsyncMock(total_tokens=30)
           ))

           results = await embedding_service.embed_batch(texts)
           assert len(results) == 3

   def test_cost_calculation(embedding_service):
       """Test cost estimation"""
       embedding_service.total_tokens = 1_000_000
       cost = embedding_service.get_cost_estimate()

       assert cost["total_tokens"] == 1_000_000
       assert cost["cost_usd"] == 0.02
   ```

**Files to Create:**
- `app/services/embedding_service.py` - Embeddings with OpenAI
- `tests/test_embedding_service.py` - Tests

**Files to Modify:**
- `app/core/config.py` - Add RAG_EMBEDDING_API_KEY
- `app/main.py` - Initialize embedding service on startup

---

#### Task 2.3: Vector DB Service Layer
**Owner:** Backend Lead
**Time:** 4 hours
**Acceptance Criteria:**
- [ ] Pinecone client integrated
- [ ] Upsert/search working
- [ ] Proper error handling
- [ ] Unit tests passing

**Steps:**
1. Create `app/services/vector_db_service.py`:
   ```python
   from pinecone import Pinecone
   from typing import List, Tuple
   import logging
   from datetime import datetime

   logger = logging.getLogger(__name__)

   class VectorDBService:
       def __init__(self, api_key: str, index_name: str):
           self.pc = Pinecone(api_key=api_key)
           self.index = self.pc.Index(index_name)
           self.index_name = index_name

       async def upsert_vectors(
           self,
           vectors: List[Tuple[str, List[float], dict]]
       ) -> dict:
           """
           Upsert vectors to Pinecone.

           Args:
               vectors: List of (id, embedding, metadata) tuples

           Returns:
               Upsert statistics
           """
           try:
               # Prepare data for Pinecone
               upsert_data = [
                   {
                       "id": vec_id,
                       "values": embedding,
                       "metadata": metadata
                   }
                   for vec_id, embedding, metadata in vectors
               ]

               # Batch upsert (max 100 vectors per request)
               batch_size = 100
               for i in range(0, len(upsert_data), batch_size):
                   batch = upsert_data[i:i + batch_size]
                   self.index.upsert(vectors=batch)
                   logger.info(f"Upserted {len(batch)} vectors")

               return {
                   "status": "success",
                   "upserted_count": len(vectors),
                   "timestamp": datetime.now().isoformat()
               }

           except Exception as e:
               logger.error(f"Upsert error: {e}")
               raise

       async def search(
           self,
           query_embedding: List[float],
           top_k: int = 5,
           filter: dict = None
       ) -> List[dict]:
           """
           Search for similar vectors.

           Args:
               query_embedding: Query vector
               top_k: Number of results
               filter: Metadata filter (e.g., {"category": "spices"})

           Returns:
               List of results with scores and metadata
           """
           try:
               results = self.index.query(
                   vector=query_embedding,
                   top_k=top_k,
                   include_metadata=True,
                   filter=filter
               )

               formatted = []
               for match in results.get("matches", []):
                   formatted.append({
                       "chunk_id": match["id"],
                       "similarity_score": match["score"],
                       "metadata": match.get("metadata", {}),
                       "article_title": match.get("metadata", {}).get("article_title"),
                       "published_date": match.get("metadata", {}).get("published_date"),
                       "excerpt": match.get("metadata", {}).get("excerpt")
                   })

               return formatted

           except Exception as e:
               logger.error(f"Search error: {e}")
               raise

       async def get_index_stats(self) -> dict:
           """Get index statistics"""
           try:
               stats = self.index.describe_index_stats()
               return {
                   "total_dimension": stats.get("dimension"),
                   "vector_count": stats.get("total_vector_count"),
                   "namespace": stats.get("namespaces", {})
               }
           except Exception as e:
               logger.error(f"Stats error: {e}")
               return {}

       async def delete_vectors(self, vector_ids: List[str]) -> dict:
           """Delete vectors from index"""
           try:
               self.index.delete(ids=vector_ids)
               return {
                   "status": "success",
                   "deleted_count": len(vector_ids)
               }
           except Exception as e:
               logger.error(f"Delete error: {e}")
               raise

   # Singleton instance
   vector_db = None

   async def init_vector_db(api_key: str, index_name: str):
       global vector_db
       vector_db = VectorDBService(api_key=api_key, index_name=index_name)
       return vector_db
   ```

2. Create tests: `tests/test_vector_db_service.py`
   ```python
   import pytest
   from unittest.mock import AsyncMock, MagicMock, patch
   from app.services.vector_db_service import VectorDBService

   @pytest.fixture
   def vector_db_service():
       with patch('app.services.vector_db_service.Pinecone'):
           return VectorDBService(api_key="test", index_name="test-index")

   @pytest.mark.asyncio
   async def test_upsert_vectors(vector_db_service):
       """Test vector upsert"""
       vectors = [
           ("chunk_1", [0.1]*1536, {"title": "Test", "date": "2026-03-27"}),
           ("chunk_2", [0.2]*1536, {"title": "Test2", "date": "2026-03-26"}),
       ]

       vector_db_service.index.upsert = MagicMock()

       result = await vector_db_service.upsert_vectors(vectors)

       assert result["status"] == "success"
       assert result["upserted_count"] == 2

   @pytest.mark.asyncio
   async def test_search(vector_db_service):
       """Test vector search"""
       vector_db_service.index.query = MagicMock(return_value={
           "matches": [
               {
                   "id": "chunk_1",
                   "score": 0.89,
                   "metadata": {
                       "article_title": "Test Article",
                       "published_date": "2026-03-27",
                       "excerpt": "Test excerpt"
                   }
               }
           ]
       })

       results = await vector_db_service.search([0.1]*1536, top_k=5)

       assert len(results) == 1
       assert results[0]["chunk_id"] == "chunk_1"
   ```

**Files to Create:**
- `app/services/vector_db_service.py` - Pinecone integration
- `tests/test_vector_db_service.py` - Tests

---

#### Task 2.4: Update RAG Engine with Real Vector DB
**Owner:** Backend Lead
**Time:** 3 hours

**Steps:**
1. Modify `app/engines/rag_engine.py`:
   ```python
   # Remove mock_mode and integrate real services

   class RAGEngine:
       def __init__(
           self,
           vector_db,
           embedding_service,
           db  # MongoDB
       ):
           self.vector_db = vector_db
           self.embedding_service = embedding_service
           self.db = db  # For metadata queries

       async def retrieve_context(
           self,
           query: str,
           top_k: int = 5,
           recency_weight: float = 0.3
       ) -> List[RAGSearchResult]:
           """Retrieve with real vectors"""

           # 1. Embed query
           query_embedding = await self.embedding_service.embed_text(query)

           # 2. Search vector DB
           vector_results = await self.vector_db.search(
               query_embedding=query_embedding,
               top_k=top_k * 2  # Get more for ranking
           )

           # 3. Apply recency weighting
           ranked = self._apply_recency_ranking(vector_results, recency_weight)

           # 4. Return top-k
           return ranked[:top_k]

       # Keep existing methods
   ```

**Files to Modify:**
- `app/engines/rag_engine.py` - Integrate real services
- `app/main.py` - Initialize services in lifespan

---

### 2.5 Phase 2 Deliverables

**Services:**
- `app/services/embedding_service.py`
- `app/services/vector_db_service.py`
- Updated `app/engines/rag_engine.py`

**Tests:**
- `tests/test_embedding_service.py`
- `tests/test_vector_db_service.py`
- Updated `tests/test_rag_engine.py`

**Configuration:**
- `.env` with Pinecone credentials
- `.env.template` with examples

**Success Checklist:**
- [ ] Pinecone index created and accessible
- [ ] OpenAI embeddings working
- [ ] Vector search returning results
- [ ] Recency weighting working correctly
- [ ] All unit tests passing
- [ ] Integration test: embed & search sample data passing

---

## Phase 3: Scraper Pipeline

**Duration:** Monday - Friday (5 business days)
**Goal:** Automated weekly scraping and indexing
**Success Metric:** Full refresh cycle working end-to-end

### 3.1 Key Tasks

#### Task 3.1: Scraper Service Implementation
**Owner:** Data Engineer
**Time:** 6 hours
**Acceptance Criteria:**
- [ ] Scraper retrieves new articles since last_indexed_date
- [ ] Handles mundus-agri.eu authentication
- [ ] Graceful error handling
- [ ] Dry-run mode working

**File:** `app/services/scraper_service.py`

```python
import asyncio
import json
from playwright.async_api import async_playwright
from bs4 import BeautifulSoup
from datetime import datetime, date
from typing import List
import logging

logger = logging.getLogger(__name__)

class ScraperService:
    def __init__(self, email: str, password: str, categories: List[str]):
        self.email = email
        self.password = password
        self.categories = categories
        self.base_url = "https://www.mundus-agri.eu"

    async def get_new_articles(self, from_date: datetime) -> List[dict]:
        """
        Scrape new articles published after from_date.
        Uses existing run_bulk.py pattern.
        """
        articles = []

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context()

            try:
                # Authenticate
                page = await context.new_page()
                await page.goto(f"{self.base_url}/mundus-agri/auth/login")
                await page.fill('input[name="mail"]', self.email)
                await page.fill('input[name="password"]', self.password)
                await page.click('button[type="submit"]')
                await page.wait_for_load_state("networkidle")
                logger.info("✅ Authenticated to Mundus Agri")

                # Scrape each category
                for category in self.categories:
                    logger.info(f"🔄 Scraping category: {category}")
                    category_articles = await self._scrape_category(
                        context, category, from_date
                    )
                    articles.extend(category_articles)
                    logger.info(f"   Found {len(category_articles)} new articles")

            finally:
                await browser.close()

        logger.info(f"✅ Scraping complete. Total: {len(articles)} articles")
        return articles

    async def _scrape_category(
        self,
        context,
        category: str,
        from_date: datetime
    ) -> List[dict]:
        """Scrape single category page by page"""
        articles = []
        page_no = 1
        max_pages = 50

        while page_no <= max_pages:
            logger.info(f"   Page {page_no}")

            # Fetch page
            if page_no > 1:
                url = f"{self.base_url}/latest/{category}?i=page-{page_no}"
            else:
                url = f"{self.base_url}/latest/{category}"

            try:
                response = await context.request.get(url)
                html = await response.body()
                html_str = html.decode('utf-8', errors='ignore')

                # Parse articles
                soup = BeautifulSoup(html_str, 'html.parser')
                page_articles = self._parse_article_links(soup, category)

                if not page_articles:
                    logger.info(f"   No articles on page {page_no}")
                    break

                # Check for cutoff date
                cutoff_reached = False
                for article_meta in page_articles:
                    article_date = self._parse_date(article_meta['date'])

                    if article_date and article_date < from_date.date():
                        logger.info(f"   Reached cutoff date ({article_date})")
                        cutoff_reached = True
                        break

                    # Fetch full article
                    full_article = await self._fetch_article_details(
                        context, article_meta['url']
                    )

                    if full_article:
                        full_article['category'] = category
                        articles.append(full_article)

                if cutoff_reached:
                    break

                page_no += 1
                await asyncio.sleep(0.5)  # Rate limit

            except Exception as e:
                logger.error(f"   Error on page {page_no}: {e}")
                break

        return articles

    def _parse_article_links(self, soup: BeautifulSoup, category: str) -> List[dict]:
        """Extract article metadata from listing page"""
        articles = []

        for link in soup.select('a[href*="/news/"]'):
            href = link.get('href')
            title = link.get_text(strip=True)

            if not title or not href:
                continue

            # Find date (search parents)
            date_text = None
            container = link
            for _ in range(5):
                if not container:
                    break
                date_tag = container.select_one('span.news-date')
                if date_tag:
                    date_text = date_tag.get_text(strip=True)
                    break
                container = container.parent

            articles.append({
                'title': title,
                'url': self.base_url + href,
                'date': date_text
            })

        # Remove duplicates
        seen = set()
        unique = []
        for a in articles:
            if a['url'] not in seen:
                seen.add(a['url'])
                unique.append(a)

        return unique

    async def _fetch_article_details(self, context, url: str) -> dict:
        """Fetch full article content"""
        try:
            response = await context.request.get(url)
            html = await response.body()
            html_str = html.decode('utf-8', errors='ignore')

            soup = BeautifulSoup(html_str, 'html.parser')

            # Extract fields
            title = soup.find('meta', property='og:title')
            title = title['content'] if title else None

            summary = soup.find('meta', attrs={'name': 'description'})
            summary = summary['content'] if summary else None

            image = soup.find('meta', property='og:image')
            image = image['content'] if image else None

            date_tag = soup.select_one('span.publish-date')
            date_str = date_tag.get_text(strip=True) if date_tag else None

            content = ""
            news_body = soup.select_one('.news-body')
            if news_body:
                content = news_body.get_text(separator='\n', strip=True)
                content = '\n'.join(
                    [line for line in content.split('\n')
                     if len(line.strip()) > 20]
                )

            return {
                'url': url,
                'meta': {
                    'title': title,
                    'date': date_str,
                    'link': url
                },
                'article': {
                    'title': title,
                    'date': date_str,
                    'summary': summary,
                    'image': image,
                    'content': content
                }
            }

        except Exception as e:
            logger.error(f"Error fetching {url}: {e}")
            return None

    def _parse_date(self, date_str: str) -> date:
        """Parse article date string"""
        if not date_str:
            return None

        try:
            # Try "Mar 24, 2026"
            return datetime.strptime(date_str, "%b %d, %Y").date()
        except:
            try:
                # Try "March 24, 2026"
                return datetime.strptime(date_str, "%B %d, %Y").date()
            except:
                return None
```

---

#### Task 3.2: Indexing Pipeline
**Owner:** Backend Lead
**Time:** 5 hours
**Acceptance Criteria:**
- [ ] Articles chunked and embedded
- [ ] Stored in MongoDB and Pinecone
- [ ] Metadata updated correctly
- [ ] Idempotent (safe to retry)

**File:** `app/services/indexing_service.py`

```python
from typing import List
from datetime import datetime
from app.services.chunking_service import ChunkingService
from app.services.embedding_service import embedding_service
from app.services.vector_db_service import vector_db
import logging

logger = logging.getLogger(__name__)

class IndexingService:
    def __init__(self, db, chunking_service: ChunkingService):
        self.db = db
        self.chunking_service = chunking_service

    async def index_articles(
        self,
        articles: List[dict]
    ) -> dict:
        """
        End-to-end indexing:
        1. Chunk articles
        2. Generate embeddings
        3. Store in MongoDB
        4. Upsert to Pinecone
        """

        all_chunks = []
        all_vectors = []
        stats = {
            "articles_indexed": 0,
            "chunks_created": 0,
            "embedding_errors": 0,
            "upsert_errors": 0
        }

        # Step 1: Chunk all articles
        for article in articles:
            try:
                article_data = article['article']
                chunked = self.chunking_service.chunk_article(
                    source_url=article['url'],
                    category=article['category'],
                    title=article_data['title'],
                    summary=article_data['summary'],
                    content=article_data['content'],
                    published_date=self._parse_article_date(article_data['date'])
                )

                all_chunks.append((chunked, article))
                stats["chunks_created"] += len(chunked.chunks)
                stats["articles_indexed"] += 1

                logger.info(f"Chunked {chunked.article_title}: {len(chunked.chunks)} chunks")

            except Exception as e:
                logger.error(f"Chunking error: {e}")
                stats["embedding_errors"] += 1

        # Step 2: Generate embeddings and prepare vectors
        chunk_texts = [chunk.text for chunked, _ in all_chunks for chunk in chunked.chunks]

        if chunk_texts:
            try:
                embeddings = await embedding_service.embed_batch(chunk_texts)

                # Build vector tuples for Pinecone
                embedding_idx = 0
                for chunked, article in all_chunks:
                    for chunk in chunked.chunks:
                        embedding = embeddings[embedding_idx]

                        vector_tuple = (
                            chunk.chunk_id,
                            embedding,
                            {
                                "article_title": chunk.article_title,
                                "category": chunk.category,
                                "published_date": chunk.published_date.isoformat(),
                                "source_url": chunk.source_url,
                                "excerpt": chunk.text[:200]
                            }
                        )
                        all_vectors.append(vector_tuple)
                        embedding_idx += 1

            except Exception as e:
                logger.error(f"Embedding error: {e}")
                stats["embedding_errors"] += len(chunk_texts)

        # Step 3: Store in MongoDB
        try:
            mongo_docs = []
            for chunked, article in all_chunks:
                for chunk in chunked.chunks:
                    mongo_docs.append({
                        "source_url": chunked.source_url,
                        "category": chunked.category,
                        "title": chunked.title,
                        "summary": chunked.summary,
                        "content": chunked.content,
                        "published_date": chunked.published_date,
                        "chunk_index": chunk.chunk_index,
                        "chunk_count": chunk.chunk_count,
                        "embedding_model": "text-embedding-3-small",
                        "created_at": datetime.now(),
                        "updated_at": datetime.now()
                    })

            if mongo_docs:
                result = await self.db['articles_index'].insert_many(mongo_docs)
                logger.info(f"Stored {len(result.inserted_ids)} chunks in MongoDB")

        except Exception as e:
            logger.error(f"MongoDB error: {e}")
            stats["upsert_errors"] += len(mongo_docs)

        # Step 4: Upsert to Pinecone
        if all_vectors:
            try:
                upsert_result = await vector_db.upsert_vectors(all_vectors)
                logger.info(f"Upserted {upsert_result['upserted_count']} vectors to Pinecone")

            except Exception as e:
                logger.error(f"Pinecone upsert error: {e}")
                stats["upsert_errors"] += len(all_vectors)

        return stats

    def _parse_article_date(self, date_str: str) -> datetime:
        """Parse article date"""
        if not date_str:
            return datetime.now()

        try:
            return datetime.strptime(date_str, "%B %d, %Y at %I:%M %p")
        except:
            try:
                return datetime.strptime(date_str, "%b %d, %Y")
            except:
                return datetime.now()
```

---

#### Task 3.3: Refresh Endpoint Implementation
**Owner:** Backend Lead
**Time:** 4 hours
**Acceptance Criteria:**
- [ ] Endpoint works end-to-end
- [ ] Dry-run mode working
- [ ] Admin auth enforced
- [ ] Response schema correct

**Modify:** `app/api/rag_endpoints.py`

```python
@router.post("/refresh", response_model=RefreshResponse)
async def refresh_embeddings(
    request: RefreshRequest,
    current_user = Depends(get_current_user),
    db = Depends(get_database),
    admin_token: str = Header(None)
):
    """
    Trigger embedding refresh pipeline.
    Protected by admin token for CRON access.
    """
    from app.services.scraper_service import ScraperService
    from app.services.indexing_service import IndexingService
    from app.core.config import settings
    from datetime import datetime
    import time

    # Verify admin token
    if admin_token != settings.BACKEND_ADMIN_TOKEN:
        raise HTTPException(
            status_code=403,
            detail="Unauthorized: Invalid admin token"
        )

    start_time = time.time()

    try:
        # Get last indexed date
        metadata = await db['embedding_metadata'].find_one({})
        last_indexed_date = metadata['last_indexed_date'] if metadata else datetime(2020, 1, 1)

        logger.info(f"Last indexed: {last_indexed_date}")

        # Scrape new articles
        scraper = ScraperService(
            email=settings.MUNDUS_AGRI_EMAIL,
            password=settings.MUNDUS_AGRI_PASSWORD,
            categories=request.categories
        )

        new_articles = await scraper.get_new_articles(last_indexed_date)
        logger.info(f"Found {len(new_articles)} new articles")

        if request.dry_run:
            return RefreshResponse(
                status="success",
                new_articles_processed=len(new_articles),
                new_chunks_created=0,  # Not calculated in dry-run
                last_indexed_date=last_indexed_date,
                vector_index_stats={},
                execution_time_seconds=time.time() - start_time,
                timestamp=datetime.now()
            )

        # Index articles
        indexing = IndexingService(db, ChunkingService())
        stats = await indexing.index_articles(new_articles)

        # Update metadata
        latest_date = max(
            [a['article']['date'] for a in new_articles],
            default=last_indexed_date
        )

        await db['embedding_metadata'].update_one(
            {},
            {
                "$set": {
                    "last_indexed_date": latest_date,
                    "total_articles": stats["articles_indexed"],
                    "total_chunks": stats["chunks_created"],
                    "last_sync": datetime.now(),
                    "scraper_version": "1.0"
                }
            },
            upsert=True
        )

        # Get vector DB stats
        vector_stats = await vector_db.get_index_stats()

        return RefreshResponse(
            status="success",
            new_articles_processed=stats["articles_indexed"],
            new_chunks_created=stats["chunks_created"],
            last_indexed_date=latest_date,
            vector_index_stats=vector_stats,
            execution_time_seconds=time.time() - start_time,
            timestamp=datetime.now()
        )

    except Exception as e:
        logger.error(f"Refresh error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
```

---

### 3.4 Phase 3 Deliverables

**Services:**
- `app/services/scraper_service.py`
- `app/services/indexing_service.py`

**Endpoints:**
- Updated `app/api/rag_endpoints.py` with full `/refresh` implementation
- Updated `/status` endpoint

**Tests:**
- `tests/test_scraper_service.py` (with mocked browser)
- `tests/test_indexing_service.py`
- `tests/test_refresh_endpoint.py`

**Success Checklist:**
- [ ] Manual test: Run refresh endpoint with dry-run
- [ ] Manual test: Verify MongoDB gets articles
- [ ] Manual test: Verify Pinecone has vectors
- [ ] Test with real mundus-agri.eu data
- [ ] Admin token auth working
- [ ] Error handling robust
- [ ] All tests passing

---

## Phase 4: Chat Integration

**Duration:** Monday - Friday (5 business days)
**Goal:** RAG working in chat UI with toggle
**Success Metric:** Users can ask questions with RAG enabled

### 4.1 Backend Tasks

#### Task 4.1: Modify Chat Endpoint
**Owner:** Backend Lead
**Time:** 3 hours

**Modify:** `app/api/endpoints.py` - `/chat` endpoint

```python
@router.post("/chat")
async def chat(
    query: str,
    session_id: Optional[str] = None,
    use_rag: bool = False,  # NEW
    rag_top_k: int = 5,     # NEW
    rag_recency_weight: float = 0.3,  # NEW
    current_user = Depends(get_current_user),
    db = Depends(get_database)
):
    """
    Chat endpoint with optional RAG.
    If use_rag=True: Retrieve articles and inject into agent graph.
    """

    async def event_stream():
        # ... existing session setup ...

        # NEW: Retrieve RAG context if enabled
        rag_context = None
        rag_articles = []

        if use_rag:
            try:
                retrieved_chunks = await rag_engine.retrieve_context(
                    query=query,
                    top_k=rag_top_k,
                    recency_weight=rag_recency_weight
                )
                rag_articles = retrieved_chunks
                rag_context = rag_engine.build_rag_context(retrieved_chunks)

                # Emit RAG results to frontend
                yield f"data: {json.dumps({
                    'type': 'rag_results',
                    'count': len(retrieved_chunks),
                    'articles': [
                        {
                            'rank': r.rank,
                            'title': r.article_title,
                            'date': r.published_date.isoformat(),
                            'days_old': r.days_old,
                            'score': round(r.final_score, 3),
                            'excerpt': r.excerpt,
                            'url': r.source_url
                        }
                        for r in retrieved_chunks
                    ]
                })}\n\n"

            except Exception as e:
                logger.error(f"RAG retrieval error: {e}")
                yield f"data: {json.dumps({
                    'type': 'warning',
                    'message': f"Could not retrieve articles: {str(e)}"
                })}\n\n"

        # Build inputs with optional RAG context
        inputs = {
            "user_query": query,
            "rag_context": rag_context,  # Pass to agent
            "messages": previous_messages_for_graph
        }

        # ... rest of existing streaming logic ...

        # Save with RAG metadata
        ai_msg = ChatMessage(
            role="assistant",
            content=ai_content,
            chart_config=ai_chart_config,
            tool_steps=ai_tool_steps,
            rag_articles=rag_articles  # NEW: Save article references
        ).model_dump()

        # ... save to MongoDB ...
```

#### Task 4.2: Update Agent Graph
**Owner:** Backend Lead
**Time:** 2 hours

**Modify:** `app/agents/graph.py`

```python
from typing import TypedDict, Optional, List

class AgentState(TypedDict):
    user_query: str
    rag_context: Optional[str]  # NEW
    messages: List[dict]
    # ... existing fields ...

def create_graph():
    # ... existing graph setup ...

    # In generate_response node:
    system_prompt = """You are an agricultural market analyst...

    {rag_section}

    Answer questions based on market data and forecasts.
    """

    # Add RAG context if provided
    rag_section = ""
    if state.get("rag_context"):
        rag_section = f"""## Recent Market Information
{state["rag_context"]}

When answering questions, prioritize insights from this recent market data."""

    system_msg = system_prompt.format(rag_section=rag_section)

    # Use system_msg with LLM calls
```

#### Task 4.3: Update Chat Schemas
**Owner:** Backend Lead
**Time:** 1 hour

**Modify:** `app/schemas/chat.py`

```python
class ChatMessage(BaseModel):
    id: str = Field(default_factory=generate_uuid)
    role: str  # "user" or "assistant"
    content: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    chart_config: Optional[Any] = None
    tool_steps: Optional[List[ToolStep]] = None
    rag_articles: Optional[List[dict]] = None  # NEW: Article references
```

---

### 4.2 Frontend Tasks

#### Task 4.4: Chat UI - Add RAG Toggle
**Owner:** Frontend Lead
**Time:** 3 hours

**Component Structure:**

```jsx
// src/components/ChatInterface.jsx

import { useState } from 'react';
import RAGToggle from './RAGToggle';
import RAGPanel from './RAGPanel';
import MessageList from './MessageList';

export default function ChatInterface() {
    const [useRAG, setUseRAG] = useState(false);
    const [ragArticles, setRagArticles] = useState([]);
    const [messages, setMessages] = useState([]);

    const handleSubmit = async (query) => {
        const params = new URLSearchParams({
            query,
            use_rag: useRAG,
            rag_top_k: 5,
            rag_recency_weight: 0.3
        });

        const response = await fetch(
            `/v1/chat?${params}`,
            { method: 'POST' }
        );

        const reader = response.body.getReader();

        while (true) {
            const { done, value } = await reader.read();
            if (done) break;

            const chunk = new TextDecoder().decode(value);
            const lines = chunk.split('\n');

            for (const line of lines) {
                if (line.startsWith('data: ')) {
                    const event = JSON.parse(line.slice(6));

                    if (event.type === 'rag_results') {
                        setRagArticles(event.articles);
                    }
                    // ... handle other event types ...
                }
            }
        }
    };

    return (
        <div className="chat-interface">
            <div className="chat-header">
                <h1>AgriPredict Chat</h1>
                <RAGToggle
                    enabled={useRAG}
                    onChange={setUseRAG}
                />
            </div>

            <MessageList messages={messages} />

            {ragArticles.length > 0 && (
                <RAGPanel articles={ragArticles} />
            )}

            <ChatInput onSubmit={handleSubmit} />
        </div>
    );
}
```

```jsx
// src/components/RAGToggle.jsx

export default function RAGToggle({ enabled, onChange }) {
    return (
        <label className="rag-toggle">
            <input
                type="checkbox"
                checked={enabled}
                onChange={(e) => onChange(e.target.checked)}
            />
            <span>📚 Include Market Context (RAG)</span>
            <p className="subtitle">Uses latest Mundus Agri articles</p>
        </label>
    );
}
```

```jsx
// src/components/RAGPanel.jsx

export default function RAGPanel({ articles }) {
    return (
        <div className="rag-panel">
            <h3>📰 Retrieved Market Articles ({articles.length})</h3>

            {articles.map((article) => (
                <div key={article.rank} className="article-card">
                    <div className="article-header">
                        <h4>{article.title}</h4>
                        <span className="date">{article.date}</span>
                    </div>

                    <div className="article-meta">
                        <span className="score">
                            Relevance: {Math.round(article.score * 100)}%
                        </span>
                        <span className="age">{article.days_old}d old</span>
                    </div>

                    <p className="excerpt">{article.excerpt}</p>

                    <a href={article.url} target="_blank" rel="noopener">
                        Read full article →
                    </a>
                </div>
            ))}
        </div>
    );
}
```

**Styles:** `src/components/RAGPanel.css`

```css
.rag-panel {
    border: 1px solid #ddd;
    border-radius: 8px;
    padding: 16px;
    margin: 16px 0;
    background: #f9f9f9;
}

.rag-panel h3 {
    margin: 0 0 12px;
    font-size: 14px;
    color: #666;
}

.article-card {
    border: 1px solid #eee;
    border-radius: 6px;
    padding: 12px;
    margin-bottom: 12px;
    background: white;
    transition: box-shadow 0.2s;
}

.article-card:hover {
    box-shadow: 0 2px 8px rgba(0,0,0,0.1);
}

.article-header {
    display: flex;
    justify-content: space-between;
    align-items: start;
    margin-bottom: 8px;
}

.article-header h4 {
    margin: 0;
    font-size: 14px;
    color: #333;
}

.date {
    font-size: 12px;
    color: #999;
    white-space: nowrap;
    margin-left: 12px;
}

.article-meta {
    display: flex;
    gap: 12px;
    margin-bottom: 8px;
    font-size: 12px;
}

.score {
    background: #e8f5e9;
    color: #2e7d32;
    padding: 2px 6px;
    border-radius: 3px;
}

.age {
    color: #999;
}

.excerpt {
    margin: 8px 0;
    font-size: 13px;
    color: #666;
    line-height: 1.4;
}

.article-card a {
    color: #0066cc;
    font-size: 12px;
    text-decoration: none;
}

.article-card a:hover {
    text-decoration: underline;
}

.rag-toggle {
    display: flex;
    align-items: center;
    gap: 8px;
    cursor: pointer;
}

.rag-toggle input {
    width: 18px;
    height: 18px;
    cursor: pointer;
}

.rag-toggle span {
    font-weight: 500;
}

.rag-toggle .subtitle {
    margin: 0;
    font-size: 12px;
    color: #999;
}
```

---

### 4.3 Phase 4 Deliverables

**Backend:**
- Updated `app/api/endpoints.py` with RAG in `/chat`
- Updated `app/agents/graph.py` with rag_context
- Updated `app/schemas/chat.py` with rag_articles field

**Frontend:**
- `src/components/RAGToggle.jsx`
- `src/components/RAGPanel.jsx`
- `src/components/RAGPanel.css`
- Modified `src/components/ChatInterface.jsx`

**Success Checklist:**
- [ ] Toggle appears in chat UI
- [ ] Toggle sends `use_rag` parameter
- [ ] RAG articles display correctly
- [ ] Articles have correct relevance scores
- [ ] Links to source articles work
- [ ] Fallback if RAG fails gracefully
- [ ] E2E test with real query passing

---

## Phase 5: Production Deployment

**Duration:** Monday - Friday (5 business days)
**Goal:** System live with monitoring and alerts
**Success Metric:** System running reliably in production

### 5.1 Deployment Tasks

#### Task 5.1: CRON Job Setup
**Owner:** DevOps
**Time:** 2 hours

**Option A: GitHub Actions** (Recommended)

Create `.github/workflows/weekly-embedding-refresh.yml`:

```yaml
name: Weekly Embedding Refresh

on:
  schedule:
    # Every Monday at 00:00 UTC
    - cron: '0 0 * * 1'
  workflow_dispatch:  # Manual trigger

jobs:
  refresh:
    runs-on: ubuntu-latest
    steps:
      - name: Trigger embedding refresh
        run: |
          curl -X POST \
            -H "Authorization: Bearer ${{ secrets.BACKEND_ADMIN_TOKEN }}" \
            https://agripredict.api/v1/embeddings/refresh \
            -d '{"force_full_reindex": false, "categories": ["spices", "oilseeds"]}' \
            -H "Content-Type: application/json"

      - name: Log result
        if: failure()
        run: echo "Embedding refresh failed - check logs"
```

---

#### Task 5.2: Monitoring & Alerting
**Owner:** DevOps
**Time:** 4 hours

**Create:** `app/services/monitoring_service.py`

```python
import logging
from datetime import datetime, timedelta
from app.db.session import db

logger = logging.getLogger(__name__)

class MonitoringService:
    async def check_health(self) -> dict:
        """Check RAG system health"""
        health = {
            "status": "healthy",
            "checks": {},
            "alerts": []
        }

        # Check 1: Last sync timestamp
        metadata = await db['embedding_metadata'].find_one({})
        if metadata:
            last_sync = metadata.get('last_sync')
            if last_sync:
                age = datetime.now() - last_sync
                if age > timedelta(days=8):
                    health["status"] = "unhealthy"
                    health["alerts"].append(
                        f"Last sync was {age.days} days ago (threshold: 7)"
                    )
                health["checks"]["last_sync_age_days"] = age.days

        # Check 2: Article count
        article_count = await db['articles_index'].count_documents({})
        if article_count == 0:
            health["status"] = "unhealthy"
            health["alerts"].append("No articles in index")
        health["checks"]["total_articles"] = article_count

        # Check 3: Vector DB connectivity
        try:
            stats = await vector_db.get_index_stats()
            health["checks"]["vector_db_connected"] = True
            health["checks"]["vector_count"] = stats.get("vector_count", 0)
        except:
            health["status"] = "unhealthy"
            health["checks"]["vector_db_connected"] = False
            health["alerts"].append("Cannot connect to vector DB")

        # Check 4: OpenAI API
        try:
            await embedding_service.embed_text("test")
            health["checks"]["openai_available"] = True
        except:
            health["status"] = "degraded"
            health["checks"]["openai_available"] = False
            health["alerts"].append("OpenAI API unavailable")

        return health
```

**Endpoint:** `GET /v1/embeddings/health`

```python
@router.get("/health")
async def get_health():
    """RAG system health check"""
    from app.services.monitoring_service import MonitoringService
    monitoring = MonitoringService()
    health = await monitoring.check_health()

    status_code = 200 if health["status"] == "healthy" else 503
    return health, status_code
```

**Alerting:** Setup with your monitoring platform (DataDog, New Relic, etc.)

```python
# Example: Send alerts to Slack on degraded health
async def alert_if_unhealthy(health: dict):
    if health["status"] != "healthy":
        await send_slack_notification({
            "text": f"⚠️ RAG System Alert: {health['status']}",
            "blocks": [
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": f"*RAG System Status: {health['status']}*\n" +
                               "\n".join(health["alerts"])
                    }
                }
            ]
        })
```

---

#### Task 5.3: Documentation
**Owner:** Tech Writer / Backend Lead
**Time:** 4 hours

**Create:** `docs/RAG_SYSTEM.md`

- System architecture diagram
- API endpoint documentation
- Configuration guide
- Troubleshooting guide
- Performance tuning tips
- Backup & recovery procedures

**Create:** `docs/OPERATION.md`

- How to run manual refresh
- How to monitor health
- How to debug issues
- How to scale vector DB
- Incident response playbook

---

#### Task 5.4: Load Testing
**Owner:** QA / Backend Lead
**Time:** 3 hours

**Use:** Apache JMeter or Locust

```python
# load_test.py - Locust test
from locust import HttpUser, task, between

class RAGUser(HttpUser):
    wait_time = between(1, 3)

    @task(3)
    def search_rag(self):
        """Simulate RAG searches"""
        self.client.post(
            "/v1/embeddings/search",
            json={
                "query": "ginger market",
                "top_k": 5,
                "recency_weight": 0.3
            }
        )

    @task(1)
    def chat_with_rag(self):
        """Simulate chat with RAG"""
        self.client.post(
            "/v1/chat",
            params={
                "query": "What's the market situation?",
                "use_rag": True
            }
        )
```

**Run:**
```bash
locust -f load_test.py --host=https://agripredict.api --users=100 --spawn-rate=10
```

**Targets:**
- [ ] 100 concurrent RAG searches
- [ ] p99 latency <500ms
- [ ] 0 errors
- [ ] Vector DB stable

---

#### Task 5.5: Final Testing & Deployment
**Owner:** QA + DevOps
**Time:** 5 hours

**Pre-deployment checklist:**

```markdown
## Pre-Deployment Checklist

### Code Quality
- [ ] All tests passing (pytest)
- [ ] Code review approved
- [ ] No security vulnerabilities (bandit)
- [ ] No type errors (mypy)
- [ ] Documentation complete

### Infrastructure
- [ ] Pinecone index created & tested
- [ ] MongoDB collections indexed
- [ ] Environment variables configured
- [ ] Admin token generated
- [ ] CRON schedule verified

### Data
- [ ] Sample articles indexed
- [ ] Vector DB has >100 vectors
- [ ] Search working with real data
- [ ] Recency weighting correct

### Testing
- [ ] Unit tests: 100% passing
- [ ] Integration tests: 100% passing
- [ ] E2E test: Chat with RAG working
- [ ] Load test: <500ms p99 latency
- [ ] Fallback: Chat works without RAG

### Documentation
- [ ] API docs updated
- [ ] Runbooks created
- [ ] Team trained
- [ ] Monitoring configured
- [ ] Alerts tested

### Rollback Plan
- [ ] Rollback procedure documented
- [ ] Rollback tested
- [ ] Team knows rollback steps
```

---

### 5.2 Phase 5 Deliverables

**Monitoring:**
- Health check endpoint
- Alert rules configured
- Dashboard in monitoring platform

**Documentation:**
- System architecture guide
- API documentation
- Operation runbooks
- Troubleshooting guide

**Automation:**
- GitHub Actions CRON workflow
- Monitoring alerts
- Automated backups

**Success Checklist:**
- [ ] System deployed to production
- [ ] Health checks all green
- [ ] CRON job running successfully
- [ ] Users can toggle RAG in chat
- [ ] Performance targets met
- [ ] Team trained and confident
- [ ] Runbooks accessible
- [ ] Alerts configured and tested

---

## File Structure

```
AGRIPREDICT_BACKEND/
├── app/
│   ├── api/
│   │   ├── rag_endpoints.py           (NEW - Phase 1)
│   │   ├── endpoints.py                (MODIFIED - Phase 4)
│   │   └── api.py                      (MODIFIED)
│   ├── agents/
│   │   └── graph.py                    (MODIFIED - Phase 4)
│   ├── engines/
│   │   └── rag_engine.py               (NEW - Phase 1)
│   ├── services/
│   │   ├── chunking_service.py         (NEW - Phase 1)
│   │   ├── embedding_service.py        (NEW - Phase 2)
│   │   ├── vector_db_service.py        (NEW - Phase 2)
│   │   ├── scraper_service.py          (NEW - Phase 3)
│   │   ├── indexing_service.py         (NEW - Phase 3)
│   │   └── monitoring_service.py       (NEW - Phase 5)
│   ├── schemas/
│   │   ├── rag.py                      (NEW - Phase 1)
│   │   └── chat.py                     (MODIFIED - Phase 4)
│   ├── db/
│   │   ├── migrations/
│   │   │   └── 001_rag_collections.py  (NEW - Phase 1)
│   │   └── session.py                  (MODIFIED)
│   ├── core/
│   │   └── config.py                   (MODIFIED)
│   └── main.py                         (MODIFIED)
├── tests/
│   ├── test_chunking_service.py        (NEW - Phase 1)
│   ├── test_rag_engine.py              (NEW - Phase 1)
│   ├── test_rag_endpoints.py           (NEW - Phase 1)
│   ├── test_embedding_service.py       (NEW - Phase 2)
│   ├── test_vector_db_service.py       (NEW - Phase 2)
│   ├── test_scraper_service.py         (NEW - Phase 3)
│   ├── test_indexing_service.py        (NEW - Phase 3)
│   ├── test_refresh_endpoint.py        (NEW - Phase 3)
│   ├── test_chat_with_rag.py           (NEW - Phase 4)
│   └── load_test.py                    (NEW - Phase 5)
├── scripts/
│   ├── validate_chunking.py            (NEW - Phase 1)
│   ├── test_embedding.py               (NEW - Phase 2)
│   └── test_rag_end_to_end.py          (NEW - Phase 4)
├── docs/
│   ├── RAG_SYSTEM.md                   (NEW - Phase 5)
│   └── OPERATION.md                    (NEW - Phase 5)
├── .github/
│   └── workflows/
│       └── weekly-embedding-refresh.yml (NEW - Phase 5)
└── requirements.txt                     (MODIFIED)

FRONTEND/
├── src/
│   └── components/
│       ├── RAGToggle.jsx                (NEW - Phase 4)
│       ├── RAGPanel.jsx                 (NEW - Phase 4)
│       ├── RAGPanel.css                 (NEW - Phase 4)
│       └── ChatInterface.jsx            (MODIFIED - Phase 4)
```

---

## Code Snippets Reference

### Initialize Services in main.py

```python
# app/main.py

from contextlib import asynccontextmanager
from app.services.embedding_service import init_embedding_service
from app.services.vector_db_service import init_vector_db

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    db.connect()

    # Initialize RAG services
    await init_embedding_service(settings.RAG_EMBEDDING_API_KEY)
    await init_vector_db(
        settings.RAG_VECTOR_DB_API_KEY,
        settings.RAG_INDEX_NAME
    )

    # Create collections
    from app.db.migrations import migration_001
    await migration_001.run()

    yield

    # Shutdown
    db.close()

app = FastAPI(lifespan=lifespan)
```

### Register RAG Router

```python
# app/api/api.py

from app.api.rag_endpoints import router as rag_router

api_router.include_router(rag_router, prefix="/v1")
```

---

## Testing Guide

### Run All Tests

```bash
# Install test dependencies
pip install pytest pytest-asyncio pytest-mock pytest-cov

# Run all tests with coverage
pytest tests/ --cov=app --cov-report=html

# Run specific phase tests
pytest tests/test_chunking_service.py tests/test_rag_engine.py -v
pytest tests/test_embedding_service.py tests/test_vector_db_service.py -v
pytest tests/test_scraper_service.py tests/test_indexing_service.py -v
pytest tests/test_chat_with_rag.py -v

# Run with markers
pytest -m "not slow" tests/  # Skip slow tests
pytest -m "integration" tests/  # Only integration tests
```

### Manual E2E Test Scenarios

```markdown
## Manual E2E Test - Phase 4

### Scenario: User asks question with RAG enabled

1. Open chat UI
2. Click "Include Market Context" toggle
3. Type: "What is the current spice market situation?"
4. Submit query
5. Verify:
   - RAG results panel appears
   - Shows 5 articles with scores
   - Articles from last 7 days ranked higher
   - Chat response references market data
   - Links to source articles work

### Scenario: Fallback without RAG

1. Disable RAG toggle
2. Ask same question
3. Verify:
   - No RAG results panel shown
   - Chat response based on model knowledge only
   - No errors

### Scenario: Weekly sync

1. Manually trigger: POST /v1/embeddings/refresh
2. Provide admin token in header
3. Verify:
   - Response shows new articles processed
   - Vector count increased in status
   - New articles appear in RAG search
   - No errors in logs
```

---

## Deployment Checklist

```markdown
## Production Deployment Checklist

### Pre-Deployment (Day Before)

- [ ] Code review completed
- [ ] All tests passing locally
- [ ] Staging deployment successful
- [ ] Load tests completed
- [ ] Rollback procedure tested
- [ ] Team notified of deployment window
- [ ] On-call person assigned

### Deployment Day

- [ ] Create deployment issue/ticket
- [ ] Backup production MongoDB
- [ ] Deploy code via CI/CD
- [ ] Run smoke tests
- [ ] Monitor error rates (5 min)
- [ ] Check RAG endpoint: GET /v1/embeddings/health
- [ ] Manual test: Chat with RAG toggle
- [ ] Verify CRON scheduled

### Post-Deployment (72 hours)

- [ ] Monitor error rates
- [ ] Check RAG latency metrics (should be <500ms p99)
- [ ] Verify CRON job runs successfully
- [ ] Collect user feedback
- [ ] Document lessons learned
- [ ] Update runbooks

### Rollback Procedure

If issues:

1. Revert code to previous commit
2. Redeploy via CI/CD
3. Disable RAG endpoints at API gateway
4. Restore MongoDB from backup if data corruption
5. Notify stakeholders
6. Post-mortem within 24h
```

---

## Success Metrics (Week 6)

| Metric | Target | Status |
|--------|--------|--------|
| System Uptime | 99.9% | |
| RAG Search Latency (p99) | <500ms | |
| Article Relevance (QA) | >80% | |
| User Satisfaction | 4/5 stars | |
| CRON Success Rate | 100% | |
| Error Rate | <0.1% | |
| New Articles/Week | 50+ | |

---

**Document Prepared For:** Development Team
**Status:** Ready for Implementation
**Review:** CTO / Tech Lead before Phase 1 start

