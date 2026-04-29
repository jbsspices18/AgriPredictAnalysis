# AgriPredict RAG System - Complete Documentation

**Status:** ✅ Ready for Implementation (FAISS-based)
**Last Updated:** March 27, 2026

---

## 📚 Documentation Structure

This package contains **5 comprehensive documents** to guide your RAG system implementation:

### 1. **SPECS.md** - System Specification
- System architecture with diagrams
- API endpoint specifications with examples
- Data models and schemas
- Configuration guide
- Performance targets and SLOs
- Security considerations

**When to use:** Design review, architecture decisions, documentation reference

### 2. **IMPLEMENTATION_PLAN.md** - 5-Phase Implementation
Detailed step-by-step guide with:
- **Phase 1 (Week 1):** Foundation - MongoDB, chunking, RAG engine stub
- **Phase 2 (Week 2):** Vector Integration - FAISS setup, embeddings
- **Phase 3 (Week 3):** Scraper Pipeline - Automated weekly refresh
- **Phase 4 (Week 4):** Chat Integration - UI toggle, streaming RAG results
- **Phase 5 (Week 5):** Production - Monitoring, CRON, deployment

Each phase includes:
- Specific tasks with time estimates
- Code snippets ready to copy/paste
- Acceptance criteria
- Testing procedures
- Success checklist

**When to use:** Daily implementation guide, task assignment, progress tracking

### 3. **FAISS_ARCHITECTURE.md** - Vector Storage with FAISS
Complete guide to FAISS-based embedding storage:
- Why FAISS over Pinecone (97% cost savings)
- Storage architecture and file format
- FAISS service implementation (copy-paste ready)
- Backup and recovery procedures
- Performance tuning
- Scaling considerations

**When to use:** Understanding FAISS, implementation details, troubleshooting

### 4. **FAISS_vs_PINECONE.md** - Technology Decision
Detailed comparison:
- Cost analysis (FAISS: $50/year vs Pinecone: $3,100/year)
- Architecture differences
- Operations complexity
- Scaling scenarios
- Migration path (if needed)
- FAQ and decision tree

**When to use:** Understanding the choice, justifying to stakeholders, future migrations

### 5. **QUICK_START.md** - Developer Reference
Quick commands and troubleshooting:
- Phase-by-phase bash commands
- All API endpoints with curl examples
- Common issues and fixes
- Performance tuning tips
- Testing commands
- Daily/weekly checklists
- Success criteria by week

**When to use:** Getting started, daily development, troubleshooting

---

## 🚀 Quick Start (5 Minutes)

### Phase 1: Setup
```bash
# 1. Create database collections
mongo agripredict
> db.createCollection("articles_index")
> db.createCollection("embedding_metadata")

# 2. Install dependencies
pip install tiktoken

# 3. Create core files
touch app/schemas/rag.py
touch app/services/chunking_service.py
touch app/engines/rag_engine.py
touch app/api/rag_endpoints.py

# 4. Run tests
pytest tests/test_chunking_service.py -v
```

### Phase 2: FAISS Vector Storage
```bash
# 1. Install FAISS
pip install faiss-cpu

# 2. Create FAISS service
touch app/services/faiss_service.py
mkdir -p app/faiss_index

# 3. Add OpenAI key
echo "RAG_EMBEDDING_API_KEY=sk-..." >> .env
echo "RAG_VECTOR_DB_TYPE=faiss" >> .env
echo "RAG_VECTOR_DB_PATH=app/faiss_index" >> .env

# 4. Test locally
python scripts/test_faiss_local.py
```

### Phase 3: Scraper & Indexing
```bash
# 1. Create scraper
touch app/services/scraper_service.py
touch app/services/indexing_service.py

# 2. Test refresh endpoint
curl -X POST http://localhost:8000/v1/embeddings/refresh \
  -H "X-Admin-Token: YOUR_TOKEN"
```

### Phase 4: Chat UI Integration
```bash
# 1. Update chat endpoint to support use_rag parameter
# 2. Create RAG UI components
touch src/components/RAGToggle.jsx
touch src/components/RAGPanel.jsx

# 3. Test in browser
# Toggle RAG, ask question, see articles appear
```

