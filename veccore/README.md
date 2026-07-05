# UniRAG / VecCore

UniRAG is a local modular RAG memory service. The current project goal is a
maintainable personal local tool that can be wrapped by Electron and connected
to agents through MCP.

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

Graph RAG is intentionally separate from the ordinary RAG `chunks` and
`embeddings` tables. The current Graph RAG loop supports structured JSON import,
CSV table import, node/edge embedding, graph vector retrieval, edge detail, and
one-hop subgraph browsing:

```txt
structured nodes/edges
  -> structured_graph_importer / CSV table importer
  -> graph_nodes / graph_edges
  -> graph_node_embeddings / graph_edge_embeddings
  -> graph_vector_retriever
  -> one-hop subgraph
  -> graph-rag.db
  -> node detail / edge detail / graph canvas
```

`graph_semantic_segmenter` and `graph_extractor_llm` are still registered as
coming-soon modules. They are for future LLM-based subject/relation extraction;
structured tables can already import nodes and edges directly.

## Console API

Start locally:

```bash
python -m uvicorn veccore.console_api.app:app --host 127.0.0.1 --port 8765
```

Key endpoints:

```txt
GET    /health
GET    /api/modules
GET    /api/modules/health
GET    /api/modules/{category}
PATCH  /api/settings/active-modules
GET    /api/pipelines
GET    /api/pipelines/active
PATCH  /api/pipelines/active
GET    /api/pipelines/{profile_id}/stages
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
GET    /api/graph-rag/health
GET    /api/graph-rag/edges/{edge_id}
POST   /api/graph-rag/embeddings/reindex
GET    /api/graph-rag/embeddings/jobs
POST   /api/graph-rag/search
GET    /api/graph-rag/nodes
GET    /api/graph-rag/nodes/{node_id}
GET    /api/graph-rag/nodes/{node_id}/neighbors
GET    /api/graph-rag/edges
POST   /api/graph-rag/import/structured
POST   /api/graph-rag/import/csv
```

CSV import expects text fields, not file upload:

```txt
nodes_csv: node_id,name,type,properties_json
edges_csv: edge_id,source_node_id,target_node_id,relation_type,evidence,confidence,properties_json
```

Examples are tracked under:

```txt
examples/graph-rag-sample-nodes.csv
examples/graph-rag-sample-edges.csv
```

CSV validation is all-or-nothing. Invalid headers, missing required values,
invalid `properties_json`, confidence outside `0..1`, and missing edge node
references return an error report and do not write graph rows.

## Environment

Do not commit real secrets.

```bash
VECCORE_EMBEDDING_API_BASE=https://example.test/v1
VECCORE_EMBEDDING_API_KEY=<your-key>
VECCORE_EMBEDDING_MODEL=<embedding-model>
VECCORE_EMBEDDING_TIMEOUT_SECONDS=30
VECCORE_RAG_DB_PATH=data/sqlite/rag-demo.db
VECCORE_GRAPH_RAG_DB_PATH=data/sqlite/graph-rag.db
VECCORE_RAW_MD_DIR=data/raw-md
VECCORE_CHUNK_SIZE=1200
VECCORE_CHUNK_OVERLAP=120
```

If embedding configuration is missing or unavailable, semantic retrieval falls
back to keyword retrieval.

## MCP

UniRAG 现在保留两条 MCP 接入路径：

### 1. stdio MCP

按需启动的本地进程模式，适合传统 MCP 客户端：

```bash
python -m veccore.interface_gateway.mcp_stdio_server
```

稳定暴露工具：

```txt
rag_health
rag_ingest_message
rag_search
```

### 2. HTTP MCP

常驻 HTTP MCP 模式，挂载到现有 FastAPI Console API 的 `/mcp`：

```txt
http://127.0.0.1:8765/mcp
```

默认跟随 Console API / Electron 后端同端口暴露，不额外开启新端口。
支持的 JSON-RPC MCP 方法：

```txt
initialize
tools/list
tools/call
```

HTTP MCP 与 stdio MCP 共用同一组工具分发逻辑：

```txt
rag_health
rag_ingest_message
rag_search
```

Codex HTTP MCP 配置示例：

