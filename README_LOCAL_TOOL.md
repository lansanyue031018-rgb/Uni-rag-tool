# UniRAG 初期本地工具操作手册

本文面向当前本地个人使用版本。它不是正式公网服务，也不是已签名发布的桌面安装包。默认只建议绑定 `127.0.0.1` 使用。

## 当前能力

- FastAPI Console API：健康检查、模块注册、RAG 入库、检索测试、Chunk 管理、Reindex、Eval、Memory Map、Interface/MCP、审计日志。
- Vue3 + Vite 控制台：按分区查看系统总览、RAG 入库、检索测试、Chunk 管理、Reindex 任务、Eval 评估、Memory Map、Interface/MCP、操作日志。
- RAG 流程：`raw_message -> document -> fixed_length_chunker -> chunks -> embedding -> SQLite BLOB vector store -> retrieval -> passthrough reranker`。
- MCP stdio：只暴露 `rag_health`、`rag_ingest_message`、`rag_search`，不暴露 WebUI/admin 能力。
- 本地数据：SQLite 数据库默认 `data/sqlite/rag-demo.db`，原始 Markdown 默认 `data/raw-md/YYYY-MM-DD.md`。

## 环境要求

- Python 3.11 或更新版本。
- Node.js 20 或更新版本，包含 `npm`。
- 如需语义召回，需要能访问 OpenAI-compatible embedding 上游。

## 配置文件

首次使用：

```powershell
Copy-Item .env.example .env
notepad .env
```

`.env.example` 会作为默认值，`.env` 作为本机覆盖值。不要提交 `.env`，也不要把真实 key 写进仓库或 ZIP 包。

常用配置：

```dotenv
VECMEM_EMBEDDING_API_BASE=https://example.test/v1
VECMEM_EMBEDDING_API_KEY=<your-key>
VECMEM_EMBEDDING_MODEL=<embedding-model>
VECMEM_EMBEDDING_TIMEOUT_SECONDS=30
VECMEM_RAG_DB_PATH=data/sqlite/rag-demo.db
VECMEM_RAW_MD_DIR=data/raw-md
VECMEM_CHUNK_SIZE=1200
VECMEM_CHUNK_OVERLAP=120
```

如果不配置 embedding key，系统仍可启动，检索会走 keyword fallback，语义质量会下降。

## 启动和关闭

在项目根目录运行：

```powershell
.\scripts\run-local-tool.ps1
```

默认地址：

- Web 控制台：`http://127.0.0.1:5173`
- Console API：`http://127.0.0.1:8765`

关闭方式：

```powershell
.\scripts\stop-local-tool.ps1
```

停止脚本会检查端口 `8765` 和 `5173` 的监听进程，并尽量校验命令行属于 UniRAG 后再停止。预览模式：

```powershell
.\scripts\stop-local-tool.ps1 -WhatIfOnly
```

临时内网展示可以启动时改 `-HostAddress 0.0.0.0`，但当前版本没有认证/授权/rate limit，不要暴露公网。

## WebUI 手工全流程测试

1. 打开 `http://127.0.0.1:5173`。
2. 在“系统总览”确认模块注册表加载成功，能看到 `fixed_length_chunker`、`openai_compatible_embedding`、`sqlite_blob_vectorstore`、`hybrid_search` 等模块。
3. 在“RAG 入库”输入一段长文本，确认显示 chunking 模块、chunk_size、overlap、分块数量和 chunk 预览。
4. 在“检索测试”分别测试 `semantic_search`、`fallback_keyword_only`、`hybrid_search`。
5. 在“Chunk 管理”选择 chunk，测试编辑、软删除、单条重新向量化。
6. 在“Reindex 任务”启动 `stale` 或 `all` 重建，确认任务从 `pending/running` 变为 `completed` 或 `failed`。
7. 在“Eval 评估”用当前 query 和选中 chunk 创建 seed，再运行评估，确认 Recall@K、MRR、nDCG。
8. 在“Memory Map”查看 `raw_message -> document -> chunk -> embedding` 血缘。
9. 在“Interface / MCP”确认 agent-facing tools 仍只有 `rag_health`、`rag_ingest_message`、`rag_search`。
10. 在“操作日志”确认入库、编辑、删除、reindex、eval 等 admin 操作已记录。

## REST 快速测试

```powershell
Invoke-RestMethod http://127.0.0.1:8765/health
Invoke-RestMethod http://127.0.0.1:8765/api/modules
Invoke-RestMethod http://127.0.0.1:8765/api/rag/health

$long = "UniRAG fixed length chunking smoke. " * 120
$ingest = Invoke-RestMethod `
  -Uri http://127.0.0.1:8765/api/ingest/message `
  -Method Post `
  -ContentType "application/json" `
  -Body (@{
    content = $long
    source = "manual-rest"
    role = "user"
    metadata = @{ surface = "manual-rest" }
  } | ConvertTo-Json -Depth 5)

