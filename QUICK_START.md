# RAG System - Quick Start & Developer Guide

---

## 🚀 Quick Start for Developers

### Phase-by-Phase Quick Reference

#### Phase 1: Foundation (Week 1)
```bash
# 1. Setup MongoDB
# In MongoDB Atlas/Local:
db.createCollection("articles_index")
db.createCollection("embedding_metadata")

# 2. Create Python files
touch app/schemas/rag.py
touch app/services/chunking_service.py
touch app/engines/rag_engine.py
touch app/api/rag_endpoints.py

# 3. Install dependencies
pip install tiktoken

# 4. Run tests
pytest tests/test_chunking_service.py -v
pytest tests/test_rag_engine.py -v

# Expected: All tests passing, mock RAG working
```

#### Phase 2: Vector Integration with FAISS (Week 2)
```bash
# 1. Install FAISS (CPU version)
pip install faiss-cpu
# OR GPU version if available:
# pip install faiss-gpu

# 2. Add to .env
echo "RAG_VECTOR_DB_TYPE=faiss" >> .env
echo "RAG_VECTOR_DB_PATH=app/faiss_index" >> .env
echo "RAG_EMBEDDING_API_KEY=sk-..." >> .env  # OpenAI key

# 3. Create services
touch app/services/faiss_service.py
touch app/services/vector_db_service.py

# 4. Create FAISS index directory
mkdir -p app/faiss_index

# 5. Test FAISS locally
python << 'EOF'
from app.services.faiss_service import FAISSVectorStore
import numpy as np

# Create store
store = FAISSVectorStore('app/faiss_index')

# Add test vectors
embeddings = [np.random.rand(1536) for _ in range(3)]
chunks = ['chunk_1', 'chunk_2', 'chunk_3']
mongodb_ids = ['mongo_1', 'mongo_2', 'mongo_3']

result = store.add_vectors(embeddings, chunks, mongodb_ids)
print(f"✅ Added {result['added_vectors']} vectors to FAISS")

# Test search
query = np.random.rand(1536)
results = store.search(query.tolist(), top_k=2)
print(f"✅ Search found {len(results)} results")

# Check stats
stats = store.get_stats()
print(f"✅ Index has {stats['total_vectors']} vectors")
EOF

# Expected: All three ✅ checks pass
```

#### Phase 3: Scraper Pipeline (Week 3)
```bash
# 1. Create scraper & indexing services
touch app/services/scraper_service.py
touch app/services/indexing_service.py

# 2. Test dry-run
curl -X POST http://localhost:8000/v1/embeddings/refresh \
  -H "X-Admin-Token: YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"dry_run": true}'

# 3. Run full refresh
curl -X POST http://localhost:8000/v1/embeddings/refresh \
  -H "X-Admin-Token: YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{}'

# Expected: 50+ articles indexed, vectors in Pinecone
```

#### Phase 4: Chat Integration (Week 4)
```bash
# 1. Update chat endpoint
# Modify: app/api/endpoints.py - add use_rag parameter

# 2. Build frontend components
mkdir -p src/components/rag
touch src/components/RAGToggle.jsx
touch src/components/RAGPanel.jsx
touch src/components/RAGPanel.css

# 3. Test chat with RAG
curl -X POST "http://localhost:8000/v1/chat?query=ginger%20market&use_rag=true" \
  -H "Authorization: Bearer YOUR_TOKEN"

# Expected: RAG articles in response stream
```

#### Phase 5: Production (Week 5)
```bash
# 1. Setup GitHub Actions
mkdir -p .github/workflows
touch .github/workflows/weekly-embedding-refresh.yml

# 2. Configure monitoring
# - Set up DataDog/New Relic dashboard
# - Configure Slack alerts

# 3. Deploy to production
git push origin main
# GitHub Actions runs tests + deploys

# 4. Verify
curl https://agripredict.api/v1/embeddings/status

# Expected: System healthy, next CRON in 7 days
```

---

## 📋 Key Endpoints

| Endpoint | Method | Purpose | Auth |
|----------|--------|---------|------|
| `/v1/embeddings/search` | POST | Debug RAG search | User |
| `/v1/embeddings/refresh` | POST | Weekly sync | Admin Token |
| `/v1/embeddings/status` | GET | System health | User |
| `/v1/embeddings/health` | GET | Health check | None |
| `/v1/chat` | POST | Chat with RAG | User |

---

## 🐛 Common Issues & Fixes

### "Vector dimension mismatch"
```python
# Problem: Expected 1536, got 384
# Fix: Check embedding model in config
RAG_EMBEDDING_MODEL=text-embedding-3-small  # 1536 dims
# NOT text-embedding-ada-002  # 1536 dims but different
```

### "Pinecone connection timeout"
```python
# Problem: Can't connect to Pinecone
# Fix: Verify API key and region
RAG_VECTOR_DB_URL=https://api.pinecone.io
RAG_VECTOR_DB_API_KEY=correct_key

# Test:
from pinecone import Pinecone
pc = Pinecone(api_key=key)
pc.list_indexes()  # Should return agripredict-prod
```