```toml
[mcp_servers.unirag-rag]
url = "http://127.0.0.1:8765/mcp"
enabled = true
enabled_tools = ["rag_health", "rag_ingest_message", "rag_search"]
startup_timeout_sec = 10
tool_timeout_sec = 120
```

如需显式以内网方式启动 Console API：

```powershell
python -m uvicorn veccore.console_api.app:app --host 0.0.0.0 --port 8765
```

局域网其它设备可按实际 IP 使用：

```toml
[mcp_servers.unirag-rag]
url = "http://你的电脑局域网IP:8765/mcp"
enabled = true
enabled_tools = ["rag_health", "rag_ingest_message", "rag_search"]
startup_timeout_sec = 10
tool_timeout_sec = 120
```

### 安全说明

当前 HTTP MCP **无认证**，stdio MCP 也不附带网络认证层。默认只建议：

```txt
127.0.0.1 本机使用
```

不建议公网暴露；若使用 `0.0.0.0` 或内网 IP，仅应在用户明确控制的局域网环境下临时使用。

WebUI/admin-only features are intentionally not exposed to MCP: chunk editing,
soft delete, re-embedding, batch reindex, eval, retrieval logs, audit logs, and
visualization.

## Phase 09 Notes

- `fixed_length_chunker` is now an explicit module.
- Ingest can split long text into multiple chunks while short text remains one
  chunk.
- SQLite schema is initialized through versioned SQL files in
  `database/migrations/`
  and legacy databases are still upgraded without data loss.
- `POST /api/reindex/embedding` creates an embedding job and returns
  immediately. A background worker updates job status to `running`,
  `completed`, `failed`, or `partial_failed`.
- `GET /api/audit/logs` exposes admin operation audit logs for WebUI use.
- Visualization remains read-only and currently shows lineage:
  `raw_message -> document -> chunk -> embedding`.

## Phase 13 Pipeline Profiles

The console now treats ordinary RAG and Graph RAG as pipeline profiles instead
of separate top-level products:

```txt
vector_rag:
  ingest -> segmentation -> extraction -> embedding -> store -> retrieval
  -> rerank -> visualization -> eval

graph_rag:
  ingest -> segmentation -> extraction -> embedding -> store -> retrieval
  -> rerank -> visualization -> eval
```

Each stage points to a concrete implementation path under `veccore/pipelines/`.
The backend owns compatibility rules and the frontend only consumes the
returned profile/stage/module matrix. When `graph_rag` is active, the existing
console sections switch behavior:

- Ingest shows CSV/JSON graph import.
- Manage shows graph nodes and edges.
- Memory Map shows the graph node/edge view.
- Search runs `graph_vector_retriever` against node and edge embeddings and
  returns hit scores plus a one-hop subgraph.
- Reindex creates a background Graph embedding job and returns immediately;
  `GET /api/graph-rag/embeddings/jobs` exposes progress.
- Eval still exposes a Graph RAG placeholder module.

The two databases remain separate:

```txt
VECCORE_RAG_DB_PATH          ordinary chunk/vector RAG
VECCORE_GRAPH_RAG_DB_PATH    graph nodes/edges and future graph embeddings
```

## Phase 16 Graph RAG Notes

- `graph_embedding_jobs` tracks background node/edge embedding reindex work.
  Job statuses are `pending`, `running`, `completed`, `partial_failed`, and
  `failed`.
- `POST /api/graph-rag/embeddings/reindex` now returns `job_id` immediately
  instead of blocking until all embeddings are written.
- Graph search uses the existing embedding model configuration:
  `query -> embedding -> node/edge vector search -> one-hop subgraph`.
- The Console Memory Map prefers the latest Graph search subgraph, then a
  selected node one-hop graph, then the loaded full graph page.
- The graph canvas is a lightweight SVG view with click details, direction
  arrows, selected-state highlighting, and search-hit highlighting. It is not a
  full G6 graph editor.
- `graph_extractor_llm` and `graph_semantic_segmenter` remain `coming_soon`;
  LLM subject/relation extraction is intentionally not implemented in this
  phase.

## Local Verification

```bash
python -m unittest discover -s veccore/tests -v
python -m compileall -q veccore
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
