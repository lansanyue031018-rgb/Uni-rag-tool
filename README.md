# UniRAG 本地工具操作手册

本文面向当前本地个人使用版本。默认只建议绑定 `127.0.0.1` 使用；当前版本还没有认证、授权和 rate limit，不要直接暴露公网�?
## 1. 能力概览

- FastAPI Console API：健康检查、模块注册、RAG 入库、检索测试、Chunk 管理、Reindex、Eval、Memory Map、Interface/MCP、审计日志�?- Vue3 + Vite 控制台：系统总览、RAG 入库、检索测试、Chunk 管理、Reindex、Eval、Memory Map、Interface/MCP、操作日志�?- Electron 桌面端：打包后启动和监控本地 FastAPI 后端，并加载 Vue 控制台�?- MCP stdio：只暴露 `rag_health`、`rag_ingest_message`、`rag_search`，不暴露 WebUI/admin 能力�?- RAG 流程：`raw_message -> document -> fixed_length_chunker -> chunks -> embedding -> SQLite BLOB vector store -> retrieval -> passthrough reranker`�?
## 2. 依赖声明与环境类�?
当前项目没有使用 uv、conda、Poetry �?Pipenv。推荐环境是�?
- Python：项目本�?`.venv + pip`
- Node.js：`npm ci` 读取 `package-lock.json`

依赖声明文件位置�?
```txt
E:\Codexprogram\workspace4-unirag\veccore\requirements.txt
E:\Codexprogram\workspace4-unirag\apps\console-web\package.json
E:\Codexprogram\workspace4-unirag\apps\console-web\package-lock.json
```

当前没有这些依赖声明文件�?
```txt
pyproject.toml
uv.lock
environment.yml
environment.yaml
poetry.lock
Pipfile
Pipfile.lock
pnpm-lock.yaml
yarn.lock
```

### Python 后端环境

后端、Console API、MCP stdio 都运行在 Python 环境中。推荐使�?`.venv`�?
```powershell
cd E:\Codexprogram\workspace4-unirag
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
python -m pip install -r veccore\requirements.txt
```

运行依赖声明文件�?
```txt
veccore\requirements.txt
```

该文件声�?FastAPI、uvicorn、httpx、pydantic、sqlite-vec �?Python 依赖。桌面端当前不会内置 Python runtime；打包后�?exe 仍依赖本机可用的 Python 和已安装的这�?Python 包�?
### Node.js 前端与桌面端环境

前端 Web 控制台、Electron 主进程、Electron 打包工具都使�?Node.js/npm�?
```powershell
cd E:\Codexprogram\workspace4-unirag\apps\console-web
npm ci
```

运行依赖声明文件�?
```txt
apps\console-web\package.json
apps\console-web\package-lock.json
```

`package.json` 中已声明�?
```json
"engines": {
  "node": ">=20.19.0",
  "npm": ">=10.0.0"
}
```

如果运行 `npm run desktop:installer` 时报 `vue-tsc 不是内部或外部命令`，说明当前工作树还没有执�?`npm ci`，导�?`node_modules/.bin/vue-tsc` 不存在�?
## 3. 配置文件

源码开发态首次使用：

```powershell
Copy-Item .env.example .env
notepad .env
```

`.env.example` 是默认模板，`.env` 是本机覆盖值。不要提�?`.env`，也不要把真�?key 写进仓库、ZIP、exe、asar �?installer�?
常用配置�?
```dotenv
VECCORE_EMBEDDING_API_BASE=https://example.test/v1
VECCORE_EMBEDDING_API_KEY=<your-key>
VECCORE_EMBEDDING_MODEL=<embedding-model>
VECCORE_EMBEDDING_TIMEOUT_SECONDS=30
VECCORE_RAG_DB_PATH=data/sqlite/rag-demo.db
VECCORE_RAW_MD_DIR=data/raw-md
VECCORE_CHUNK_SIZE=1200
VECCORE_CHUNK_OVERLAP=120
```

打包后的桌面端不会读取安装目录中�?`.env`。首次启动会在用户数据目录生成：

```txt
%APPDATA%\UniRAG Local Tool\config\runtime.env
```

embedding key、模型、数据目录等运行时配置写入这个文件，或在系统总览模块配置弹窗中保存。`runtime.env` 的位置在控制台中只读展示，不能通过前端修改；可编辑的是 `VECCORE_RAG_DB_PATH`、`VECCORE_RAW_MD_DIR`、embedding key 等字段值�?
## 4. 本地 Web 控制�?
在项目根目录运行�?
```powershell
.\scripts\run-local-tool.ps1
```

该脚本会�?
- 读取 `.env.example` �?`.env`
- 使用当前 Python 环境安装 `veccore\requirements.txt`
- 如果 `apps\console-web\node_modules` 不存在，则执�?`npm ci`
- 启动 FastAPI 后端�?Vite 前端

