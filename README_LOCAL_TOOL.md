# UniRAG 初期本地工具操作手册

## Phase 08 visualization / agent resilience update

This phase merges the remaining agent-connector verification with the
visualization milestone.

- Codex / Generic MCP remains the only verified live agent path for now
- UniVA, Hermes, and OpenClaw real integrations are deferred until they are
  needed later
- connector registry failures are tested so they do not break `/health`,
  `/api/modules`, or `/api/rag/health`
- `GET /api/visualization/chunks` returns a read-only memory list with chunk,
  document, raw message, embedding, stale, and deleted status summaries
- `GET /api/visualization/graph` returns a minimal lineage graph:
  `raw_message -> document -> chunk -> embedding`
- the Vue console now includes a read-only `Memory Map` section
- no WebUI/admin-only endpoint is exposed as a new MCP tool

Quick REST checks:

```powershell
Invoke-RestMethod http://127.0.0.1:8765/api/visualization/chunks
Invoke-RestMethod http://127.0.0.1:8765/api/visualization/graph
```

The graph view is intentionally minimal. A full knowledge graph, graph editing,
and embedding-space visualization remain later-stage work.

## Phase 07 interface connector update

The local console now makes the external agent boundary explicit.

- `GET /api/interface/connectors` lists connector metadata:
  `generic_mcp_connector`, `codex_desktop_mcp_connector`,
  `rest_api_connector`, and `openclaw_mcp_connector`
- `GET /api/interface/capabilities` maps internal RAG capabilities to MCP and
  REST surfaces
- MCP remains limited to the stable tools:
  `rag_health`, `rag_ingest_message`, and `rag_search`
- WebUI/admin-only capabilities stay out of MCP:
  chunk edit/delete/re-embedding, embedding reindex, retrieval logs, and eval
- the Vue console shows an Interface Gateway / Agent connectors card so you can
  verify exposed tools and blocked admin/debug capabilities

Quick REST checks:

```powershell
Invoke-RestMethod http://127.0.0.1:8765/api/interface/connectors
Invoke-RestMethod http://127.0.0.1:8765/api/interface/capabilities
```

Codex Desktop should keep using the existing MCP config block in this manual.
After restarting Codex Desktop or opening a new session, the only expected
UniRAG MCP tools are:

```txt
rag_health
rag_ingest_message
rag_search
```

Do not expose WebUI/admin-only endpoints as agent tools until authentication,
authorization, and audit logging are added.

## Phase 06 retrieval quality / eval update

The local console now has a minimal retrieval-quality loop:

- `/api/search/test` supports `retriever_id`: `semantic_search`,
  `fallback_keyword_only`, and `hybrid_search`
- `hybrid_search` combines semantic vector score with normalized keyword score
- `GET /api/retrieval-logs` includes `retriever_id` and WebUI debug score data
- the Vue RAG panel can switch retrieval strategies and display result scores
- `POST /api/eval/seed` stores a query plus expected chunk ids
- `POST /api/eval/run` runs Recall@K, MRR, and nDCG for a selected retriever
- MCP remains unchanged: `rag_health`, `rag_ingest_message`, and `rag_search`
  use the stable agent-facing path without WebUI debug payloads

Quick REST example:

```powershell
Invoke-RestMethod `
  -Uri http://127.0.0.1:8765/api/search/test `
  -Method Post `
  -ContentType "application/json" `
  -Body '{"query":"UniRAG admin","top_k":5,"retriever_id":"hybrid_search","debug":true}'
```

## Manual full-flow smoke test

Use this checklist when you want to verify the local tool by hand before using
it from Codex Desktop or another agent.

1. Prepare local config.

```powershell
Copy-Item .env.example .env -ErrorAction SilentlyContinue
notepad .env
```

Recommended local values:

```dotenv
VECMEM_EMBEDDING_API_BASE=https://api.xiaocaseai.com/v1
VECMEM_EMBEDDING_API_KEY=<your-key>
VECMEM_EMBEDDING_MODEL=Qwen/Qwen3-Embedding-8B
VECMEM_RAG_DB_PATH=data/sqlite/rag-demo.db
VECMEM_RAW_MD_DIR=data/raw-md
```

The launch scripts load `.env.example` first and then `.env` as local overrides.
Do not commit `.env`.

2. Start the backend and Vue console.

```powershell
.\scripts\run-local-tool.ps1
```

Open `http://127.0.0.1:5173`. The API should be available at
`http://127.0.0.1:8765`.

