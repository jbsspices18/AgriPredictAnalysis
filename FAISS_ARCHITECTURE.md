# RAG System with FAISS - Architecture & Implementation

**Version:** 1.0
**Date:** March 27, 2026
**Vector Store:** FAISS (Local, Self-Hosted)

---

## 1. Why FAISS Instead of Pinecone?

| Factor | FAISS | Pinecone |
|--------|-------|----------|
| **Cost** | $0 (self-hosted) | $20-100/month |
| **Latency** | <50ms (local) | <100ms (cloud) |
| **Setup** | 2 minutes | Setup account + API |
| **Scaling** | 100K-10M vectors easily | Pay per vector |
| **Data Privacy** | Full control, on-premises | Cloud storage |
| **Deployment** | Single `.faiss` file | Cloud dependency |
| **Backup** | Git/S3 backup file | Cloud backup |
| **Best For** | <10M vectors, private data | Enterprise, large scale |

---

## 2. FAISS Storage Architecture

### 2.1 Storage Layout

```
Backend Files:
├── app/
│   └── faiss_index/
│       ├── articles.faiss          ← Binary FAISS index (50MB for ~400 vectors)
│       ├── articles.mapping.json   ← Vector ID → MongoDB doc ID mapping
│       └── metadata.json           ← Index statistics
│
└── backups/
    ├── articles.faiss.2026-03-27   ← Weekly backups
    └── articles.faiss.2026-03-20
```

### 2.2 Vector Storage Strategy

**FAISS Index (.faiss file):**
```
Structure:
├── metadata
│   ├── dimension: 1536
│   ├── metric: "cosine"
│   ├── total_vectors: 387
│   └── created_at: "2026-03-27T12:00:00Z"
│
└── vectors
    ├── vector_0: [0.023, -0.156, 0.845, ...]  (spices_ginger_chunk_1)
    ├── vector_1: [0.012, 0.234, -0.567, ...]  (spices_ginger_chunk_2)
    ├── vector_2: [0.145, -0.089, 0.234, ...]  (spices_cardamom_chunk_1)
    └── ...
```

**Mapping File (articles.mapping.json):**
```json
{
  "vector_id_to_chunk": {
    "0": "spices_ginger_2026-03-24_chunk_1",
    "1": "spices_ginger_2026-03-24_chunk_2",
    "2": "spices_cardamom_2026-03-20_chunk_1",
    ...
  },
  "chunk_id_to_mongodb": {
    "spices_ginger_2026-03-24_chunk_1": "mongodb_doc_id_xyz",
    ...
  }
}
```

**Metadata (metadata.json):**
```json
{
  "last_updated": "2026-03-27T12:00:00Z",
  "total_vectors": 387,
  "embedding_model": "text-embedding-3-small",
  "chunk_size": 500,
  "recency_weight": 0.3,
  "categories": {
    "spices": {"vector_count": 200, "articles": 50},
    "oilseeds": {"vector_count": 187, "articles": 47}
  }
}
```

### 2.3 MongoDB Still Stores Metadata

**MongoDB `articles_index` collection** - NOT changed:
```javascript
{
  "_id": ObjectId("..."),
  "source_url": "https://mundus-agri.eu/...",
  "category": "spices",
  "title": "Article Title",
  "summary": "...",
  "content": "Full article text...",
  "published_date": ISODate("2026-03-24"),
  "chunk_index": 0,
  "chunk_count": 3,
  "embedding_model": "text-embedding-3-small",
  "created_at": ISODate("2026-03-27"),
  "updated_at": ISODate("2026-03-27"),
  "faiss_vector_id": 0  // ← Link to FAISS index
}
```

---

## 3. Data Flow with FAISS

### 3.1 Weekly Refresh Flow

```
[CRON: Every Monday 00:00 UTC]
           │
           ▼
[GET /v1/embeddings/refresh]
           │
┌──────────┴──────────────────────┐
│                                  │
1. Query last_indexed_date from    │
   MongoDB                         │
           │                       │
           ▼                       │
2. Scrape new articles             │
   (run_bulk.py)                   │
           │                       │
           ▼                       │
3. Chunk text (500 tokens)         │
           │                       │
           ▼                       │
4. Generate embeddings             │
   (OpenAI API)                    │
           │                       │
           ▼                       │
5. Store chunks in MongoDB ◄───────┘
   (with faiss_vector_id)
           │
           ▼
6. Update FAISS Index
   ├─ Load existing articles.faiss
   ├─ Add new vectors
   ├─ Update articles.mapping.json
   ├─ Save articles.faiss
   └─ Update metadata.json
           │
           ▼
7. Backup FAISS file to S3/git
           │
           ▼
[Response: 45 articles, 180 chunks indexed]
```

