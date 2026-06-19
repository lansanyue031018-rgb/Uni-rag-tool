# Hermes VecMem

<p align="center">
  <a href="README.zh-CN.md"><img src="https://img.shields.io/badge/Lang-中文-red?style=for-the-badge" alt="中文"></a>
  <a href="https://github.com/xing006/hermes-vecmem/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-green?style=for-the-badge" alt="License: MIT"></a>
  <a href="https://github.com/xing006/hermes-vecmem"><img src="https://img.shields.io/badge/GitHub-hermes--vecmem-181717?style=for-the-badge&logo=github" alt="GitHub"></a>
</p>

**Vector memory provider for [Hermes Agent](https://hermes-agent.nousresearch.com)** — semantic search over stored facts using sqlite-vec. Zero external processes, pure SQLite extension.

---

## Features

| Capability | Description |
|------------|-------------|
| **Semantic search** | Find related memories by meaning via vector similarity, not just keywords |
| **FTS5 keyword search** | Exact match fallback — `vecmem keyword query="..."` |
| **Auto-extraction** | Extract facts from conversation every N turns (LLM + regex fallback) |
| **Memory mirroring** | Built-in `memory` tool writes auto-sync to vector store |
| **Adaptive dimensions** | Auto-detects embedding dimension (384/1024/1536/...), **auto-rebuilds on model change** |
| **Embedding cache** | Deduplicates API calls for repeated text |
| **Three-tier degradation** | API → local model → TF-IDF feature hashing — never crashes |

---

## Architecture

```
User message → sync_turn() → LLM/regex extract facts → embed → store
                                                  ↓
Next turn → prefetch() → embed query → vec_search → top-k → system prompt
```

---

## Installation

### Option 1: Drop into Hermes plugins

```bash
# 1. Copy plugin
cp -r plugins/memory/vecmem $HERMES_HOME/plugins/memory/

# 2. Install Python dependencies
pip install -r requirements.txt

# 3. Configure (see below)
```

> `$HERMES_HOME` defaults to `~/.hermes/` (Linux/macOS) or `~/AppData/Local/hermes/` (Windows).

### Option 2: Install script

```bash
bash install.sh
```

---

## Configuration

In `config.yaml`:

```yaml
memory:
  provider: vecmem
  vecmem:
    embed_mode: api                    # api | local | fallback
    api_base: https://dashscope.aliyuncs.com/compatible-mode/v1
    api_key: ${DASHSCOPE_API_KEY}
    model: text-embedding-v3           # Qwen embedding (1024d)
    top_k: 5                           # prefetch results per turn
    min_score: 0.3                     # minimum similarity threshold
    governance_mode: light             # light | advanced; light is the personal-use default
    llm_extract: true                  # enable LLM-based fact extraction
    llm_model: deepseek-chat           # model for LLM extraction
    sync_interval: 3                   # auto-extract every N turns
```

> **Note**: DeepSeek deprecated their embedding API in mid-2026 (`/embeddings` returns 404). Use Qwen DashScope (`text-embedding-v3`), any OpenAI-compatible endpoint, or local mode instead.

### Embedding modes

| Mode | Config | Deps | Dimension | Quality |
|------|--------|------|-----------|---------|
| API | `embed_mode: api` | httpx | model-dependent (1024/1536) | ⭐⭐⭐⭐⭐ |
| Local | `embed_mode: local` | sentence-transformers | 384 (all-MiniLM-L6-v2) | ⭐⭐⭐⭐ |
| Fallback | auto when API/local fail | none | 384 (feature hashing) | ⭐⭐⭐ |

### Local embedding (optional)

```yaml
    embed_mode: local
    model_name: all-MiniLM-L6-v2
```

Requires: `pip install sentence-transformers`

### LLM extraction

```yaml
    llm_extract: true
    llm_model: deepseek-chat
```

### Dimension auto-migration

When switching embedding models (e.g., from `text-embedding-v3` 1024d to `all-MiniLM-L6-v2` 384d), vecmem automatically:

1. Detects the dimension change
2. Drops the old vector table and sqlite-vec's 5 internal tables
3. Clears the embedding cache and IVF index
4. Rebuilds the vector table with the new dimension
5. Preserves all text memories (dimension-independent)

---

## Usage

### Automatic (no action needed)

- Memories are auto-prefetched each turn based on conversation context
- Built-in memory writes are mirrored to vector store automatically
- Facts are extracted from conversation every N turns

### Manual tool: `vecmem`

| Action | Description |
|--------|-------------|
| `vecmem add content=...` | Store a fact |
| `vecmem search query=...` | Semantic search |
| `vecmem keyword query=...` | Keyword search |
| `vecmem list limit=N` | Recent facts |
| `vecmem archive id=N` | Hide a fact without deleting it |
| `vecmem restore id=N` | Restore an archived fact |
| `vecmem stats` | Memory statistics |

Light mode is the default visible tool surface. Set `governance_mode: advanced` to expose preview/review/audit/plan/index actions: `preview_add`, `review_list`, `approve`, `reject`, `preview_archive`, `preview_restore`, `preview_approve`, `preview_reject`, `create_plan`, `get_plan`, `list_plans`, `apply_plan`, `events`, `build_index`, and `set_probe`.

---

## Phase 1 Module Registry

The modular RAG registry can be inspected without starting Hermes:

```bash
python -m pip install -r vecmem/requirements.txt
python -m uvicorn vecmem.console_api.app:app --host 127.0.0.1 --port 8765
```

Available endpoints:

```txt
GET   /health
GET   /api/modules
GET   /api/modules/health
GET   /api/modules/{category}
PATCH /api/settings/active-modules
```

The Hermes dashboard plugin proxies the module list from the standalone Console
API and renders module status cards. Start the Console API before opening the
dashboard. The proxy defaults to `http://127.0.0.1:8765`; override it when
needed:

```bash
VECMEM_CONSOLE_API_URL=http://127.0.0.1:8765
VECMEM_CONSOLE_API_TIMEOUT_SECONDS=3
```

This process boundary keeps the dashboard plugin independent from the RAG
backend Python package and allows future Vue/Electron clients to use the same
REST API.

Phase 1 registrations are intentionally `coming_soon`; attempts to activate
them return:

```json
{
  "ok": false,
  "code": "COMING_SOON",
  "message": "该模块敬请期待"
}
```

Active-module configuration is in memory only in Phase 1. Database persistence,
migrations, raw messages, chunks, and embeddings are reserved for Phase 2 and
later.

### Minimal RAG vertical slice

The console API now exposes a first working RAG path:

```txt
POST  /api/ingest/message
POST  /api/ingest/demo
POST  /api/search/test
GET   /api/retrieval-logs
GET   /api/rag/health
GET   /api/chunks
GET   /api/chunks/{chunk_id}
PATCH /api/chunks/{chunk_id}
DELETE /api/chunks/{chunk_id}
POST  /api/chunks/{chunk_id}/re-embedding
POST  /api/reindex/embedding
GET   /api/reindex/jobs
POST  /api/eval/seed
GET   /api/eval/queries
POST  /api/eval/run
GET   /api/eval/runs
GET   /api/eval/runs/{run_id}
GET   /api/visualization/chunks
GET   /api/visualization/graph
```

Configure the OpenAI-compatible embedding adapter with process environment
variables. Do not store real keys in the repository:

```bash
VECMEM_EMBEDDING_API_BASE=https://example.test/v1
VECMEM_EMBEDDING_API_KEY=<your-key>
VECMEM_EMBEDDING_MODEL=<embedding-model>
VECMEM_RAG_DB_PATH=data/sqlite/rag-demo.db
VECMEM_RAW_MD_DIR=data/raw-md
```

The minimal pipeline is:

```txt
ingest -> raw_messages/documents/chunks -> daily markdown -> embed -> sqlite_blob_vectorstore
search -> semantic_search / fallback_keyword_only / hybrid_search -> passthrough_reranker -> response
```

`POST /api/ingest/message` is the formal durable ingest path. It stores a raw
message, appends the original content to `VECMEM_RAW_MD_DIR/YYYY-MM-DD.md`,
creates traceable document and chunk rows, and deduplicates by
`source + content_hash` before creating a new chunk. `POST /api/ingest/demo`
is kept for compatibility and delegates to the same service path.

`POST /api/search/test` accepts `retriever_id` values `semantic_search`,
`fallback_keyword_only`, and `hybrid_search`. Hybrid search combines semantic
cosine score with normalized keyword score for a minimal measurable retrieval
quality path. If embedding or vector search is unavailable, semantic and hybrid
requests fall back to keyword retrieval and still pass results through
`passthrough_reranker`.

`GET /api/retrieval-logs` returns recent retrieval calls with `caller`, mode,
`retriever_id`, top K, reranker, fallback reason, and optional debug score
details for WebUI calls. `/api/rag/health` also reports runtime module IDs and
embedding index compatibility so the console can warn when the configured
embedding model needs re-embedding.

`POST /api/reindex/embedding` turns that warning into an executable local
admin flow. It creates a lightweight `embedding_jobs` row and synchronously
rebuilds embeddings for one of three scopes:

```json
{ "scope": "stale" }
```

Supported scopes are `stale`, `model_mismatch`, and `all`. `GET
/api/reindex/jobs` lists recent jobs, and `/api/rag/health` includes
`pending_reembedding_count`, `pending_embedding_jobs`, and
`latest_reindex_job`. This API is intentionally not exposed as a new MCP tool
yet; the agent-facing MCP surface remains stable.

The Vue console includes a RAG admin panel for local debugging: ingest text,
run retrieval tests with selectable retrievers, inspect result scores, inspect
chunks, edit chunk content, soft-delete chunks, manually re-embed edited
chunks, start batch embedding index rebuild jobs, seed basic eval queries, and
run Recall@K/MRR/nDCG checks. Editing a chunk marks its existing embeddings as
`stale`; successful re-embedding restores the chunk to `embedded`. MCP tools
stay limited to the agent-facing health, ingest, and search surface and do not
return the WebUI-only debug score payload.

The stdio MCP adapter is available with:

```bash
python -m vecmem.interface_gateway.mcp_stdio_server
```

Tools:

```txt
rag_health
rag_ingest_message
rag_search
```

### Interface connector registry

The Console API now exposes the interface boundary separately from RAG runtime
logic:

```txt
GET /api/interface/connectors
GET /api/interface/capabilities
```

The connector registry declares which surfaces are agent-facing and which are
WebUI/admin-only. The current stable agent tools remain:

```txt
rag_health
rag_ingest_message
rag_search
```

Chunk editing, soft delete, re-embedding, batch reindex, retrieval logs, and
eval are intentionally marked WebUI/admin-only and are not exposed as MCP
tools in this phase.

### Visualization and connector resilience

The Console API includes read-only visualization endpoints for local debugging:

```txt
GET /api/visualization/chunks
GET /api/visualization/graph
```

`/api/visualization/chunks` returns chunk summaries joined with their raw
message, document, embedding status, stale status, and deleted status.
`/api/visualization/graph` returns a minimal lineage graph in the shape
`raw_message -> document -> chunk -> embedding`. The full knowledge graph and
embedding-space views remain later-stage work.

Codex / Generic MCP remains the only verified live agent path. UniVA, Hermes,
and OpenClaw live integrations are deferred until they are needed. Tests cover
that connector registry failures or unknown connector ids do not break the core
Console API or RAG health path.

---

## Project Structure

```
hermes-vecmem/
├── core/                         ← ModuleInfo, ModuleRegistry, configuration
├── console_api/                  ← Standalone and dashboard-shared REST routes
├── tests/                        ← Phase 1 unit and API tests
├── plugins/memory/vecmem/       ← Plugin source (drop into Hermes)
│   ├── __init__.py              ← MemoryProvider + tool handler
│   ├── store.py                 ← sqlite-vec DB layer
│   ├── embed.py                 ← Embedding engine
│   ├── plugin.yaml              ← Plugin metadata
│   └── README.md                ← Plugin-level docs
├── README.md                    ← This file (English)
├── README.zh-CN.md              ← Chinese version
├── install.sh                   ← Automated install script
├── requirements.txt             ← Python dependencies
└── .gitignore
```

---

## Comparison vs Official Holographic

| Feature | vecmem | holographic (official) |
|---------|--------|----------------------|
| Search | Vector semantics (sqlite-vec) | HRR symbolic algebra |
| Keywords | ✅ FTS5 | ✅ FTS5 |
| Precision | ⭐⭐⭐⭐ (real embeddings) | ⭐⭐ (algebraic) |
| Dimension migration | ✅ auto-rebuild | ❌ |
| Dependencies | sqlite-vec + httpx | None (numpy optional) |
| Embedding | API/local/fallback | None (no embeddings) |

---

## License

MIT
