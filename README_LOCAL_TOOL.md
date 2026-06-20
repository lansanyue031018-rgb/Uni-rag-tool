# UniRAG 初期本地工具操作手册

本文面向当前本地个人使用版本。它不是公网服务，也不是已经签名发布的正式桌面产品。默认只建议绑定 `127.0.0.1` 使用。

## 当前能力

- FastAPI Console API：健康检查、模块注册、RAG 入库、检索测试、Chunk 管理、Reindex、Eval、Memory Map、Interface/MCP、审计日志。
- Vue3 + Vite 控制台：系统总览、RAG 入库、检索测试、Chunk 管理、Reindex、Eval、Memory Map、Interface/MCP、操作日志。
- RAG 流程：`raw_message -> document -> fixed_length_chunker -> chunks -> embedding -> SQLite BLOB vector store -> retrieval -> passthrough reranker`。
- MCP stdio：只暴露 `rag_health`、`rag_ingest_message`、`rag_search`，不暴露 WebUI/admin 能力。
- Electron 桌面端：打包后可启动和监控本地 FastAPI 后端，并加载 Vue 控制台。

## 环境要求

- Python 3.11 或更新版本。
- Node.js 20 或更新版本，包含 `npm`。
- 如需语义召回，需要可访问 OpenAI-compatible embedding 上游。
- 桌面端当前仍依赖本机已有 Python 和 Python 包环境；还没有内置 Python runtime。

## 配置文件

源码开发态首次使用：

```powershell
Copy-Item .env.example .env
notepad .env
```

`.env.example` 是默认模板，`.env` 是本机覆盖值。不要提交 `.env`，也不要把真实 key 写进仓库、ZIP、exe、asar 或 installer。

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

打包后的桌面端不会读取安装目录中的 `.env`。首次启动会在用户数据目录生成：

```txt
%APPDATA%\UniRAG Local Tool\config\runtime.env
```

embedding key、模型、数据目录等运行时配置应写入这个文件，或在系统总览模块配置面板中保存。敏感 key 不会进入 exe、asar、zip 或 installer。

如果不配置 embedding key，系统仍可启动，检索会走 keyword fallback，语义质量会下降。

## 本地 Web 控制台启动

在项目根目录运行：

```powershell
.\scripts\run-local-tool.ps1
```

默认地址：

- Web 控制台：`http://127.0.0.1:5173`
- Console API：`http://127.0.0.1:8765`

关闭本地工具：

```powershell
.\scripts\stop-local-tool.ps1
```

预览将关闭哪些进程：

```powershell
.\scripts\stop-local-tool.ps1 -WhatIfOnly
```

`stop-local-tool.ps1` 会检查端口 `8765` 和 `5173` 的监听进程，并尽量校验命令行属于 UniRAG 后再停止，避免误杀无关进程。

临时内网展示可以启动时改 `-HostAddress 0.0.0.0`，但当前版本没有认证/授权/rate limit，不要暴露公网。

## MCP 使用方式

MCP 和 Web/Electron 不是同一个入口。

Agent 正式接入时，建议让 Agent 按需启动 MCP stdio 服务，也就是配置 `run-mcp-server.ps1`。这个路径不需要先打开 Web 控制台，也不需要启动 Electron exe。

`run-mcp-server.ps1` 现在会优先复用桌面端同一套用户运行时配置：

```txt
%APPDATA%\UniRAG Local Tool\config\runtime.env
%APPDATA%\UniRAG Local Tool\data\sqlite\rag-demo.db
%APPDATA%\UniRAG Local Tool\data\raw-md
```

如果 `runtime.env` 不存在，脚本会从安装目录或源码目录中的 `.env.example` 自动生成，并把 SQLite 和 raw-md 默认指向用户数据目录。这样 Agent 通过 MCP 写入的 raw message、chunk、embedding 和 audit/retrieval 记录，可以在控制台前端实时查看。

本地手动启动 MCP：