3. Run the console flow in the RAG panel.

- Confirm backend connection and module count are visible.
- Ingest a short message.
- Search it with `semantic_search`, `fallback_keyword_only`, and
  `hybrid_search`.
- Edit the returned chunk and confirm it is marked as needing embedding.
- Run embedding reindex for `stale`.
- Search again and confirm the edited content is returned.
- Seed an eval query with the expected chunk id.
- Run eval once for `semantic_search` and once for `hybrid_search`.
- Check recent retrieval logs and eval runs.

4. Run REST checks from another PowerShell window.

```powershell
Invoke-RestMethod http://127.0.0.1:8765/health
Invoke-RestMethod http://127.0.0.1:8765/api/rag/health

$ingest = Invoke-RestMethod `
  -Uri http://127.0.0.1:8765/api/ingest/message `
  -Method Post `
  -ContentType "application/json" `
  -Body '{"content":"UniRAG manual full flow memory about hybrid retrieval eval","source":"manual","role":"user","metadata":{"surface":"manual-rest"}}'

$chunkId = $ingest.chunks[0].chunk_id

Invoke-RestMethod `
  -Uri "http://127.0.0.1:8765/api/chunks/$chunkId" `
  -Method Patch `
  -ContentType "application/json" `
  -Body '{"content":"UniRAG manual full flow memory after edit, hybrid retrieval should find this chunk."}'

Invoke-RestMethod `
  -Uri http://127.0.0.1:8765/api/reindex/embedding `
  -Method Post `
  -ContentType "application/json" `
  -Body '{"scope":"stale"}'

Invoke-RestMethod `
  -Uri http://127.0.0.1:8765/api/search/test `
  -Method Post `
  -ContentType "application/json" `
  -Body '{"query":"hybrid retrieval full flow","top_k":5,"retriever_id":"hybrid_search","debug":true}'

Invoke-RestMethod http://127.0.0.1:8765/api/retrieval-logs

$seed = Invoke-RestMethod `
  -Uri http://127.0.0.1:8765/api/eval/seed `
  -Method Post `
  -ContentType "application/json" `
  -Body (@{
    query = "hybrid retrieval full flow"
    expected_chunk_ids = @($chunkId)
    note = "manual smoke"
  } | ConvertTo-Json)

Invoke-RestMethod `
  -Uri http://127.0.0.1:8765/api/eval/run `
  -Method Post `
  -ContentType "application/json" `
  -Body (@{
    query_ids = @($seed.query_id)
    retriever_id = "hybrid_search"
    top_k = 5
  } | ConvertTo-Json)