### Phase 5: Production
```bash
# 1. Setup CRON job
# Create .github/workflows/weekly-embedding-refresh.yml

# 2. Deploy
git push origin main
# GitHub Actions runs tests + deploys

# 3. Verify
curl https://api.agripredict.com/v1/embeddings/status
```

---

## 📊 Architecture Overview

```
┌──────────────────────────────────────────────────┐
│           Frontend Chat UI (React)               │
│  ┌──────────────────────────────────────────┐   │
│  │ [Query Input] [RAG Toggle ✓]             │   │
│  │ [Chat Messages]                          │   │
│  │ [Market Articles Panel] (if RAG enabled) │   │
│  └──────────────────────────────────────────┘   │
└──────────────────┬───────────────────────────────┘
                   │
                   ▼
        ┌──────────────────────┐
        │  FastAPI Backend     │
        │  /v1/chat endpoint   │
        └──────────┬───────────┘
                   │
        ┌──────────┴──────────┐
        │                     │
    ┌───▼──────────┐   ┌─────▼────────────┐
    │ Agent Graph  │   │ RAG Engine       │
    │ (Forecast,   │   │ ├─ FAISS search  │
    │  Analytics)  │   │ ├─ Recency bias  │
    │              │   │ └─ Context build │
    └──────────────┘   └────────┬─────────┘
                                │
                ┌───────────────┼───────────────┐
                │               │               │
         ┌──────▼──────┐ ┌─────▼─────┐ ┌──────▼──────┐
         │ FAISS Index │ │  MongoDB  │ │ spices.json │
         │ (articles.  │ │ Articles  │ │ oilseeds.   │
         │ faiss file) │ │ metadata  │ │ json        │
         └─────────────┘ └───────────┘ └─────────────┘
```

---

## 📁 Directory Structure

```
AGRIPREDICT_BACKEND/
├── app/
│   ├── faiss_index/                    ← Embedding storage (FAISS)
│   │   ├── articles.faiss              ← Binary index (~50-100MB)
│   │   ├── articles.mapping.json       ← Vector ID → Chunk mapping
│   │   └── metadata.json               ← Statistics
│   ├── api/
│   │   ├── endpoints.py                (MODIFIED - add RAG to /chat)
│   │   ├── rag_endpoints.py            (NEW - /embeddings/*)
│   │   └── api.py                      (MODIFIED - register router)
│   ├── services/
│   │   ├── chunking_service.py         (NEW - text chunking)
│   │   ├── embedding_service.py        (NEW - OpenAI API)
│   │   ├── faiss_service.py            (NEW - FAISS integration)
│   │   ├── vector_db_service.py        (NEW - adapter layer)
│   │   ├── scraper_service.py          (NEW - web scraper)
│   │   ├── indexing_service.py         (NEW - indexing pipeline)
│   │   └── monitoring_service.py       (NEW - health checks)
│   ├── engines/
│   │   └── rag_engine.py               (NEW - RAG logic)
│   ├── schemas/
│   │   ├── rag.py                      (NEW - data models)
│   │   └── chat.py                     (MODIFIED - add rag_articles)
│   └── core/
│       └── config.py                   (MODIFIED - add RAG env vars)
├── tests/
│   ├── test_chunking_service.py        (NEW)
│   ├── test_faiss_service.py           (NEW)
│   ├── test_embedding_service.py       (NEW)
│   ├── test_rag_engine.py              (NEW)
│   ├── test_scraper_service.py         (NEW)
│   ├── test_indexing_service.py        (NEW)
│   ├── test_chat_with_rag.py           (NEW)
│   └── load_test.py                    (NEW)
├── scripts/
│   ├── validate_chunking.py            (NEW - Phase 1)
│   ├── test_faiss_local.py             (NEW - Phase 2)
│   └── test_rag_end_to_end.py          (NEW - Phase 4)
├── docs/
│   ├── RAG_SYSTEM.md                   (NEW - arch guide)
│   ├── OPERATION.md                    (NEW - runbooks)
│   ├── SPECS.md                        (NEW - specifications)
│   ├── IMPLEMENTATION_PLAN.md          (NEW - implementation)
│   ├── FAISS_ARCHITECTURE.md           (NEW - FAISS guide)
│   └── FAISS_vs_PINECONE.md            (NEW - comparison)
├── .github/
│   └── workflows/
│       └── weekly-embedding-refresh.yml (NEW - CRON job)
├── backups/
│   └── faiss/                          (NEW - index backups)
│       ├── articles_2026-03-27.faiss
│       ├── articles_2026-03-20.faiss
│       └── ...
└── requirements.txt                     (MODIFIED - add dependencies)

FRONTEND/
└── src/
    └── components/
        ├── RAGToggle.jsx               (NEW - toggle button)
        ├── RAGPanel.jsx                (NEW - results display)
        ├── RAGPanel.css                (NEW - styling)
        └── ChatInterface.jsx           (MODIFIED - integrate RAG)
```

