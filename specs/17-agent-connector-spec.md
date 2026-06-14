# 17-agent-connector-spec.md — Hermes / UniVA / OpenClaw 接入 Spec

## 目标

为不同 Agent 框架提供可插拔 connector，保证同一个 RAG Core 可以长期适配不同宿主。

## Connector 清单

### hermes_provider_connector

适配 Hermes memory provider 生命周期：

- `sync_turn`：把本轮原始对话写入 RAG。
- `prefetch`：在用户输入前后进行记忆召回。
- `memory_tool`：暴露可调用记忆工具。
- `health`：报告 provider 与 RAG Core 状态。

配置：

```json
{
  "id": "hermes_provider_connector",
  "transport": "provider_hook_transport",
  "sync_turn_enabled": true,
  "prefetch_enabled": true,
  "memory_tool_enabled": true,
  "inject_policy": "top_k_summary",
  "max_injected_chunks": 5
}
```

### hermes_mcp_connector

适配 Hermes 通过 MCP 访问外部记忆工具的场景。

工具：

```txt
rag_health
rag_ingest_message
rag_search
rag_get_chunk
```

### univa_mcp_connector

适配 UniVA 的 MCP 工具配置。建议只暴露稳定工具，不暴露 debug search。

```json
{
  "mcpServers": {
    "vecmem-rag": {
      "command": "python",
      "args": ["-m", "vecmem.interface_gateway.mcp_stdio_server"],
      "env": {
        "VECMEM_CONNECTOR_ID": "univa_mcp_connector"
      }
    }
  }
}
```

### openclaw_mcp_connector

适配 OpenClaw 或类似 Agent 工具调用系统。

重点：

- 工具描述要短。
- 返回结果要结构化。
- 超时要可控。
- 低置信度时默认不注入大段记忆。

### generic_mcp_connector

标准 MCP 客户端通用接入。作为第一优先实现目标之一。

### rest_sdk_connector

用于脚本、后端服务、测试系统、WebUI 调用。可作为调试和集成基准。

## 内外字段映射

统一内部 search 返回：

```json
{
  "ok": true,
  "query": "...",
  "results": [
    {
      "chunk_id": "...",
      "score": 0.82,
      "content": "...",
      "source": "daily_memory_md",
      "metadata": {}
    }
  ],
  "confidence": "high"
}
```

不同 connector 可裁剪字段：

- Hermes prefetch：可返回摘要和 chunk 引用。
- UniVA：可返回与视频任务相关的角色、场景、风格、历史项目块。
- OpenClaw：可返回简短文本和结构化 evidence。
- REST：可返回完整 debug 字段，但仅限 Console API 权限。

## 验收标准

- Generic MCP 与 REST 至少各实现一个最小 connector。
- Hermes / UniVA / OpenClaw connector 可以先注册为 `experimental` 或 `coming_soon`。
- 所有 connector 均通过统一 health 检查。
- connector 不能直接访问数据库，只能调用 RAG Gateway。