Invoke-RestMethod http://127.0.0.1:8765/api/chunks

Invoke-RestMethod `
  -Uri http://127.0.0.1:8765/api/search/test `
  -Method Post `
  -ContentType "application/json" `
  -Body '{"query":"fixed length chunking smoke","top_k":5,"retriever_id":"hybrid_search","debug":true}'

Invoke-RestMethod `
  -Uri http://127.0.0.1:8765/api/reindex/embedding `
  -Method Post `
  -ContentType "application/json" `
  -Body '{"scope":"all"}'

Invoke-RestMethod http://127.0.0.1:8765/api/reindex/jobs
Invoke-RestMethod http://127.0.0.1:8765/api/audit/logs
Invoke-RestMethod http://127.0.0.1:8765/api/visualization/chunks
Invoke-RestMethod http://127.0.0.1:8765/api/visualization/graph
```

## MCP 使用

本地运行：

```powershell
.\scripts\run-mcp-server.ps1
```

Codex Desktop 配置示例：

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
VECMEM_CHUNK_SIZE = "1200"
VECMEM_CHUNK_OVERLAP = "120"
VECMEM_EMBEDDING_API_BASE = "https://example.test/v1"
VECMEM_EMBEDDING_API_KEY = "<your-key>"
VECMEM_EMBEDDING_MODEL = "<embedding-model>"
```

重启 Codex Desktop 或开启新会话后，预期只看到：

```txt
rag_health
rag_ingest_message
rag_search
```

## 本地工具 ZIP 打包

```powershell
.\scripts\package-local-tool.ps1
```

默认输出到当前用户“下载”目录，ZIP 不包含 `.env`、SQLite 数据库、`node_modules`、`dist`、Git 历史和本地缓存。

## Electron 打包准备

当前已加入最小 Electron 壳和 unsigned 本地打包配置，署名元数据为 `lansanyue`。

检查配置：

```powershell
cd apps/console-web
npm run desktop:check
```

目录打包 dry run：

```powershell
npm run desktop:pack
```

正式签名、macOS notarization、Windows 证书、最终安装包分发由你在最后打包阶段执行。详细说明见 `docs/desktop-packaging.md`。

## 不建议放进初期运行包的内容

- `.git/`、`.worktrees/`、`worktrees/`
- `.env`、`.env.*`，但保留 `.env.example`
- `node_modules/`
- `apps/console-web/dist/`
- `apps/console-web/release/`
- `__pycache__/`、`.pytest_cache/`、`.mypy_cache/`、`.ruff_cache/`
- `.venv/`、`venv/`
- `data/`、`*.db`、`*.db-wal`、`*.db-shm`
- 测试文件和开发交接文件，除非你明确要带上开发上下文

## 残余风险

- 仍无认证/授权/rate limit：仅限本机个人使用，临时内网展示需限制网络访问。
- 数据备份/恢复暂未做：长期使用前应规划导出、备份和恢复。
- audit log 已有，但不是防篡改审计系统。
- migration 已版本化，但仍是 SQLite 本地轻量迁移，不是企业级迁移治理。
- reindex 已后台化，但还没有 cancel/pause/retry UI。
- Memory Map 是最小 lineage，不是完整知识图谱。
- Electron 已能托管本地 FastAPI 后端，但仍未做真实代码签名、macOS 公证、自动更新和内置 Python runtime。

## Electron 桌面端托管后端

打包后的 `apps/console-web/release/win-unpacked/UniRAG Local Tool.exe` 会自动处理 FastAPI 后端：

- 如果 `127.0.0.1:8765` 已有健康的 UniRAG 后端，则直接复用。
- 如果端口空闲，则 Electron 启动 `python -m uvicorn vecmem.console_api.app:app --host 127.0.0.1 --port 8765`。
- 如果端口被其他服务占用，则显示错误页，不会误杀进程。
- 退出桌面端时，只关闭 Electron 自己启动的 Python 后端。
- 后端日志写入 Electron `userData/logs/backend.log`。
- 打包态首次运行会在 `%APPDATA%\UniRAG Local Tool\config\runtime.env` 生成用户配置文件，embedding key 等敏感配置写这里，不进入 exe。
- 默认数据库和原始 Markdown 位于 `%APPDATA%\UniRAG Local Tool\data\`；可通过 `UNIRAG_USER_DATA_DIR` 改到自定义目录。

桌面端仍依赖本机已有 Python 和 Python 依赖。若 `python` 不在 PATH，可在 `.env` 中设置：

```dotenv
UNIRAG_PYTHON_EXECUTABLE=C:\Path\To\python.exe
UNIRAG_USER_DATA_DIR=D:\UniRAGData
```

正式签名、macOS notarization、Windows 证书、最终安装包分发仍放到最后打包阶段处理；Windows 签名流程可后续参考 `E:\Codexprogram\workspace5-APG`。