---

## 🎯 Key Components

### FAISS Vector Storage (New)
```
Instead of Pinecone cloud:
✅ Local FAISS index (articles.faiss file)
✅ Cost: $50/year (vs $3,100/year Pinecone)
✅ Speed: <50ms search (vs 100-200ms cloud)
✅ Privacy: Full data control
✅ Scaling: Works to 10M+ vectors
```

### Embedding Pipeline (New)
```
1. Chunk articles (500 tokens, 50 overlap)
2. Generate embeddings (OpenAI API)
3. Add to FAISS index
4. Store metadata in MongoDB
5. Backup to S3/Git
6. Update weekly via CRON
```

### Chat Integration (Modified)
```
User toggles RAG:
1. Query embedded
2. FAISS search (top-5 articles)
3. Inject into agent prompt
4. LLM generates answer with context
5. Stream articles + response to frontend
```

---

## ⚙️ Configuration

### Environment Variables
```bash
# Vector Storage (FAISS)
RAG_VECTOR_DB_TYPE=faiss
RAG_VECTOR_DB_PATH=app/faiss_index
RAG_FAISS_AUTO_BACKUP=true

# Embeddings
RAG_EMBEDDING_API_KEY=sk-...          # OpenAI
RAG_EMBEDDING_MODEL=text-embedding-3-small

# Chunking
RAG_CHUNK_SIZE=500                     # tokens
RAG_CHUNK_OVERLAP=50                   # tokens

# Retrieval
RAG_TOP_K_DEFAULT=5
RAG_RECENCY_WEIGHT=0.3                 # 0-1

# Scraper
MUNDUS_AGRI_EMAIL=your@email.com
MUNDUS_AGRI_PASSWORD=password

# Admin
BACKEND_ADMIN_TOKEN=super-secret-token
```

---

## 📈 Performance Targets

| Metric | Target | Notes |
|--------|--------|-------|
| Search Latency (p99) | <100ms | FAISS local search |
| Embedding Generation | <500ms | OpenAI API |
| Chat Response | <2s | Total end-to-end |
| Weekly Sync | <5 min | Scrape + embed + index |
| Uptime | 99.9% | DIY, backed by backups |
| Cost/Year | ~$50 | FAISS + OpenAI only |

---

## 🔄 Weekly Schedule

```
Every Monday 00:00 UTC:

00:00 - GitHub Actions CRON trigger
00:01 - Backend /embeddings/refresh called
00:05 - New articles scraped (if any)
00:10 - Articles chunked & embedded
00:15 - FAISS index updated
00:20 - MongoDB metadata stored
00:25 - Index backed up to S3
00:30 - Complete, metrics logged
```

---

## ✅ Success Checklist (By Week)

### Week 1 - Foundation ✓
- [ ] MongoDB collections created
- [ ] Chunking service tested
- [ ] RAG engine mock working
- [ ] Endpoints responding
- [ ] All unit tests passing

### Week 2 - FAISS Integration ✓
- [ ] FAISS installed and working
- [ ] 100+ test vectors indexed
- [ ] Search latency <50ms
- [ ] Embedding API functional
- [ ] Integration tests passing

### Week 3 - Scraper ✓
- [ ] Scraper fetches articles
- [ ] Indexing pipeline complete
- [ ] 50+ articles in MongoDB
- [ ] 200+ chunks in FAISS
- [ ] Weekly refresh tested

