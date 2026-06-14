# 13-module-registry-webui-spec.md — 模块注册与 WebUI 切换 Spec

## 目标

后台 WebUI 能显示所有模块，并允许切换已实现模块。

## API

```txt
GET /api/modules
GET /api/modules/:category
PATCH /api/settings/active-modules
GET  /api/interface/connectors
PATCH /api/interface/active-connector
```

## 模块元信息

```json
{
  "id": "hybrid_search",
  "name": "混合检索",
  "category": "retrieval",
  "status": "stable",
  "description": "向量语义 + FTS5 关键词混合检索",
  "config_schema": {},
  "capabilities": ["semantic", "keyword", "bm25"]
}
```

## UI 规则

- stable：可选择。
- experimental：可选择，但显示实验标签。
- coming_soon：不可选择，显示“敬请期待”。
- disabled：隐藏或灰色显示。

## 验收标准

- WebUI 可列出模块。
- 切换模块后立即写入 settings。
- coming_soon 模块不会被激活。

## 新增模块分类

- `agent_connector`：Hermes / UniVA / OpenClaw / Generic MCP / REST。
- `transport_adapter`：stdio / http / sse / provider-hook / websocket。
- `response_policy`：不可用、低置信度、超时等情况下返回给 Agent 的策略。

## WebUI 接入层配置页

WebUI 需要单独提供“Agent 接入”配置页：

```txt
当前接入模块：univa_mcp_connector
传输方式：mcp_stdio_transport
允许工具：rag_health, rag_search, rag_ingest_message
管理员工具：关闭
低置信度策略：不注入，仅返回说明
不可用消息：记忆系统暂时不可用，已跳过外部记忆召回。
```

## 验收标准补充

- WebUI 可显示当前 active connector。
- WebUI 可测试 connector health。
- WebUI 可看到 connector 调用日志，但不泄露给 Agent。