```powershell
.\scripts\run-mcp-server.ps1
```

这个脚本最终运行：

```powershell
python -m vecmem.interface_gateway.mcp_stdio_server
```

它只提供 MCP stdio 工具：

```txt
rag_health
rag_ingest_message
rag_search
```

`.\scripts\stop-local-tool.ps1` 主要用于关闭本地 FastAPI/Vite 工具进程，不是 MCP stdio 的常规停止方式。MCP stdio 通常由 Codex Desktop 或其他 Agent 作为子进程启动，并由该 Agent 在会话结束时关闭。

启动 Electron 打包 exe 会启动的是 FastAPI Console API 后端和一个 Vue 前端控制台，不会自动启动 MCP stdio server。它可以和 MCP 使用同一个 SQLite 数据库、raw-md 目录和 embedding 配置，但 Agent 通过 MCP 调用时仍应配置 `run-mcp-server.ps1`。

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

如果你希望 MCP 和桌面端读取同一套用户数据，可以把 MCP env 指向桌面端用户数据目录，例如：

```toml
VECMEM_RAG_DB_PATH = "C:/Users/<你的用户名>/AppData/Roaming/UniRAG Local Tool/data/sqlite/rag-demo.db"
VECMEM_RAW_MD_DIR = "C:/Users/<你的用户名>/AppData/Roaming/UniRAG Local Tool/data/raw-md"
```

打包安装后，MCP 脚本也会被安装到应用安装目录的资源目录中：

```txt
<应用安装目录>\resources\backend\scripts\run-mcp-server.ps1
<应用安装目录>\resources\backend\scripts\load-env.ps1
```

某些 Agent 如果只能通过脚本启动 MCP 子进程，可以直接配置上述安装路径。脚本会自动找到同一个用户数据目录；如果需要改数据根目录，可在 Agent 配置或系统环境变量中设置 `UNIRAG_USER_DATA_DIR`。

## 桌面端命令

以下命令都在前端目录执行：

```powershell
cd apps/console-web
```

安装依赖：

```powershell
npm ci
```

配置检查：

```powershell
npm run desktop:check
```

作用：检查 Electron 打包配置和后端托管配置，不生成安装包。

前端普通开发服务：

```powershell
npm run dev
```

作用：只启动 Vite Web 控制台开发服务，默认 `http://127.0.0.1:5173`。它不会自动启动 Electron。

Electron 开发模式：

```powershell
npm run dev
npm run desktop:dev
```

作用：`desktop:dev` 会让 Electron 加载 `http://127.0.0.1:5173`，并启动/复用本地 FastAPI 后端。先保持 `npm run dev` 运行，再另开一个终端执行 `npm run desktop:dev`。

目录打包：

```powershell
npm run desktop:pack
```

作用：先构建 Vue 前端，再生成未安装版目录，通常输出到：

```txt
apps/console-web/release/win-unpacked/
```

用于快速验证 exe 是否能打开、资源路径是否正确、Electron 是否能启动后端。

构建安装包：

```powershell
npm run desktop:installer
```

作用：先构建 Vue 前端，再运行 `electron-builder` 生成 Windows 安装包和 portable 产物。它是 `npm run desktop:dist` 的别名。输出通常在：

```txt
apps/console-web/release/
```

当前 NSIS 安装包配置为非 one-click 安装，允许选择应用安装目录。per-machine 安装时默认位置通常是：

```txt
C:\Program Files\UniRAG Local Tool
```

portable 产物仍用于免安装测试。

直接运行 electron-builder：

```powershell
npm run desktop:dist
```

作用：和 `desktop:installer` 等价，保留给熟悉 electron-builder 命名的人使用。

当前打包配置使用本地 `node_modules/electron/dist` 作为 Electron runtime 来源，避免每次打包重复下载 Electron。如果该目录不存在，需要先执行 `npm ci`。

## Electron 桌面端托管后端