Invoke-RestMethod http://127.0.0.1:8765/api/eval/runs
```

Expected result:

- `/health` and `/api/rag/health` return healthy JSON.
- ingest returns at least one chunk id.
- edit marks the chunk for re-embedding.
- reindex creates a completed embedding job.
- search returns the edited chunk.
- retrieval logs include the selected `retriever_id`.
- eval run returns Recall@K, MRR, and nDCG fields.

5. Run the MCP stdio service.

```powershell
.\scripts\run-mcp-server.ps1
```

For Codex Desktop, add the `mcp_servers.unirag-rag` block shown below to
`C:\Users\30783\.codex\config.toml`, then restart Codex Desktop or open a new
session. After that, ask the agent to call:

- `rag_health`
- `rag_ingest_message`
- `rag_search`

MCP intentionally stays smaller than the WebUI debug surface. It should not
return WebUI-only debug score payloads.

6. Fallback behavior to expect.

- With embedding config present, semantic and hybrid retrieval should use stored
  vectors.
- Without embedding config, ingest/search can still run through keyword
  fallback, but semantic quality will be lower.
- `hybrid_search` is a minimal measurable blend, not a final ranking model.

## Deferred local-tool risks

Keep these risks visible for later hardening:

- no authentication yet; keep the API on `127.0.0.1` unless doing a temporary
  LAN demo
- embedding reindex runs synchronously and can block on larger data
- SQLite schema migration is lightweight and phase-local
- eval seed labels are manual and small-scale
- desktop packaging is still a local-tool path, not a signed production app

## Phase 05 reindex update

The local console can now turn the Phase 04 `requires_reembedding` warning into
an executable rebuild flow:

- `POST /api/reindex/embedding` starts a synchronous lightweight embedding job
- supported scopes are `stale`, `model_mismatch`, and `all`
- `GET /api/reindex/jobs` lists recent rebuild jobs
- `/api/rag/health` includes `pending_reembedding_count`,
  `pending_embedding_jobs`, and `latest_reindex_job`
- the Vue RAG panel can start a rebuild, refresh job status, and inspect recent jobs

This is intentionally a local/admin REST capability. MCP remains limited to
`rag_health`, `rag_ingest_message`, and `rag_search`.

## Phase 04 runtime module update

The local console now exposes the active RAG runtime modules more explicitly:

- `/api/rag/health` includes `modules` and `embedding_index`
- `openai_compatible_embedding`, `sqlite_blob_vectorstore`, `semantic_search`,
  `fallback_keyword_only`, and `passthrough_reranker` are registered as working modules
- embedding index health reports whether the configured model already has
  compatible vectors or whether re-embedding is required
- `GET /api/retrieval-logs` lists recent retrieval calls with `caller`, mode,
  top K, reranker, fallback reason, and timestamp
- the Vue RAG panel shows runtime module IDs, dimension-check status, and recent retrieval logs

The MCP stdio surface remains intentionally unchanged:
`rag_health`, `rag_ingest_message`, and `rag_search`.

## Phase 03 formal ingest update

The local tool now has a durable ingest path:

- `POST /api/ingest/message` writes `raw_messages`, `documents`, and `chunks`
- same `source + content_hash` records a new raw message but does not create a duplicate chunk
- raw content is appended to daily markdown under `VECMEM_RAW_MD_DIR`
- `POST /api/ingest/demo` remains available and delegates to the formal ingest service
- the Vue RAG panel uses `/api/ingest/message`
- MCP keeps `rag_ingest_message`, now backed by the same formal ingest service

## Phase 02B RAG admin update

The local tool now includes a RAG admin panel in the Vue console:

- ingest text into the local RAG store
- run retrieval tests and inspect semantic / keyword fallback mode
- list chunks
- open chunk details
- edit chunk content
- mark old embeddings stale after edits
- manually re-embed a chunk
- soft-delete chunks so retrieval ignores them

The MCP stdio surface is intentionally unchanged for this phase:
`rag_health`, `rag_ingest_message`, and `rag_search`.

本文档面向当前阶段的本地试用包。它不是正式 Electron 桌面版，也不是生产部署版；当前目标是让本机快速启动 Vue 控制台、FastAPI 后端和 MCP stdio 服务。

## 当前能力

- Vue3 控制台：查看模块注册表、模块分类、后端连接状态。
- FastAPI 后端：`/health`、`/api/modules`、`/api/rag/health`、`/api/ingest/message`、`/api/ingest/demo`、`/api/search/test`。
- RAG 最小纵切：文本入库、OpenAI-compatible embedding、SQLite BLOB 向量存储、语义召回、keyword fallback、直通 rerank 节点。
- MCP stdio：`rag_health`、`rag_ingest_message`、`rag_search`。

当前还不支持正式的 chunk 编辑、删除、re-embedding 管理、认证登录、审计日志和 Electron 安装包。

## 电脑需要先安装

- Python 3.11 或更新版本。
- Node.js 20 或更新版本，包含 `npm`。
- 可访问 embedding 上游的网络环境。

## 快速启动网页控制台

在项目根目录打开 PowerShell：

```powershell
.\scripts\run-local-tool.ps1
```

脚本会：

1. 检查 Python、Node.js、npm。
2. 安装 Python 依赖：`vecmem/requirements.txt`。
3. 如果前端 `node_modules` 不存在，执行 `npm ci`。
4. 启动 FastAPI：`http://127.0.0.1:8765`。
5. 启动 Vite 控制台：`http://127.0.0.1:5173`。
6. 自动打开浏览器。

停止时回到 PowerShell 窗口按 Enter。

## 配置 embedding

不要把真实 key 写进仓库或 ZIP 包。推荐把根目录 `.env.example` 复制为本地 `.env`，然后只在 `.env` 里填真实 key：

```powershell
Copy-Item .env.example .env
notepad .env
```

