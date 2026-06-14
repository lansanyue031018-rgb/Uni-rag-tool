# 12-mcp-service-spec.md — MCP / Agent 外壳模块 Spec

## 目标

MCP 不再被视为唯一外壳，而是 Interface Gateway 下的一类 transport / protocol 模块。RAG Core 只实现内部能力，外部 Agent 通过不同 Agent Connector 调用这些能力。

## 分层

```txt
RAG Core Service
  ├─ ingest_message
  ├─ search
  ├─ get_chunk
  ├─ reembed_chunk
  └─ health
      ↑
Capability Mapper
      ↑
Transport Adapter
      ↑
Agent Connector
```

## Agent Connector 模块

初期注册：

- `hermes_provider_connector`：Hermes memory provider hook，支持 sync_turn / prefetch / memory tool。
- `hermes_mcp_connector`：Hermes 通过 MCP tools 访问 RAG。
- `univa_mcp_connector`：UniVA 的 mcp_configs.json 形式接入。
- `openclaw_mcp_connector`：OpenClaw 或类 OpenAI Agent 工具系统接入。
- `generic_mcp_connector`：标准 MCP 客户端通用接入。
- `rest_sdk_connector`：给自定义脚本、后台服务、测试工具调用。
- `coming_soon_websocket_connector`：事件流式记忆服务。

## Transport Adapter 模块

- `mcp_stdio_transport`：本地进程 stdio。
- `mcp_streamable_http_transport`：HTTP 传输，占位或实验。
- `mcp_sse_transport`：SSE 传输，占位或实验。
- `rest_http_transport`：FastAPI / Express / Fastify REST。
- `provider_hook_transport`：Hermes Provider 内嵌调用。
- `websocket_transport`：后续实时监控与事件推送。

## 对外能力映射

| 内部能力 | MCP tool | REST API | Hermes Provider | 说明 |
|---|---|---|---|---|
| health | rag_health | GET /api/rag/health | provider.health | 健康检查 |
| ingest_message | rag_ingest_message | POST /api/ingest/message | sync_turn | 原始对话写入 |
| search | rag_search | POST /api/search | prefetch / memory tool | 正式召回 |
| get_chunk | rag_get_chunk | GET /api/chunks/:id | memory detail | 获取完整 chunk |
| reembed_chunk | rag_reembed_chunk | POST /api/chunks/:id/re-embedding | admin only | 默认不对普通 Agent 开启 |

## 不暴露给 Agent 的能力

这些能力只给 Console API / WebUI：

- `/api/search/test`
- eval debug
- 可视化图节点编辑
- 批量迁移向量库
- 全量 reindex 操作
- 模块启停与密钥配置

## 配置示例

```json
{
  "active_connector": "univa_mcp_connector",
  "connectors": {
    "univa_mcp_connector": {
      "transport": "mcp_stdio_transport",
      "enabled_tools": ["rag_health", "rag_search", "rag_ingest_message"],
      "admin_tools_enabled": false,
      "fallback_message": "记忆系统暂时不可用，已跳过外部记忆召回。"
    },
    "hermes_provider_connector": {
      "transport": "provider_hook_transport",
      "sync_turn_enabled": true,
      "prefetch_enabled": true,
      "memory_tool_enabled": true
    }
  }
}
```

## UniVA 配置示例

```json
{
  "mcpServers": {
    "vecmem-rag": {
      "command": "python",
      "args": ["-m", "vecmem.interface_gateway.mcp_stdio_server"],
      "env": {
        "VECMEM_RAG_API": "http://127.0.0.1:7070",
        "VECMEM_CONNECTOR_ID": "univa_mcp_connector"
      }
    }
  }
}
```

## 验收标准

- RAG Core 不 import Hermes / UniVA / OpenClaw 具体代码。
- 至少实现 `generic_mcp_connector` 和 `rest_sdk_connector`。
- Hermes / UniVA / OpenClaw 只通过 connector 模块接入。
- 切换 connector 不影响 retrieval、embedding、vector store。
- MCP 返回结果不包含 WebUI debug 字段。