打包后的 `apps/console-web/release/win-unpacked/UniRAG Local Tool.exe` 会自动处理 FastAPI 后端：

- 如果 `127.0.0.1:8765` 已有健康的 UniRAG 后端，则直接复用。
- 如果端口空闲，则 Electron 启动 `python -m uvicorn vecmem.console_api.app:app --host 127.0.0.1 --port 8765`。
- 如果端口被其他服务占用，则显示错误页，不会误杀进程。
- 退出桌面端时，只关闭 Electron 自己启动的 Python 后端。
- 后端日志写入 `%APPDATA%\UniRAG Local Tool\logs\backend.log`。

桌面端用户数据默认位置：

```txt
%APPDATA%\UniRAG Local Tool\
  config/runtime.env
  data/sqlite/rag-demo.db
  data/raw-md/YYYY-MM-DD.md
  logs/backend.log
```

自定义用户数据根目录：

```dotenv
UNIRAG_USER_DATA_DIR=D:\UniRAGData
```

如果只想自定义向量库或 Markdown 数据位置，也可以在系统总览的模块配置弹窗里修改 `VECMEM_RAG_DB_PATH` 和 `VECMEM_RAW_MD_DIR`，保存后重启桌面端或 MCP 子进程生效。

如果 `python` 不在 PATH，可以设置：

```dotenv
UNIRAG_PYTHON_EXECUTABLE=C:\Path\To\python.exe
```

## WebUI 手工全流程测试

1. 打开 `http://127.0.0.1:5173`，或打开打包后的 Electron exe。
2. 在“系统总览”确认模块注册表加载成功，能看到 `fixed_length_chunker`、`openai_compatible_embedding`、`sqlite_blob_vectorstore`、`hybrid_search` 等模块。
3. 点击已上线模块卡片，查看或修改可编辑运行配置。
4. 在“RAG 入库”输入长文本，确认显示 chunking 模块、chunk size、overlap、分块数量和 chunk 预览。
5. 在“检索测试”分别测试 `semantic_search`、`fallback_keyword_only`、`hybrid_search`。
6. 在“Chunk 管理”测试编辑、软删除、单条重新向量化。
7. 在“Reindex”启动 `stale` 或 `all` 重建，确认任务状态变化。
8. 在“Eval”创建 seed 并运行评估，查看 Recall@K、MRR、nDCG。
9. 在“Memory Map”查看 `raw_message -> document -> chunk -> embedding` lineage。
10. 在“Interface / MCP”确认 agent-facing tools 仍只有 `rag_health`、`rag_ingest_message`、`rag_search`。
11. 在“操作日志”确认入库、编辑、删除、reindex、eval 等 admin 操作被记录。

## REST 快速测试

```powershell
Invoke-RestMethod http://127.0.0.1:8765/health
Invoke-RestMethod http://127.0.0.1:8765/api/modules
Invoke-RestMethod http://127.0.0.1:8765/api/rag/health
Invoke-RestMethod http://127.0.0.1:8765/api/runtime/config

$long = "UniRAG fixed length chunking smoke. " * 120
Invoke-RestMethod `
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

## 本地工具 ZIP 打包

```powershell
.\scripts\package-local-tool.ps1
```

默认输出到当前用户“下载”目录。ZIP 不包含 `.env`、SQLite 数据库、`node_modules`、`dist`、Git 历史和本地缓存。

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

- 仍无认证/授权/rate limit：仅限本机个人使用，临时内网展示需要限制网络访问。
- 数据备份/恢复暂未做：长期使用前应规划导出、备份和恢复。
- audit log 已有，但不是防篡改合规审计系统。
- migration 已版本化，但仍是 SQLite 本地轻量迁移，不是企业级迁移治理。
- reindex 已后台化，但还没有 cancel/pause/retry UI。
- Memory Map 是最小 lineage，不是完整知识图谱。
- Electron 已能托管本地 FastAPI 后端，但仍未做真实代码签名、macOS 公证、自动更新和内置 Python runtime。