启动脚本会自动加载根目录 `.env.example` 作为默认值，再加载 `.env` 作为本机覆盖值。当前进程已经设置的环境变量优先级最高，不会被文件覆盖。

如果 `.env` 里不配置 embedding key，系统仍可启动；入库不生成向量，检索会走 keyword fallback。

默认 SQLite 数据库位置：

```txt
data/sqlite/rag-demo.db
```

如需改位置：

```dotenv
VECMEM_RAG_DB_PATH=D:\unirag-data\rag-demo.db
VECMEM_RAW_MD_DIR=D:\unirag-data\raw-md
```

## REST 快速测试

启动网页控制台后，可在另一个 PowerShell 里测试：

```powershell
Invoke-RestMethod http://127.0.0.1:8765/api/rag/health

Invoke-RestMethod `
  -Uri http://127.0.0.1:8765/api/ingest/message `
  -Method Post `
  -ContentType "application/json" `
  -Body '{"content":"UniRAG local tool test memory","source":"manual","role":"user","metadata":{"surface":"manual-rest"}}'

Invoke-RestMethod `
  -Uri http://127.0.0.1:8765/api/search/test `
  -Method Post `
  -ContentType "application/json" `
  -Body '{"query":"UniRAG 测试","top_k":3}'
```

## 启动 MCP 服务

在项目根目录运行：

```powershell
.\scripts\run-mcp-server.ps1
```

Codex Desktop 的 `C:\Users\30783\.codex\config.toml` 可加入：

```toml
[mcp_servers.unirag-rag]
type = "stdio"
command = "powershell"
args = ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "E:/Codexprogram/workspace4-unirag/scripts/run-mcp-server.ps1"]
cwd = "E:/Codexprogram/workspace4-unirag"
enabled = true
startup_timeout_sec = 10
tool_timeout_sec = 90

[mcp_servers.unirag-rag.env]
VECMEM_RAG_DB_PATH = "E:/Codexprogram/workspace4-unirag/data/sqlite/rag-demo.db"
VECMEM_RAW_MD_DIR = "E:/Codexprogram/workspace4-unirag/data/raw-md"
VECMEM_EMBEDDING_API_BASE = "https://api.xiaocaseai.com/v1"
VECMEM_EMBEDDING_API_KEY = "<your-key>"
VECMEM_EMBEDDING_MODEL = "Qwen/Qwen3-Embedding-8B"
```

保存后重启 Codex Desktop 或新开会话。

## 哪些不是项目跑起来的运行文件

这些文件或目录通常不需要放进初期工具包：

- `.git/`：Git 版本库数据。
- `.worktrees/`、`worktrees/`：本地派生工作树。
- `.env`、`.env.*`：本地密钥和私有配置。
- `node_modules/`：前端依赖缓存，可由 `npm ci` 重建。
- `apps/console-web/dist/`：前端构建产物，可由 `npm run build` 重建。
- `__pycache__/`、`.pytest_cache/`、`.mypy_cache/`、`.ruff_cache/`：测试和解释器缓存。
- `.venv/`、`venv/`：本地 Python 虚拟环境。
- `data/`、`*.db`、`*.db-wal`、`*.db-shm`：本地运行数据和 SQLite 数据库；是否备份取决于你是否要带走已有 RAG 记忆。
- `vecmem/tests/`、`apps/console-web/src/**/*.test.ts`、`apps/console-web/src/test/`：测试文件，运行工具不需要。
- `specs/`、`templates/`、`BOOTSTRAP.md`、`AGENTS.md`、`agent.md`、`skill.md`、`docs/plans/`：开发规划和交接文件，运行工具不需要。

本次 ZIP 包会保留运行源码、依赖清单、启动脚本和这份手册，不包含密钥、数据库、依赖缓存和 Git 历史。

## 打包

在项目根目录运行：

```powershell
.\scripts\package-local-tool.ps1
```

默认输出到当前用户的下载目录，文件名类似：

```txt
UniRAG-local-tool-20260617-223000.zip
```

解压后进入目录，按本文档的“快速启动网页控制台”运行即可。

## 安全边界

当前 Phase 02A 尚未加入认证。只建议本机 `127.0.0.1` 使用。临时内网展示可以把脚本参数改为 `-HostAddress 0.0.0.0`，但必须用系统防火墙限制访问，不要暴露到公网。
