# UniRAG Local Tool 操作手册

本文面向当前本地个人使用版本。默认只建议绑定 `127.0.0.1` 使用；当前版本尚未加入认证、授权和 rate limit，不要直接暴露到公网。

## 1. 能力概览

- FastAPI Console API：健康检查、模块注册、RAG 入库、检索测试、Chunk 管理、Reindex、Eval、Memory Map、Interface/MCP、审计日志。
- Vue3 + Vite 控制台：系统总览、RAG 入库、检索测试、Chunk 管理、Reindex、Eval、Memory Map、Interface/MCP、操作日志。
- Electron 桌面端：打包后启动并监控本地 FastAPI 后端，然后加载 Vue 控制台。
- MCP stdio：只暴露 `rag_health`、`rag_ingest_message`、`rag_search`，不暴露 WebUI/admin 能力。
- RAG 流程：`raw_message -> document -> fixed_length_chunker -> chunks -> embedding -> SQLite BLOB vector store -> retrieval -> passthrough reranker`。

<img src="./docs/introductions/modules.png" title="" alt="demo" width="8500">
<img src="./docs/introductions/tests.png" title="" alt="tests" width="850">
<img src="./docs/introductions/manage.png" title="" alt="manage" width="850">
<img src="./docs/introductions/edges_and_nodes.png" title="" alt="edges_and_nodes" width="850">
<img src="./docs/introductions/edges_and_nodes_2.png" title="" alt="edges_and_nodes_2" width="850">
## 2. 依赖与环境

当前项目没有使用 uv、conda、Poetry 或 Pipenv。推荐环境是：

- Python：本地 `.venv + pip`
- Node.js：`npm ci` 读取 `package-lock.json`

依赖声明文件：

```txt
veccore/requirements.txt
apps/console-web/package.json
apps/console-web/package-lock.json
```

当前没有这些依赖声明文件：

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

后端、Console API、MCP stdio 都运行在 Python 环境中。推荐使用 `.venv`：

```powershell
cd E:\Codexprogram\workspace4-unirag
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
python -m pip install -r veccore\requirements.txt
```

`veccore/requirements.txt` 声明 FastAPI、uvicorn、httpx、pydantic、sqlite-vec 等 Python 依赖。桌面端当前不会内置 Python runtime；打包后的 exe 仍依赖本机可用的 Python 和已安装的这些 Python 包。

### Node.js 前端与桌面端环境

前端 Web 控制台、Electron 主进程和 Electron 打包工具都使用 Node.js/npm：

```powershell
cd E:\Codexprogram\workspace4-unirag\apps\console-web
npm ci
```

`package.json` 中声明：

```json
"engines": {
  "node": ">=20.19.0",
  "npm": ">=10.0.0"
}
```

如果运行 `npm run desktop:installer` 时提示 `vue-tsc 不是内部或外部命令`，说明当前工作树还没有执行 `npm ci`，导致 `node_modules/.bin/vue-tsc` 不存在。

## 3. 配置文件

运行时配置模板：

```txt
.env.example
```

`.env.example` 是正式桌面端和 MCP stdio 首次生成 `runtime.env` 的模板。不要提交真实 key，也不要把真实 key 写进仓库、zip、exe、asar 或 installer；真实 embedding key 应写入用户运行目录中的 `runtime.env`，或通过控制台配置弹窗保存。源码开发态默认使用项目内 `data/`，不依赖本地 `.env` 选择数据路径。

常用配置：

```dotenv
VECCORE_EMBEDDING_API_BASE=https://example.test/v1
VECCORE_EMBEDDING_API_KEY=<your-key>
VECCORE_EMBEDDING_MODEL=<embedding-model>
VECCORE_EMBEDDING_TIMEOUT_SECONDS=30
VECCORE_ACTIVE_PIPELINE=vector_rag
VECCORE_RAG_DB_PATH=data/sqlite/rag-demo.db
VECCORE_GRAPH_RAG_DB_PATH=data/sqlite/graph-rag.db
VECCORE_RAW_MD_DIR=data/raw-md
VECCORE_CHUNK_SIZE=1200
VECCORE_CHUNK_OVERLAP=120
```