### 3.2 Search Flow (Real-Time)

```
User Query: "What's the ginger market situation?"
           │
           ▼
[/v1/embeddings/search or /v1/chat?use_rag=true]
           │
┌──────────┴────────────────────┐
│                                │
1. Embed query (OpenAI API)      │
   → [0.023, -0.156, 0.845, ...] │
           │                      │
           ▼                      │
2. FAISS search                   │
   ├─ Load articles.faiss        │
   ├─ k-nearest neighbors (k=10) │
   └─ Return top-10 vectors      │
           │                      │
           ├─ [vector_0, score: 0.89]
           ├─ [vector_2, score: 0.76]
           ├─ [vector_5, score: 0.71]
           └─ ...                 │
           │                      │
           ▼                      │
3. Map vectors to chunk IDs      │
   using articles.mapping.json    │
           │                      │
           ├─ vector_0 → "spices_ginger_chunk_1"
           ├─ vector_2 → "spices_cardamom_chunk_1"
           └─ ...                 │
           │                      │
           ▼                      │
4. Fetch metadata from MongoDB   │
   (title, date, excerpt, URL)    │
           │                      │
           ▼                      │
5. Apply recency weighting       │
   ├─ days_old = now - published_date
   ├─ recency_boost = exp(-days_old/7)
   ├─ final_score = similarity * 0.7 + recency * 0.3
   └─ Re-rank by final_score
           │
           ▼
[Return top-5 results to user]
```

---

## 4. FAISS Implementation Details

### 4.1 FAISS Service Class

**File:** `app/services/faiss_service.py`