### "Articles not appearing in search"
```python
# Problem: Scraped articles don't show up in RAG
# Debug steps:
1. Check MongoDB: db.articles_index.count()
2. Check Pinecone: index.describe_index_stats()
3. Run manual search: curl /v1/embeddings/search?query=test

# Common cause: Refresh job didn't run
# Fix: Manually trigger:
curl -X POST /v1/embeddings/refresh \
  -H "X-Admin-Token: YOUR_TOKEN"
```

### "OpenAI rate limit exceeded"
```python
# Problem: Too many embedding requests
# Fix: Add rate limiting
# In embedding_service.py:
await asyncio.sleep(0.1)  # 100ms delay between batches

# Monitor costs:
curl /v1/embeddings/status  # Shows total_tokens
```

### "Chat doesn't use RAG even when enabled"
```python
# Problem: use_rag=true but no articles returned
# Debug:
1. Check /v1/embeddings/status - articles > 0?
2. Check /v1/embeddings/search?query=xxx - returns results?
3. Check browser console - rag_results event received?

# Common cause: No articles indexed yet
# Fix: Run /v1/embeddings/refresh first
```

---

## 📊 Performance Tuning

### Slow Vector Search (>1000ms)
```python
# Problem: Vector search slow
# Causes:
1. Too large dimension (use text-embedding-3-small not large)
2. Too large top_k (use 5, not 20)
3. Pinecone quota exceeded

# Fixes:
# Reduce dimension in config:
RAG_EMBEDDING_MODEL=text-embedding-3-small  # 1536 dims

# Cache frequently searched vectors:
# In rag_engine.py:
@cache(ttl=3600)
async def retrieve_context(query, ...):
    ...
```

### Slow Scraping (>10 minutes)
```python
# Problem: Weekly refresh takes too long
# Causes:
1. Too many articles to scrape
2. Rate limiting from mundus-agri.eu
3. Embedding API bottleneck

# Fixes:
# Increase batch size:
SCRAPER_BATCH_SIZE=20  # default 10

# Parallelize embeddings:
# In embedding_service.py - use concurrent requests

# Reduce categories:
# Only scrape "spices" if time-constrained
```

### High Embedding Costs
```python
# Problem: OpenAI bills too high
# Costs: ~$0.02 per 1M tokens

# Optimization:
# 1. Cache embeddings for duplicate queries
# 2. Use smaller chunks (shorter text = fewer tokens)
# 3. Use text-embedding-3-small (not large)

# Monitor:
await embedding_service.get_cost_estimate()
# Shows: {"total_tokens": 50000, "cost_usd": 0.001}
```

---

## 🧪 Testing Commands

```bash
# Run all tests
pytest tests/ -v

# Run specific test file
pytest tests/test_chunking_service.py -v

# Run with coverage
pytest tests/ --cov=app --cov-report=html

# Run only fast tests (skip integration tests)
pytest tests/ -m "not slow"

# Debug a failing test
pytest tests/test_chunking_service.py::test_multi_chunk_article -vv --pdb

# Validate chunking with real data
python scripts/validate_chunking.py

# Test RAG end-to-end
python scripts/test_rag_end_to_end.py

# Load test
locust -f load_test.py --host=http://localhost:8000 --users=50
```

---

## 📝 Sample API Calls

### Search for Articles
```bash
curl -X POST http://localhost:8000/v1/embeddings/search \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What is the ginger market trend?",
    "top_k": 5,
    "recency_weight": 0.3
  }' | jq '.data.results[0]'
```

### Chat with RAG
```bash
curl -N http://localhost:8000/v1/chat \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -G \
  --data-urlencode "query=What's happening in spices market?" \
  --data-urlencode "use_rag=true" \
  --data-urlencode "rag_top_k=5"

# -N disables buffering, shows stream in real-time
```

### Trigger Manual Refresh
```bash
curl -X POST http://localhost:8000/v1/embeddings/refresh \
  -H "Authorization: Bearer YOUR_ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "force_full_reindex": false,
    "categories": ["spices", "oilseeds"],
    "dry_run": false
  }' | jq .
```

### Check System Health
```bash
curl http://localhost:8000/v1/embeddings/health | jq .

# Expected output:
# {
#   "status": "healthy",
#   "checks": {
#     "last_sync_age_days": 2,
#     "total_articles": 97,
#     "vector_db_connected": true,
#     "openai_available": true
#   },
#   "alerts": []
# }
```

---

## 🔧 Configuration Quick Reference

### Required Environment Variables
```bash
# OpenAI (for embeddings)
RAG_EMBEDDING_API_KEY=sk-...

# Pinecone (vector DB)
RAG_VECTOR_DB_API_KEY=pcn-...
RAG_VECTOR_DB_URL=https://api.pinecone.io

# Mundus Agri (scraper)
MUNDUS_AGRI_EMAIL=your-email@example.com
MUNDUS_AGRI_PASSWORD=your-password

# Admin authentication
BACKEND_ADMIN_TOKEN=super-secret-token-123

# Optional: Tuning
RAG_CHUNK_SIZE=500               # tokens
RAG_CHUNK_OVERLAP=50             # tokens
RAG_RECENCY_WEIGHT=0.3           # 0-1
RAG_TOP_K_DEFAULT=5              # articles per search
```