打包后的桌面端不会读取安装目录中的 `.env`。首次启动会在用户数据目录生成：

```txt
%APPDATA%\UniRAG Local Tool\config\runtime.env
```

embedding key、模型、数据库路径、raw-md 目录等运行时配置写入这个文件，或在系统总览模块配置弹窗中保存。`runtime.env` 的文件位置在控制台中只读展示，不能通过前端修改；可编辑的是 `VECCORE_RAG_DB_PATH`、`VECCORE_RAW_MD_DIR`、embedding key 等字段值。打包后的 exe、installer 安装版和 MCP stdio 默认共用 `%APPDATA%\UniRAG Local Tool` 下的这套运行数据。

## 4. 本地 Web 控制台

在项目根目录运行：

```powershell
.\scripts\run-local-tool.ps1
```

该脚本会：

- 读取 `.env.example` 的非私密默认值，但忽略本地 `.env`
- 固定使用源码项目内 `data/sqlite/rag-demo.db` 和 `data/raw-md`
- 使用当前 Python 环境安装 `veccore/requirements.txt`
- 如果 `apps/console-web/node_modules` 不存在，则执行 `npm ci`
- 启动 FastAPI 后端和 Vite 前端

默认地址：

```txt
Web 控制台: http://127.0.0.1:5173
Console API: http://127.0.0.1:8765
```

关闭本地工具：

```powershell
.\scripts\stop-local-tool.ps1
```

预览将关闭哪些进程：

```powershell
.\scripts\stop-local-tool.ps1 -WhatIfOnly
```

## 5. MCP 使用方式

UniRAG 现在同时保留 stdio MCP 和 HTTP MCP，两者都只暴露：

```txt
rag_health
rag_ingest_message
rag_search
```

### stdio MCP

MCP 和 Web/Electron 不是同一个入口。Agent 如需按需启动本地进程，继续使用 stdio MCP：

```powershell
.\scripts\run-mcp-server.ps1
```

这个脚本最终运行：

```powershell
python -m veccore.interface_gateway.mcp_stdio_server
```

`run-mcp-server.ps1` 会优先复用桌面端同一套用户运行时配置：

```txt
%APPDATA%\UniRAG Local Tool\config\runtime.env
%APPDATA%\UniRAG Local Tool\data\sqlite\rag-demo.db
%APPDATA%\UniRAG Local Tool\data\raw-md
```

如果 `runtime.env` 不存在，脚本会从安装目录或源码目录中的 `.env.example` 自动生成，并把 SQLite 和 raw-md 默认指向用户数据目录。这样 Agent 通过 MCP 写入的 raw message、chunk、embedding、audit/retrieval 记录，可以在控制台前端实时查看。

Codex Desktop stdio 配置示例：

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

### HTTP MCP

HTTP MCP 挂载到现有 FastAPI Console API，同端口复用 Electron 后端默认地址：

```txt
http://127.0.0.1:8765/mcp
```

支持的 JSON-RPC MCP 方法：

```txt
initialize
tools/list
tools/call
```

Codex 标准 HTTP MCP 配置片段：

```toml
[mcp_servers.unirag-rag]
url = "http://127.0.0.1:8765/mcp"
enabled = true
enabled_tools = ["rag_health", "rag_ingest_message", "rag_search"]
startup_timeout_sec = 10
tool_timeout_sec = 120
```

Electron 打开应用时，后端仍使用：

```txt
127.0.0.1:8765
```

因此 `/mcp` 会随 Console API 自动可访问，不需要另开独立端口。

如果后期你显式以内网方式启动：

```powershell
python -m uvicorn veccore.console_api.app:app --host 0.0.0.0 --port 8765
```

同一局域网其它设备可以按实际 IP 配：

```toml
[mcp_servers.unirag-rag]
url = "http://你的电脑局域网IP:8765/mcp"
enabled = true
enabled_tools = ["rag_health", "rag_ingest_message", "rag_search"]
startup_timeout_sec = 10
tool_timeout_sec = 120
```