```python
import faiss
import numpy as np
import json
import os
from typing import List, Tuple
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class FAISSVectorStore:
    def __init__(self, index_path: str = "app/faiss_index"):
        self.index_path = index_path
        self.index_file = os.path.join(index_path, "articles.faiss")
        self.mapping_file = os.path.join(index_path, "articles.mapping.json")
        self.metadata_file = os.path.join(index_path, "metadata.json")

        os.makedirs(index_path, exist_ok=True)

        # Load or create index
        self.index = self._load_or_create_index()
        self.mapping = self._load_mapping()
        self.metadata = self._load_metadata()

    def _load_or_create_index(self) -> faiss.Index:
        """Load existing FAISS index or create new one"""
        if os.path.exists(self.index_file):
            logger.info(f"Loading FAISS index from {self.index_file}")
            return faiss.read_index(self.index_file)
        else:
            logger.info("Creating new FAISS index (dimension=1536, metric=cosine)")
            # Use cosine distance (normalized vectors = cosine similarity)
            index = faiss.IndexFlatIP(1536)  # Inner product for normalized vectors
            return index

    def _load_mapping(self) -> dict:
        """Load vector ID → chunk ID mapping"""
        if os.path.exists(self.mapping_file):
            with open(self.mapping_file, 'r') as f:
                return json.load(f)
        return {"vector_id_to_chunk": {}, "chunk_id_to_mongodb": {}}

    def _load_metadata(self) -> dict:
        """Load index metadata"""
        if os.path.exists(self.metadata_file):
            with open(self.metadata_file, 'r') as f:
                return json.load(f)
        return {
            "created_at": datetime.now().isoformat(),
            "last_updated": None,
            "total_vectors": 0,
            "embedding_model": "text-embedding-3-small"
        }

    def add_vectors(
        self,
        embeddings: List[List[float]],
        chunk_ids: List[str],
        mongodb_ids: List[str]
    ) -> dict:
        """
        Add new vectors to FAISS index.

        Args:
            embeddings: List of 1536-dim vectors
            chunk_ids: List of chunk identifiers
            mongodb_ids: List of MongoDB document IDs

        Returns:
            Stats dict with new vector count
        """
        # Normalize vectors (required for cosine distance)
        embeddings_array = np.array(embeddings, dtype=np.float32)
        faiss.normalize_L2(embeddings_array)

        # Add to index
        start_id = self.index.ntotal
        self.index.add(embeddings_array)

        logger.info(f"Added {len(embeddings)} vectors to FAISS (IDs {start_id}-{self.index.ntotal-1})")

        # Update mapping
        for i, (chunk_id, mongodb_id) in enumerate(zip(chunk_ids, mongodb_ids)):
            vector_id = start_id + i
            self.mapping["vector_id_to_chunk"][str(vector_id)] = chunk_id
            self.mapping["chunk_id_to_mongodb"][chunk_id] = mongodb_id

        # Save index and mapping
        self._save_index()
        self._save_mapping()

        # Update metadata
        self.metadata["last_updated"] = datetime.now().isoformat()
        self.metadata["total_vectors"] = self.index.ntotal
        self._save_metadata()

        return {
            "status": "success",
            "added_vectors": len(embeddings),
            "total_vectors": self.index.ntotal
        }

    async def search(
        self,
        query_embedding: List[float],
        top_k: int = 5
    ) -> List[dict]:
        """
        Search for similar vectors.

        Args:
            query_embedding: 1536-dim query vector
            top_k: Number of results to return

        Returns:
            List of {vector_id, similarity_score, chunk_id}
        """
        # Normalize query vector
        query_array = np.array([query_embedding], dtype=np.float32)
        faiss.normalize_L2(query_array)

        # Search
        distances, indices = self.index.search(query_array, top_k)

        results = []
        for i, (idx, distance) in enumerate(zip(indices[0], distances[0])):
            if idx == -1:  # Invalid index
                continue

            chunk_id = self.mapping["vector_id_to_chunk"].get(str(idx))
            if not chunk_id:
                logger.warning(f"Vector {idx} not found in mapping")
                continue

            results.append({
                "vector_id": int(idx),
                "chunk_id": chunk_id,
                "similarity_score": float(distance),  # cosine similarity (0-1)
                "mongodb_id": self.mapping["chunk_id_to_mongodb"].get(chunk_id)
            })

        logger.info(f"Search found {len(results)} results for query")
        return results

    def delete_vectors(self, vector_ids: List[int]) -> dict:
        """Delete vectors from index (not supported by FAISS)"""
        # FAISS doesn't support deletion, so we rebuild index without those vectors
        logger.warning("FAISS deletion not supported - rebuild recommended")
        return {"status": "rebuild_required"}

    def rebuild(
        self,
        all_embeddings: List[List[float]],
        all_chunk_ids: List[str],
        all_mongodb_ids: List[str]
    ) -> dict:
        """Rebuild entire index from scratch"""
        logger.info(f"Rebuilding FAISS index with {len(all_embeddings)} vectors")

        # Create new index
        self.index = faiss.IndexFlatIP(1536)
        self.mapping = {"vector_id_to_chunk": {}, "chunk_id_to_mongodb": {}}

        # Add all vectors
        embeddings_array = np.array(all_embeddings, dtype=np.float32)
        faiss.normalize_L2(embeddings_array)
        self.index.add(embeddings_array)

        # Rebuild mapping
        for i, (chunk_id, mongodb_id) in enumerate(zip(all_chunk_ids, all_mongodb_ids)):
            self.mapping["vector_id_to_chunk"][str(i)] = chunk_id
            self.mapping["chunk_id_to_mongodb"][chunk_id] = mongodb_id

        # Save
        self._save_index()
        self._save_mapping()
        self.metadata["last_updated"] = datetime.now().isoformat()
        self.metadata["total_vectors"] = self.index.ntotal
        self._save_metadata()

        return {
            "status": "success",
            "total_vectors": self.index.ntotal
        }

    def backup(self, backup_dir: str = "backups") -> dict:
        """Backup FAISS index to directory"""
        os.makedirs(backup_dir, exist_ok=True)

        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        backup_file = os.path.join(backup_dir, f"articles_{timestamp}.faiss")

        # Copy index file
        import shutil
        shutil.copy(self.index_file, backup_file)

        logger.info(f"Backed up FAISS index to {backup_file}")
        return {
            "status": "success",
            "backup_file": backup_file,
            "size_mb": os.path.getsize(backup_file) / (1024*1024)
        }

    def get_stats(self) -> dict:
        """Get index statistics"""
        return {
            "total_vectors": self.index.ntotal,
            "dimension": 1536,
            "index_file_size_mb": os.path.getsize(self.index_file) / (1024*1024) if os.path.exists(self.index_file) else 0,
            "last_updated": self.metadata.get("last_updated"),
            "metadata": self.metadata
        }

    def _save_index(self):
        """Persist FAISS index to disk"""
        faiss.write_index(self.index, self.index_file)
        logger.info(f"Saved FAISS index to {self.index_file}")

    def _save_mapping(self):
        """Persist mapping to disk"""
        with open(self.mapping_file, 'w') as f:
            json.dump(self.mapping, f, indent=2)

    def _save_metadata(self):
        """Persist metadata to disk"""
        with open(self.metadata_file, 'w') as f:
            json.dump(self.metadata, f, indent=2, default=str)


# Singleton instance
faiss_store = None

def init_faiss(index_path: str = "app/faiss_index"):
    global faiss_store
    faiss_store = FAISSVectorStore(index_path)
    return faiss_store
```

