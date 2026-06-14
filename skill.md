# skill.md — 模块化 RAG 记忆系统开发技能

## 1. 使用场景

当用户要求修改 `hermes-vecmem / hermes-vecmen`、扩展 VecMemProvider、实现 RAG 记忆、向量数据库、MCP 服务、后台 WebUI、检索测试、embedding 模块或可视化模块时，使用本技能。

## 2. 核心目标

把单一 VecMem 记忆插件升级为“模块化 RAG 记忆系统”：

```txt
原始对话 → 每日 Markdown → raw_messages → chunks → embeddings → vector store → retrieval → evaluation → MCP / WebUI
```

## 3. 工作方式

每次处理需求时，按以下顺序思考：

1. 该需求属于哪个模块：ingest、chunking、embedding、vectorstore、retrieval、evaluation、health、visualization、console_api、interface_gateway、agent_connectors、mcp_server。
2. 是否已有模块实现；没有则先注册 `coming_soon` 占位模块。
3. 是否影响数据库 schema；影响则补 migration。
4. 是否影响 embedding 维度；影响则补 re-embedding 逻辑。
5. 是否需要后台可视化；需要则补 Console API。
6. 是否应该暴露给某个 Agent Connector；调试功能默认不暴露给 MCP/Agent，只暴露给 Console API。

## 4. 模块接口约定

所有模块必须有统一元信息：

```python
@dataclass
class ModuleInfo:
    id: str
    name: str
    category: str
    status: Literal["stable", "experimental", "coming_soon", "disabled"]
    description: str
    config_schema: dict
    capabilities: list[str]
```

未实现模块必须返回：

```json
{
  "ok": false,
  "code": "COMING_SOON",
  "message": "该模块敬请期待"
}
```

## 5. 模块分类

### Ingest Module

负责接收原始对话，先落库，再写每日 md，再生成 chunk。

### Chunk Module

负责文本切块、chunk 编辑、hash、版本、re-embedding 标记。

### Embedding Module

负责调用远程或本地 embedding 模型。必须返回 `dimension`、`model_id`、`provider_id`。

### VectorStore Module

负责写入、删除、搜索向量。必须支持 health check。

### Retrieval Module

负责语义检索、关键词检索、混合检索、rerank、fallback。

### Evaluation Module

负责 Recall@K、MRR、nDCG、后续 LLM Judge。

### Health Module

负责 RAG 心跳、模块状态、失败原因、自动降级策略。

### Visualization Module

负责 list view、graph view、timeline view 等可视化。

### MCP Server Module

只暴露稳定接口：`rag_ingest_message`、`rag_search`、`rag_get_chunk`、`rag_health`。

## 6. 禁止事项

- 不允许把 embedding 直接写死在 chunk 表。
- 不允许 WebUI 调试检索结果自动注入给 MCP 调用方。
- 不允许在 embedding 模型变化后继续复用旧维度向量库而不提示。
- 不允许未实现模块导致服务崩溃。
- 不允许只存向量不保存原始文本来源。

## 7. 输出要求

当生成代码或 spec 时，优先给：

1. 文件路径。
2. 该文件责任。
3. 接口定义。
4. 数据表变化。
5. 验收标准。
6. 后续扩展点。

## 8. Agent 接入层模块化约定

所有 Agent 接入方式都作为模块注册，不能把具体 Agent 的协议写入 RAG Core。

### Interface Adapter Module

负责把内部 RAG 能力映射成外部协议：

- `hermes_provider_adapter`：接 Hermes memory provider / sync_turn / prefetch / memory tool。
- `univa_mcp_adapter`：接 UniVA 的 MCP tools 配置。
- `openclaw_mcp_adapter`：接 OpenClaw / 类 OpenAI Agent 工具调用。
- `generic_mcp_stdio_adapter`：标准 MCP stdio。
- `generic_mcp_sse_adapter`：标准 MCP SSE / streamable HTTP，占位或实验。
- `rest_api_adapter`：给自定义后端、WebUI、脚本调用。
- `websocket_event_adapter`：后续事件流和后台监控使用。

### 接入层禁止事项

- 不允许 Agent Adapter 直接操作向量库。
- 不允许在 UniVA adapter 里写死 Hermes 的字段。
- 不允许把后台 `/api/search/test` 调试结果返回给外部 Agent。
- 不允许各 Agent 适配器各自实现一套检索逻辑。
- 所有 Agent Adapter 必须调用同一个 `RagCoreService` 或 `RagGatewayService`。

### 接入层输出要求

生成接入代码时必须说明：

1. 该 adapter 的目标 Agent。
2. transport 类型：stdio / http / sse / provider_hook / rest / websocket。
3. 对外工具名或 API 路径。
4. 内部调用的 RAG Core 方法。
5. 是否允许 ingest。
6. 是否允许 search。
7. 是否允许 admin/debug。
8. 降级消息格式。