### stdio MCP 与 HTTP MCP 的区别

- stdio MCP：每次由客户端拉起本地子进程，适合传统 MCP 本地命令接入。
- HTTP MCP：复用已运行的 UniRAG Console API / Electron 后端，适合 Codex 等 Agent 长驻连接，不必每次 stdio 启停。
- 两者当前共用同一套工具逻辑与能力边界，不暴露 WebUI/admin 能力。

### Agent 自描述与 UTF-8 约定

MCP `tools/list` 会为三个 Agent 工具返回参数说明和中文 few-shot；
`rag_health` 还会返回 `agent_usage`，说明 UTF-8 编码、推荐调用顺序和相同的安全示例。
HTTP MCP 响应显式使用 `application/json; charset=utf-8`。

设计边界：Agent 仍只能看到 `rag_health`、`rag_ingest_message`、`rag_search`；
不新增编码转换模块，不自动猜测 GBK 等非标准 JSON 编码，也不把控制台 REST 接口加入 MCP 工具清单。
已经在客户端侧损坏为问号的文本无法由服务端恢复，应使用原始文本重新入库。

### 安全说明

当前 **无认证体系**。代码与文档都明确只建议默认本机：

```txt
127.0.0.1
```

不要直接暴露到公网。若显式使用 `0.0.0.0` 或局域网 IP，只应在你明确控制的内网环境下使用。

安装包会把 MCP 脚本安装到应用安装目录：

```txt
<应用安装目录>\resources\backend\scripts\run-mcp-server.ps1
<应用安装目录>\resources\backend\scripts\load-env.ps1
```

## 6. 桌面端命令

以下命令都在前端目录执行：

```powershell
cd E:\Codexprogram\workspace4-unirag\apps\console-web
```

安装 Node 依赖：

```powershell
npm ci
```

配置检查：

```powershell
npm run desktop:check
```

普通 Vite 开发服务：

```powershell
npm run dev
```

Electron 开发模式：

```powershell
npm run dev
npm run desktop:dev
```

`desktop:dev` 和本地 Web 控制台一样使用源码项目内 `data/`，不会使用 `%APPDATA%\@unirag\console-web` 作为后端数据目录。

目录打包，生成 `release/win-unpacked`：

```powershell
npm run desktop:pack
```

构建安装包和 portable 产物：

```powershell
npm run desktop:installer
```

`desktop:installer` 等价于 `desktop:dist`。当前 NSIS 安装包允许选择应用安装目录；per-machine 安装默认通常是：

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

检索日志、audit 操作日志、eval 查询/结果、embedding job、Memory Map / visualization 使用的 raw message、document、chunk、embedding 关系都存储在同一个 SQLite RAG DB 中；raw markdown archive 单独存储在 `data/raw-md/`。

## 7. REST 快速测试

```powershell
Invoke-RestMethod http://127.0.0.1:8765/health
Invoke-RestMethod http://127.0.0.1:8765/api/modules
Invoke-RestMethod http://127.0.0.1:8765/api/rag/health
Invoke-RestMethod http://127.0.0.1:8765/api/graph-rag/health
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

Graph RAG Phase 1 结构化导入：

```powershell
Invoke-RestMethod `
  -Uri http://127.0.0.1:8765/api/graph-rag/import/structured `
  -Method Post `
  -ContentType "application/json" `
  -Body (@{
    source = "manual-structured-import"
    nodes = @(
      @{ node_id = "person_ada"; name = "Ada"; type = "person" },
      @{ node_id = "project_unirag"; name = "UniRAG"; type = "project" }
    )
    edges = @(
      @{
        edge_id = "edge_ada_unirag"
        source_node_id = "person_ada"
        target_node_id = "project_unirag"
        relation_type = "builds"
        evidence = "Ada builds UniRAG."
        confidence = 0.9
      }
    )
  } | ConvertTo-Json -Depth 5)