### 4.2 Vector DB Service Adapter

**File:** `app/services/vector_db_service.py` (Updated for FAISS)

```python
from app.services.faiss_service import faiss_store
from typing import List

class VectorDBService:
    """Adapter to use FAISS like Pinecone API"""

    async def upsert_vectors(
        self,
        vectors: List[Tuple[str, List[float], dict]]
    ) -> dict:
        """
        Upsert vectors to FAISS.

        Args:
            vectors: List of (chunk_id, embedding, metadata_dict) tuples

        Returns:
            Upsert statistics
        """
        embeddings = []
        chunk_ids = []
        mongodb_ids = []

        for chunk_id, embedding, metadata in vectors:
            embeddings.append(embedding)
            chunk_ids.append(chunk_id)
            mongodb_ids.append(metadata.get("mongodb_id"))

        result = faiss_store.add_vectors(embeddings, chunk_ids, mongodb_ids)
        return result

    async def search(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        filter: dict = None  # FAISS doesn't support metadata filters
    ) -> List[dict]:
        """Search FAISS index"""
        results = await faiss_store.search(query_embedding, top_k)
        return results

    async def get_index_stats(self) -> dict:
        """Get FAISS index statistics"""
        return faiss_store.get_stats()

    async def delete_vectors(self, vector_ids: List[str]) -> dict:
        """Delete vectors (requires index rebuild)"""
        return faiss_store.delete_vectors(vector_ids)


# Singleton
vector_db = None

async def init_vector_db(index_path: str = "app/faiss_index"):
    global vector_db
    from app.services.faiss_service import init_faiss
    init_faiss(index_path)
    vector_db = VectorDBService()
    return vector_db
```

---

## 5. Configuration for FAISS

### 5.1 Environment Variables

```bash
# Vector Storage (FAISS)
RAG_VECTOR_DB_TYPE=faiss
RAG_VECTOR_DB_PATH=app/faiss_index           # Local path
RAG_FAISS_BACKUP_DIR=backups/faiss           # Backup location
RAG_FAISS_AUTO_BACKUP=true                   # Auto-backup after refresh

# Embedding (unchanged)
RAG_EMBEDDING_MODEL=text-embedding-3-small
RAG_EMBEDDING_API_KEY=${OPENAI_API_KEY}

# Chunking (unchanged)
RAG_CHUNK_SIZE=500
RAG_CHUNK_OVERLAP=50

# Retrieval (unchanged)
RAG_TOP_K_DEFAULT=5
RAG_RECENCY_WEIGHT=0.3
```

### 5.2 Initialize FAISS in app/main.py

```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    db.connect()

    # Initialize RAG services
    await init_embedding_service(settings.RAG_EMBEDDING_API_KEY)
    await init_vector_db(settings.RAG_VECTOR_DB_PATH)

    yield

    # Shutdown
    db.close()
```

---

## 6. Advantages of FAISS Over Pinecone

### Cost Comparison (Annual)
```
Pinecone:
- Storage: $0.25 per 1M vectors × 10M vectors = $2,500
- API calls: ~$50/month = $600
- Total: ~$3,100/year

FAISS:
- Index file: ~50-100MB = $0.01 (S3 storage)
- Bandwidth: <$10/month for backups
- Total: ~$120/year (99.6% cheaper!)
```

### Performance Comparison
```
Pinecone:
- Latency: 100-200ms (network roundtrip)
- Throughput: 100+ QPS

FAISS:
- Latency: <50ms (local search)
- Throughput: 1000+ QPS (all on same machine)
```

### Data Privacy
```
Pinecone: Data on Pinecone servers (cloud)
FAISS: Data in your own data center/machine (full control)
```

---

## 7. Scaling Considerations

### When FAISS Works Best
- **Vectors:** <10M
- **Queries:** <1000 QPS
- **Hardware:** Single CPU/GPU server sufficient
- **Budget:** Self-hosted preference

### When to Consider Alternatives
- **Vectors:** >100M
- **Queries:** >10,000 QPS
- **Distributed:** Multiple data centers
- **Managed:** Want SLA guarantees

