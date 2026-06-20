# UniRAG / VecMem

UniRAG is a local modular RAG memory service derived from the original
Hermes VecMem import. The current project goal is a maintainable personal local
tool that can later be wrapped by Electron and connected to agents through MCP.

## Current Stack

- Backend: Python FastAPI
- Frontend: Vue3 + TypeScript + Vite + Element Plus
- Storage: SQLite tables plus BLOB vectors
- Agent surface: MCP stdio
- Desktop preparation: Electron + electron-builder config

## Runtime Pipeline

```txt
raw_message
  -> document
  -> fixed_length_chunker
  -> chunks
  -> openai_compatible_embedding
  -> sqlite_blob_vectorstore
  -> semantic_search / fallback_keyword_only / hybrid_search
  -> passthrough_reranker
  -> response
```

The current chunking module is `fixed_length_chunker`. `markdown_heading_chunker`
and `semantic_llm_chunker` are registered as coming-soon modules.

## Console API

Start locally:

```bash
python -m uvicorn vecmem.console_api.app:app --host 127.0.0.1 --port 8765
```

Key endpoints:

```txt
GET    /health
GET    /api/modules
GET    /api/modules/health
GET    /api/modules/{category}
PATCH  /api/settings/active-modules
GET    /api/rag/health
POST   /api/ingest/message
POST   /api/ingest/demo
POST   /api/search/test
GET    /api/retrieval-logs
GET    /api/chunks
GET    /api/chunks/{chunk_id}
PATCH  /api/chunks/{chunk_id}
DELETE /api/chunks/{chunk_id}
POST   /api/chunks/{chunk_id}/re-embedding
POST   /api/reindex/embedding
GET    /api/reindex/jobs
POST   /api/eval/seed
GET    /api/eval/queries
POST   /api/eval/run
GET    /api/eval/runs
GET    /api/eval/runs/{run_id}
GET    /api/audit/logs
GET    /api/interface/connectors
GET    /api/interface/capabilities
GET    /api/visualization/chunks
GET    /api/visualization/graph
```

## Environment

Do not commit real secrets.

```bash
VECMEM_EMBEDDING_API_BASE=https://example.test/v1
VECMEM_EMBEDDING_API_KEY=<your-key>
VECMEM_EMBEDDING_MODEL=<embedding-model>
VECMEM_EMBEDDING_TIMEOUT_SECONDS=30
VECMEM_RAG_DB_PATH=data/sqlite/rag-demo.db
VECMEM_RAW_MD_DIR=data/raw-md
VECMEM_CHUNK_SIZE=1200
VECMEM_CHUNK_OVERLAP=120
```

If embedding configuration is missing or unavailable, semantic retrieval falls
back to keyword retrieval.

## MCP

Run:

```bash
python -m vecmem.interface_gateway.mcp_stdio_server
```

Stable MCP tools:

```txt
rag_health
rag_ingest_message
rag_search
```

WebUI/admin-only features are intentionally not exposed to MCP: chunk editing,
soft delete, re-embedding, batch reindex, eval, retrieval logs, audit logs, and
visualization.

## Phase 09 Notes

- `fixed_length_chunker` is now an explicit module.
- Ingest can split long text into multiple chunks while short text remains one
  chunk.
- SQLite schema is initialized through versioned SQL files in `migrations/`
  and legacy databases are still upgraded without data loss.
- `POST /api/reindex/embedding` creates an embedding job and returns
  immediately. A background worker updates job status to `running`,
  `completed`, `failed`, or `partial_failed`.
- `GET /api/audit/logs` exposes admin operation audit logs for WebUI use.
- Visualization remains read-only and currently shows lineage:
  `raw_message -> document -> chunk -> embedding`.

## Local Verification

```bash
python -m unittest discover -s vecmem/tests -v
python -m compileall -q vecmem
```

Frontend and packaging checks live under `apps/console-web`.

## Residual Risks

- No authentication, authorization, or rate limit yet.
- Audit logs are operational logs, not tamper-proof compliance logs.
- Backup and restore are not implemented yet.
- SQLite migrations are suitable for the local tool, not a full enterprise
  migration governance system.
- Electron configuration is ready for unsigned local packaging, but final
  signing and notarization are not configured.