Invoke-RestMethod http://127.0.0.1:8765/api/graph-rag/nodes
Invoke-RestMethod http://127.0.0.1:8765/api/graph-rag/edges
```

Graph RAG Phase 2 CSV 表格导入与一跳浏览：

```txt
examples/graph-rag-sample-nodes.csv
examples/graph-rag-sample-edges.csv
```

CSV 字段：

```txt
nodes: node_id,name,type,properties_json
edges: edge_id,source_node_id,target_node_id,relation_type,evidence,confidence,properties_json
```

REST 入口：

```txt
POST /api/graph-rag/import/csv
GET  /api/graph-rag/nodes/{node_id}
GET  /api/graph-rag/nodes/{node_id}/neighbors
```

CSV 导入使用整批校验：缺字段、`properties_json` 非法、`confidence` 超出 0..1、边引用不存在节点时，不写入 `graph_nodes` / `graph_edges`，只返回错误报告并记录 failed import job。WebUI 的 Graph RAG 页面可一键填充示例 CSV、导入节点/边、点击节点查看详情和一跳入边/出边；当前视图是轻量 SVG 邻居视图，不是 Canvas 大图谱、图编辑器、LLM 抽取或图向量检索。

Graph RAG Phase 3 图嵌入、检索与 Memory Map 联动：

```txt
POST /api/graph-rag/embeddings/reindex
GET  /api/graph-rag/embeddings/jobs
POST /api/graph-rag/search
GET  /api/graph-rag/edges/{edge_id}
```

`POST /api/graph-rag/embeddings/reindex` 会立即创建后台任务并返回 `job_id`，不再阻塞等待全部节点和边嵌入完成。任务状态可通过 `GET /api/graph-rag/embeddings/jobs` 查询，状态包括 `pending`、`running`、`completed`、`partial_failed`、`failed`。

Graph Search 当前闭环是：`query -> embedding -> node/edge vector search -> one-hop subgraph`。WebUI 的 Graph RAG 检索结果会显示节点/边命中、score、model、evidence，并把最近一次检索子图优先显示到 Memory Map。Memory Map 会标明当前显示来源：最近检索子图、选中节点一跳图或全量图数据。

当前图谱画布仍是轻量 SVG 实现，支持缩放、拖拽、节点点击、边点击、选中高亮、检索命中高亮和边方向箭头；它不是 G6 完整图编辑器。`graph_extractor_llm` 和 `graph_semantic_segmenter` 仍保持 `coming_soon`，本阶段不接入 LLM 主体/关系抽取。

## 8. 本地工具 ZIP 打包

```powershell
.\scripts\package-local-tool.ps1
```

默认输出到当前用户“下载”目录。ZIP 不包含 `.env`、SQLite 数据库、`node_modules`、`dist`、Git 历史和本地缓存。

## 9. 不建议放进初期运行包的内容

- `.git/`、`.worktrees/`、`worktrees/`
- `.env`、`.env.*`，但保留 `.env.example`
- `node_modules/`
- `apps/console-web/dist/`
- `apps/console-web/release/`
- `__pycache__/`、`.pytest_cache/`、`.mypy_cache/`、`.ruff_cache/`
- `.venv/`、`venv/`
- `data/`、`*.db`、`*.db-wal`、`*.db-shm`

## 10. 后续阶段与 Graph RAG 规划

当前普通 RAG 主链路已经具备本地个人工具的最小闭环。Graph RAG Phase 1 已加入模块占位、独立 SQLite 存储骨架和结构化导入闭环；LLM 自动抽取、Graph vector retrieval 和完整知识图谱视图仍是后续阶段。下一阶段继续按“逐步增加模块”的方式推进，而不是一次性堆所有模块：

1. 先补模块注册与 WebUI 占位：让新增模块能在系统总览中看到状态、配置入口和 coming soon/experimental 标记。
2. 再做单模块最小实现：每次只让一个模块具备 API、WebUI、测试和降级路径。
3. 最后再让 MCP 或其他 Agent connector 暴露稳定能力；未稳定前不要默认开放给 Agent。

建议后续模块顺序：

- Graph RAG store / graph extractor / structured graph importer。
- Graph vector retrieval 与 graph_knowledge_view。
- 更正式的 reranker 模块。
- 数据备份/恢复、认证授权、rate limit 等发布级能力。

### Pipeline Profile 与阶段模块

当前控制台不再把 Graph RAG 作为长期独立页面，而是通过后端定义的
pipeline profile 切换同一套页面：

```txt
vector_rag
graph_rag
```

每个 profile 都由这些阶段组成：

```txt
ingest -> segmentation -> extraction -> embedding -> store
-> retrieval -> rerank -> visualization -> eval
```

关键 API：

```txt
GET    /api/pipelines
GET    /api/pipelines/active
PATCH  /api/pipelines/active
GET    /api/pipelines/{profile_id}/stages
```

后端返回每个阶段可用模块、当前选中模块、实现路径，以及不兼容模块的
disabled reason。前端只消费这些约束，不在 Vue 里单独写死兼容矩阵。

切换到 `graph_rag` 后：

```txt
Ingest      显示 CSV/JSON 图导入
Manage      显示 graph nodes / graph edges
Memory Map  显示 node/edge graph view
Search      显示 graph_vector_retriever 检索闭环
Reindex     显示 graph node/edge embedding 后台任务
Eval        暂时显示 graph eval placeholder
```

active profile 可持久化到 runtime.env：

```dotenv
VECCORE_ACTIVE_PIPELINE=vector_rag
```

### Graph RAG 与普通 RAG 的边界

普通 RAG 与 Graph RAG 应该是两条相关但独立的数据链路。

普通 RAG 当前链路：

```txt
raw_message -> document -> fixed_length_chunker -> chunks -> chunk embedding -> SQLite RAG DB -> retrieval
```

Graph RAG 后续链路：

```txt
raw text/document/table
  -> graph_semantic_segmenter 或 structured_graph_importer
  -> graph_extractor_llm
  -> graph_nodes / graph_edges
  -> node embeddings / edge embeddings / optional triple embeddings
  -> Graph RAG DB -> graph retrieval
