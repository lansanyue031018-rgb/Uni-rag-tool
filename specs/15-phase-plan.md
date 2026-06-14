# 15-phase-plan.md — 阶段开发计划

## Phase 0：代码阅读与对齐

任务：

- 阅读本地 hermes-vecmem 项目结构。
- 找到 VecMemProvider、EmbedEngine、VecStore、FTS/keyword 相关代码。
- 输出当前架构说明。

验收：

- 标出可复用代码。
- 标出需要拆成模块的代码。

## Phase 1：模块注册表与配置系统

任务：

- 实现 ModuleInfo、ModuleRegistry。
- 注册 embedding、vectorstore、retrieval、evaluation、visualization 占位模块。
- WebUI/API 可列出模块。

验收：

- `/api/modules` 可用。
- coming_soon 模块显示“敬请期待”。

## Phase 2：数据模型与迁移

任务：

- 新增 raw_messages、documents、chunks、embeddings、embedding_jobs、retrieval_logs。
- 实现 migration。

验收：

- 空库可初始化。
- 可插入 raw message 与 chunk。

## Phase 3：原始对话写入与每日 MD

任务：

- 实现 ingest message。
- 每日 MD 追加。
- content_hash 增量判断。

验收：

- 同一天写同一个 md。
- 重复内容不重复 embedding。

## Phase 4：Chunk 查看、编辑、re-embedding

任务：

- 实现 chunks API。
- 编辑 chunk 后标记 needs_embedding。
- 手动 re-embedding job。

验收：

- 后台可编辑 chunk。
- 编辑后旧 embedding stale。

## Phase 5：Embedding 模块化

任务：

- 实现 openai compatible embedder。
- 实现 sentence-transformers local embedder。
- 实现 fallback embedder。
- 检测维度变化。

验收：

- 可切换 embedder。
- 维度变化有提醒。

## Phase 6：VectorStore 模块化

任务：

- 实现 SQLite BLOB 最小向量库。
- 对接 sqlite-vec。
- 预留 pgvector adapter。

验收：

- 至少一种向量库可检索。
- 切换未实现向量库显示敬请期待。

## Phase 7：Retrieval 模块化

任务：

- 实现 keyword_search。
- 实现 semantic_search。
- 实现 hybrid_search。
- 实现 fallback 策略。

验收：

- 后台可测试检索。
- retrieval_logs 有记录。

## Phase 8：Evaluation 模块

任务：

- 实现 eval_queries / eval_runs。
- 实现 Recall@K、MRR、nDCG。

验收：

- 可对同一 query 比较不同 retriever。

## Phase 9：Health 与降级

任务：

- 实现 RAG health。
- 实现召回阈值。
- 实现服务不可用时 MCP 自定义消息。

验收：

- 关闭 embedding 服务时系统能 fallback。

## Phase 10：Interface Gateway 与 Agent Connector

任务：

- 实现 Interface Gateway。
- 实现 AgentConnector、TransportAdapter、CapabilityMapper。
- 注册 hermes_provider_connector、univa_mcp_connector、openclaw_mcp_connector、generic_mcp_connector、rest_sdk_connector。
- 至少实现 `generic_mcp_connector` 与 `rest_sdk_connector`。
- 其他 connector 可先设为 `experimental` 或 `coming_soon`。

验收：

- `/api/interface/connectors` 可列出所有接入模块。
- REST 和 MCP 两种入口调用同一个 RAG Core。
- 切换 connector 不影响 RAG Core。
- Agent-facing response 不包含 WebUI debug 字段。

## Phase 11：具体 Agent 接入验证

任务：

- 验证 UniVA MCP 配置示例。
- 验证 Hermes Provider Hook 或 Hermes MCP 接入方式。
- 验证 OpenClaw connector 的工具描述与超时策略。
- 完成不可用/低置信度/fallback 响应测试。

验收：

- UniVA 可通过 MCP 调用 `rag_health` 与 `rag_search`。
- Hermes 接入方式有最小示例。
- OpenClaw connector 至少完成配置模板。
- 任一 connector 失败不影响后台 Console API。

## Phase 12：Visualization Engine

任务：

- 实现 list_chunk_view。
- 预留 graph_knowledge_view。

验收：

- 后台可查看 chunk 列表。
- graph 模块显示敬请期待。