默认地址�?
```txt
Web 控制�? http://127.0.0.1:5173
Console API: http://127.0.0.1:8765
```

关闭本地工具�?
```powershell
.\scripts\stop-local-tool.ps1
```

预览将关闭哪些进程：

```powershell
.\scripts\stop-local-tool.ps1 -WhatIfOnly
```

## 5. MCP 使用方式

MCP �?Web/Electron 不是同一个入口�?
Agent 正式接入时，建议�?Agent 按需启动 MCP stdio 服务，也就是配置�?
```powershell
.\scripts\run-mcp-server.ps1
```

这个脚本最终运行：

```powershell
python -m veccore.interface_gateway.mcp_stdio_server
```

MCP 只提供：

```txt
rag_health
rag_ingest_message
rag_search
```

`run-mcp-server.ps1` 会优先复用桌面端同一套用户运行时配置�?
```txt
%APPDATA%\UniRAG Local Tool\config\runtime.env
%APPDATA%\UniRAG Local Tool\data\sqlite\rag-demo.db
%APPDATA%\UniRAG Local Tool\data\raw-md
```

如果 `runtime.env` 不存在，脚本会从安装目录或源码目录中�?`.env.example` 自动生成，并�?SQLite �?raw-md 默认指向用户数据目录。这�?Agent 通过 MCP 写入�?raw message、chunk、embedding �?audit/retrieval 记录，可以在控制台前端实时查看�?
Codex Desktop 配置示例�?
```toml
[mcp_servers.unirag-rag]
type = "stdio"
command = "powershell"
args = ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "E:/Codexprogram/workspace4-unirag/scripts/run-mcp-server.ps1"]
cwd = "E:/Codexprogram/workspace4-unirag"
enabled = true
startup_timeout_sec = 10
tool_timeout_sec = 90
```

安装包会�?MCP 脚本安装到应用安装目录：

```txt
<应用安装目录>\resources\backend\scripts\run-mcp-server.ps1
<应用安装目录>\resources\backend\scripts\load-env.ps1
```

## 6. 桌面端命�?
以下命令都在前端目录执行�?
```powershell
cd E:\Codexprogram\workspace4-unirag\apps\console-web
```

安装 Node 依赖�?
```powershell
npm ci
```

配置检查：

```powershell
npm run desktop:check
```

普�?Vite 开发服务：

```powershell
npm run dev
```

Electron 开发模式：

```powershell
npm run dev
npm run desktop:dev
```

目录打包，生�?`release\win-unpacked`�?
```powershell
npm run desktop:pack
```

构建安装包和 portable 产物�?
```powershell
npm run desktop:installer
```

`desktop:installer` 等价�?`desktop:dist`。当�?NSIS 安装包允许选择应用安装目录；per-machine 安装默认通常是：

```txt
C:\Program Files\UniRAG Local Tool
```

用户运行数据默认在：

```txt
%APPDATA%\UniRAG Local Tool\
  config/runtime.env
  data/sqlite/rag-demo.db
  data/raw-md/YYYY-MM-DD.md
  logs/backend.log
```

## 7. REST 快速测�?
```powershell
Invoke-RestMethod http://127.0.0.1:8765/health
Invoke-RestMethod http://127.0.0.1:8765/api/modules
Invoke-RestMethod http://127.0.0.1:8765/api/rag/health
Invoke-RestMethod http://127.0.0.1:8765/api/runtime/config
```

入库和检索：

```powershell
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

Invoke-RestMethod `
  -Uri http://127.0.0.1:8765/api/search/test `
  -Method Post `
  -ContentType "application/json" `
  -Body '{"query":"fixed length chunking smoke","top_k":5,"retriever_id":"hybrid_search","debug":true}'
```

## 8. 本地工具 ZIP 打包

```powershell
.\scripts\package-local-tool.ps1
```

默认输出到当前用户“下载”目录。ZIP 不包�?`.env`、SQLite 数据库、`node_modules`、`dist`、Git 历史和本地缓存�?
## 9. 不建议放进初期运行包的内�?
- `.git/`、`.worktrees/`、`worktrees/`
- `.env`、`.env.*`，但保留 `.env.example`
- `node_modules/`
- `apps/console-web/dist/`
- `apps/console-web/release/`
- `__pycache__/`、`.pytest_cache/`、`.mypy_cache/`、`.ruff_cache/`
- `.venv/`、`venv/`
- `data/`、`*.db`、`*.db-wal`、`*.db-shm`

## 10. 残余风险

- 仍无认证/授权/rate limit，仅限本机个人使用�?- 数据备份/恢复暂未做�?- audit log 已有，但不是防篡改合规审计系统�?- reindex 已后台化，但还没�?cancel/pause/retry UI�?- Electron 已能托管本地 FastAPI 后端，但仍未做真实代码签名、macOS 公证、自动更新和内置 Python runtime�?