### Set Environment Variables (Local Development)
```bash
# 1. Create .env file
cp .env.template .env

# 2. Add your keys
nano .env

# 3. Load in Python
from dotenv import load_dotenv
load_dotenv()
```

---

## 📚 File Organization

```
Key Implementation Files:

Phase 1 (Foundation):
- app/schemas/rag.py              ← Data models
- app/services/chunking_service.py ← Chunk articles
- app/engines/rag_engine.py        ← RAG logic
- app/api/rag_endpoints.py         ← API routes

Phase 2 (Vectors):
- app/services/embedding_service.py ← OpenAI integration
- app/services/vector_db_service.py ← Pinecone integration

Phase 3 (Scraper):
- app/services/scraper_service.py   ← Web scraper
- app/services/indexing_service.py  ← Index pipeline

Phase 4 (Chat):
- (Modified) app/api/endpoints.py   ← Chat endpoint
- (Modified) app/agents/graph.py    ← Agent integration
- src/components/RAGToggle.jsx      ← UI toggle
- src/components/RAGPanel.jsx       ← Results display

Phase 5 (Ops):
- .github/workflows/weekly-embedding-refresh.yml
- app/services/monitoring_service.py
- docs/RAG_SYSTEM.md
- docs/OPERATION.md
```

---

## ✅ Daily Standby Checklist

### Daily (5 min check)
```bash
# 1. Is system healthy?
curl https://api.agripredict.com/v1/embeddings/health

# Expected: "status": "healthy"
# If unhealthy: Check logs, alert team

# 2. Recent errors?
# Check application logs for RAG-related errors
grep "RAG\|embedding\|pinecone" /var/log/app.log | tail -20

# 3. Vector DB responding?
# Pinecone dashboard: check request count, latency
```

### Weekly (Before CRON job)
```bash
# 1. CRON scheduled correctly?
# GitHub Actions: Check workflow is active

# 2. Manually test refresh?
curl -X POST /v1/embeddings/refresh \
  -H "X-Admin-Token: YOUR_TOKEN" \
  -d '{"dry_run": true}'

# Should complete in <5 minutes

# 3. Check costs
# OpenAI: Verify embedding costs reasonable
# Pinecone: Verify index size growing
```

### Monthly (First of month)
```bash
# 1. Review performance metrics
# Check latency: should be <500ms p99
# Check uptime: should be 99.9%

# 2. Review user feedback
# Are retrieved articles relevant?
# Any complaints about RAG?

# 3. Review costs
# Embedding costs: trending up/down?
# Pinecone storage: how much used?

# 4. Plan optimizations
# Slow searches? Enable caching
# High costs? Reduce chunk size
# Low relevance? Adjust recency_weight
```

---

## 🎯 Success Criteria by Week

| Week | Milestone | Verification |
|------|-----------|--------------|
| 1 | Chunking working | Tests passing, 100+ chunks from sample articles |
| 2 | Vectors indexing | Pinecone has 400+ vectors, search works |
| 3 | Scraper running | 50+ new articles indexed, status endpoint shows data |
| 4 | Chat integration | User clicks toggle, sees articles, RAG works |
| 5 | Production ready | CRON running, monitoring active, team trained |

---

## 📞 Getting Help

### Common Questions

**Q: How often do articles get updated?**
A: Weekly, every Monday 00:00 UTC via GitHub Actions CRON job

**Q: Can I manually trigger the refresh?**
A: Yes! POST /v1/embeddings/refresh with admin token

**Q: What if an article is wrong/outdated?**
A: Articles come from mundus-agri.eu (public source). We only index, don't verify.

**Q: How much does it cost to run?**
A: ~$20-40/month (OpenAI $0.02/M tokens + Pinecone free tier)

**Q: Can I tune the recency bias?**
A: Yes! Set RAG_RECENCY_WEIGHT (0=no bias, 1=only recent)

### Debugging Commands

```bash
# See what's in MongoDB
mongo agripredict
> db.articles_index.countDocuments()
> db.articles_index.findOne()

# See what's in Pinecone
python -c "
from pinecone import Pinecone
pc = Pinecone(api_key='xxx')
idx = pc.Index('agripredict-prod')
print(idx.describe_index_stats())
"

# Test embedding service
python -c "
from app.services.embedding_service import embedding_service
import asyncio
result = asyncio.run(embedding_service.embed_text('test'))
print(f'Embedding dim: {len(result)}')
"

# Test vector search
python -c "
from app.services.vector_db_service import vector_db
import asyncio
results = asyncio.run(vector_db.search([0.1]*1536, top_k=3))
print(f'Found {len(results)} results')
"
```

---

**Last Updated:** March 27, 2026
**Status:** Ready to Use