```

Graph RAG 不应直接复用普通 RAG 的 `chunks` / `embeddings` 作为最终图结构。建议使用单独存储文件，例如：

```txt
%APPDATA%\UniRAG Local Tool\data\sqlite\graph-rag.db
```

Graph RAG 最小存储应包含：

- `graph_nodes`：实体、概念、事件、主题等节点。
- `graph_edges`：主体、客体、关系类型、证据文本、置信度。
- `graph_node_embeddings`：节点名称、别名、描述的向量。
- `graph_edge_embeddings`：边关系、证据句、边描述的向量。
- `graph_triple_embeddings`：`subject - predicate - object` 三元组整体向量，可选。
- `graph_import_jobs`、`graph_embedding_jobs` 和 `graph_retrieval_logs`：导入、嵌入重建、抽取、检索记录。

普通 RAG 的 chunk 可以作为 Graph RAG 节点/边的证据来源引用，例如保存 `raw_message_id`、`document_id`、`chunk_id`，但这只是追溯关系，不代表两个系统共用同一张 embedding 表。

### Graph RAG 入库方式

Graph RAG 至少支持两种入口：

1. LLM 语义抽取：对自然语言调用大模型 API，抽取主体、客体、关系、属性、事件和证据句，再写入节点和边。这个模型是抽取模型，不等同于 embedding 模型。
2. 结构化表格导入：如果用户已有 CSV、Excel、JSON 或数据库导出的节点表和边表，可以绕过 LLM 抽取，直接导入 nodes / edges，然后再执行节点、边或三元组 embedding。

这也意味着 Graph RAG 的“分块”不同于当前 `fixed_length_chunker`。Graph RAG 更适合按句子、语义窗口、段落、表格行或已有结构化记录作为抽取输入，而不是把固定长度 chunk 直接当作图节点或图边。

### Graph RAG 可视化边界

当前 Memory Map 是 lineage 视图：

```txt
raw_message -> document -> chunk -> embedding
```

它不是完整知识图谱，也不是 raw-md 文件浏览器。后续 `graph_knowledge_view` 应展示真实 Graph RAG 节点和边：

```txt
graph_node -> graph_edge -> graph_node
```