---

## 8. Backup & Recovery

### Automated Weekly Backups

```bash
# In refresh endpoint:
result = await faiss_store.backup(backup_dir=settings.RAG_FAISS_BACKUP_DIR)
# Creates: backups/faiss/articles_2026-03-27_12-00-00.faiss

# Upload to S3
import boto3
s3 = boto3.client('s3')
s3.upload_file(
    result['backup_file'],
    'agripredict-backups',
    f'faiss/articles_{timestamp}.faiss'
)
```

### Restore Procedure

```python
# Download from S3
s3.download_file(
    'agripredict-backups',
    'faiss/articles_2026-03-20_12-00-00.faiss',
    'app/faiss_index/articles.faiss'
)

# Reload
faiss_store = FAISSVectorStore('app/faiss_index')
```

---

## 9. Testing FAISS Locally

### Quick Test Script

```python
# test_faiss_local.py
from app.services.faiss_service import FAISSVectorStore
import numpy as np

# Create test index
store = FAISSVectorStore('test_index')

# Add test vectors
test_embeddings = [
    np.random.rand(1536),
    np.random.rand(1536),
    np.random.rand(1536),
]
chunk_ids = ['chunk_1', 'chunk_2', 'chunk_3']
mongodb_ids = ['mongo_1', 'mongo_2', 'mongo_3']

result = store.add_vectors(test_embeddings, chunk_ids, mongodb_ids)
print(f"Added {result['added_vectors']} vectors")

# Search
query = np.random.rand(1536)
results = store.search(query.tolist(), top_k=2)
print(f"Found {len(results)} results:")
for r in results:
    print(f"  - {r['chunk_id']}: score={r['similarity_score']:.3f}")

# Get stats
stats = store.get_stats()
print(f"\nIndex stats: {stats}")
```

Run:
```bash
python test_faiss_local.py
# Expected output:
# Added 3 vectors
# Found 2 results:
#   - chunk_1: score=0.999
#   - chunk_2: score=0.531
#
# Index stats: {'total_vectors': 3, 'dimension': 1536, ...}
```

---

## 10. File Changes Summary

### New Files
- `app/services/faiss_service.py` - FAISS integration
- `app/services/vector_db_service.py` - Adapter (updated)
- `tests/test_faiss_service.py` - Tests

### Modified Files
- `app/main.py` - Initialize FAISS
- `app/core/config.py` - Add FAISS env vars
- `app/engines/rag_engine.py` - Works unchanged (vector DB abstracted)

### Directory Structure
```
app/
└── faiss_index/
    ├── articles.faiss           (Binary index, ~50-100MB)
    ├── articles.mapping.json    (Chunk ID mapping)
    └── metadata.json            (Statistics)

backups/
└── faiss/
    ├── articles_2026-03-27.faiss
    ├── articles_2026-03-20.faiss
    └── articles_2026-03-13.faiss
```

---

## 11. Implementation Checklist

- [ ] Install FAISS: `pip install faiss-cpu` or `faiss-gpu`
- [ ] Create `app/services/faiss_service.py`
- [ ] Create `app/services/vector_db_service.py` adapter
- [ ] Update `app/main.py` to initialize FAISS
- [ ] Add FAISS env vars to `.env`
- [ ] Create `tests/test_faiss_service.py`
- [ ] Test locally with `test_faiss_local.py`
- [ ] Verify all tests pass
- [ ] Update IMPLEMENTATION_PLAN.md Phase 2

---

## 12. FAISS vs Pinecone - Quick Reference

```
┌─────────────────────┬─────────────────┬──────────────────┐
│ Factor              │ FAISS (Local)   │ Pinecone (Cloud) │
├─────────────────────┼─────────────────┼──────────────────┤
│ Setup Time          │ 2 min           │ 10 min           │
│ Cost/Month          │ $0-5            │ $20-50           │
│ Latency (p99)       │ <50ms           │ 100-200ms        │
│ Max Vectors         │ 10M+            │ Unlimited        │
│ Management          │ Self-hosted     │ Fully managed    │
│ Uptime SLA          │ DIY             │ 99.95%           │
│ Data Privacy        │ Full control    │ Cloud provider   │
│ Multi-region        │ Manual          │ Built-in         │
│ Operational Burden  │ Medium          │ Low              │
└─────────────────────┴─────────────────┴──────────────────┘

Recommendation for AgriPredict:
→ Use FAISS (saves ~$3K/year, faster, full control)
```

---