### Week 4 - Chat UI ✓
- [ ] RAG toggle in chat interface
- [ ] Articles display in UI
- [ ] Chat uses RAG context
- [ ] Fallback works without RAG
- [ ] E2E tests passing

### Week 5 - Production ✓
- [ ] CRON job running
- [ ] Health checks active
- [ ] Monitoring configured
- [ ] Team trained
- [ ] Documentation complete
- [ ] System live!

---

## 🚨 Common Issues & Fixes

### "FAISS index file corrupted"
```python
# Rebuild from MongoDB:
from app.services.faiss_service import FAISSVectorStore
from app.services.embedding_service import embedding_service

# Get all chunks from MongoDB
chunks = db['articles_index'].find({})

# Re-embed
embeddings = [await embedding_service.embed_text(chunk['content'])
              for chunk in chunks]

# Rebuild FAISS
faiss_store.rebuild(embeddings, chunk_ids, mongo_ids)
```

### "Search returns no results"
```bash
# Check FAISS has vectors:
python -c "
from app.services.faiss_service import FAISSVectorStore
store = FAISSVectorStore()
print(f'Total vectors: {store.index.ntotal}')
"

# Check MongoDB has articles:
mongo agripredict
> db.articles_index.count()

# If 0: Run refresh
curl -X POST /v1/embeddings/refresh \
  -H "X-Admin-Token: YOUR_TOKEN"
```

### "OpenAI API rate limit"
```bash
# Add backoff:
# In embedding_service.py:
await asyncio.sleep(0.1)  # 100ms between batches

# Monitor costs:
curl /v1/embeddings/status  # Shows total_tokens
```

---

## 📞 Need Help?

1. **Implementation question?** → Check IMPLEMENTATION_PLAN.md (Phase + Task)
2. **FAISS question?** → Check FAISS_ARCHITECTURE.md
3. **Architecture question?** → Check SPECS.md
4. **Troubleshooting?** → Check QUICK_START.md (Common Issues)
5. **Why FAISS?** → Check FAISS_vs_PINECONE.md

---

## 🎓 Learning Path

For a developer new to the system:

1. **Read:** SPECS.md (15 min) - Understand what we're building
2. **Read:** FAISS_ARCHITECTURE.md (20 min) - Understand storage
3. **Follow:** QUICK_START.md Phase 1 (1 hour) - Set up locally
4. **Follow:** QUICK_START.md Phase 2 (1 hour) - Get FAISS working
5. **Read:** IMPLEMENTATION_PLAN.md Phase 1 (30 min) - Deep dive
6. **Code:** Start implementing Phase 1 tasks
7. **Test:** Run unit tests frequently
8. **Repeat:** For each phase

Total onboarding: ~4-5 hours to be productive

---

## 📦 What's Included

✅ **Complete Specification** (SPECS.md)
✅ **5-Phase Implementation Plan** (IMPLEMENTATION_PLAN.md)
✅ **FAISS Architecture Guide** (FAISS_ARCHITECTURE.md)
✅ **Technology Comparison** (FAISS_vs_PINECONE.md)
✅ **Developer Quick Reference** (QUICK_START.md)
✅ **Code Snippets** (40+ ready-to-use examples)
✅ **Test Templates** (Unit, integration, E2E)
✅ **Deployment Checklist** (Pre/during/post)
✅ **Monitoring Guide** (Health checks, alerts)
✅ **Troubleshooting Guide** (10+ common issues)

---

## 🚀 Ready to Build?

**Next Step:** Open IMPLEMENTATION_PLAN.md and start Phase 1!

```bash
# Quick start:
1. Create MongoDB collections
2. Install dependencies (tiktoken)
3. Create chunking_service.py
4. Run tests
5. Proceed to Phase 2

Estimated time: 8-10 weeks for full production system
Team size: 1-2 developers
Complexity: Medium (integration of existing components)
Cost: ~$50/year (FAISS + OpenAI)
```

---

**Version:** 1.0
**Status:** ✅ Ready for Implementation
**Technology:** FAISS (Local), OpenAI (Embeddings), FastAPI, MongoDB, React
**Last Updated:** March 27, 2026

