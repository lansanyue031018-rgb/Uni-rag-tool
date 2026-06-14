# agent.md — Hermes-VecMem 模块化 RAG 记忆系统开发代理指令

## 1. 项目定位

本项目以本地已下载的 `hermes-vecmem / hermes-vecmen` 项目为基础，进行“模块化 RAG 记忆系统”改造。目标不是只做一个 sqlite-vec 语义搜索插件，而是做成一个可长期扩展的记忆基础设施：

- 原始对话先落盘，再进入 chunk / embedding / retrieval 流程。
- 每日原始对话写入同一个 Markdown 归档文件。
- 新增或修改后的内容才需要重新向量化。
- embedding、向量库、检索策略、测试评估、可视化、MCP 暴露层全部模块化。
- 后台 WebUI 可以切换模块；未实现模块显示“敬请期待”。
- MCP 服务只是外部 Agent 的一种调用出口，不应与底层 RAG 实现强绑定。
- Agent 接入层也必须模块化：Hermes Provider Hook、UniVA MCP、OpenClaw MCP、Generic MCP、REST API、WebSocket/SSE 等都应通过 Interface Adapter 注册。

## 2. 架构参考

参考当前 VecMem 架构：

```txt
Hermes Agent 会话循环
  ↓ sync_turn / prefetch / memory工具
VecMemProvider
  ├─ EmbedEngine
  ├─ VecStore
  ├─ Keyword/FTS 检索
  └─ 内置记忆 / Markdown / SQLite 记忆层
```

改造后的目标架构：

```txt
Hermes / UniVA / OpenClaw / 其他 Agent
  ↓ Agent Connector / MCP Transport / Provider Hook / REST SDK
Interface Gateway
  ├─ Hermes Provider Adapter
  ├─ UniVA MCP Adapter
  ├─ OpenClaw MCP Adapter
  ├─ Generic MCP Adapter
  ├─ REST / WebSocket / SSE Adapter
  └─ Auth / RateLimit / Capability Mapping
  ↓
RAG Gateway
  ├─ Ingest Module          原始对话接收、每日 MD 落盘、增量判断
  ├─ Chunk Module           chunk 切分、编辑、版本、hash
  ├─ Embedding Module       OpenAI / 兼容接口 / sentence-transformers / fallback
  ├─ VectorStore Module     sqlite-vec / pgvector / qdrant / coming soon
  ├─ Retrieval Module       semantic / keyword / hybrid / rerank / fallback
  ├─ Evaluation Module      Recall@K / MRR / nDCG / LLM judge
  ├─ Health Module          心跳、降级、阈值、错误展示
  ├─ Visualization Module   list / graph / timeline / coming soon
  ├─ Console API            后台 WebUI 调试，不直接返回 Agent
  └─ Interface Adapter      MCP / Provider Hook / REST / WebSocket 等可替换外壳
```

## 3. 开发原则

1. **先数据系统，后 MCP 包装。** MCP 只调用已稳定的服务能力。
2. **所有模块都走注册表。** 每个模块必须声明 `id / name / status / capability / config_schema`。
3. **未实现模块不能导致后端报错。** WebUI 切换时返回 `coming_soon`。
4. **embedding 与 chunk 分表。** 一个 chunk 可对应多个 embedding 模型、多种维度、多种向量库。
5. **embedding 模型变化必须触发维度检查。** 维度不一致时提示重新嵌入，并支持自动重建开关。
6. **原始数据不可丢。** raw message 与每日 Markdown 是追溯层，chunk 是加工层，embedding 是索引层。
7. **WebUI 调试检索与 MCP 正式检索分离。** 测试结果可展示给后台，但不自动发给调用 MCP 的 Agent。
8. **故障可降级。** RAG 不可用、召回低于阈值、embedding 失败时，按配置返回自定义消息或 fallback 检索。
9. **Agent 接入外壳也必须模块化。** MCP 只是 transport/protocol 之一，不能把 Hermes、UniVA、OpenClaw 的适配逻辑写死在 RAG Core。
10. **内部能力与外部协议分离。** RAG Core 只提供 `ingest/search/get_chunk/health/reindex` 等能力；外部适配层负责把这些能力映射成 MCP tools、Hermes provider hook、OpenClaw tool、REST SDK 或 WebSocket 事件。

## 4. 推荐工程目录

```txt
hermes-vecmem/
├─ agent.md
├─ skill.md
├─ specs/
├─ vecmem/
│  ├─ core/
│  │  ├─ registry.py
│  │  ├─ config.py
│  │  ├─ events.py
│  │  └─ errors.py
│  ├─ ingest/
│  ├─ chunking/
│  ├─ embedding/
│  ├─ vectorstores/
│  ├─ retrieval/
│  ├─ evaluation/
│  ├─ health/
│  ├─ visualization/
│  ├─ console_api/
│  └─ mcp_server/
├─ migrations/
├─ webui/
└─ data/
   ├─ raw-md/
   ├─ sqlite/
   └─ exports/
```

## 5. 开发阶段

按 `specs/15-phase-plan.md` 执行。每个阶段必须满足：

- 有接口定义。
- 有最小测试样例。
- 有健康检查。
- 有 WebUI 或 API 可观察入口。
- 有失败处理与降级路径。

## 6. 每次提交前检查

- 数据库迁移能从空库执行。
- daily md 可以正常追加。
- 未修改 chunk 不重复 embedding。
- 修改 chunk 后旧 embedding 标记 stale，新 embedding 进入任务队列。
- 当前 embedding 维度与 vector store 维度一致。
- 检索模块切换不会破坏已有数据。
- coming_soon 模块返回友好提示，而不是异常。
- 至少一个 Agent Connector 可启动，`rag_health` 可返回状态。
- 切换 Hermes / UniVA / OpenClaw / Generic MCP 接入模块不会改变 RAG Core 的内部接口。
