# 16-interface-adapter-spec.md — Interface Adapter 模块化 Spec

## 背景

用户希望同一个 RAG 系统可以接入 Hermes Agent、UniVA、OpenClaw、脚本、后台 WebUI，以及后续更多 Agent 框架。为避免外部协议污染 RAG Core，需要增加 Interface Adapter 层。

## 目标

- API 接口层也模块化。
- MCP 外壳也模块化。
- 支持多个 Agent 同时接入同一个 RAG Core。
- 不同 Agent 可使用不同工具名、不同响应格式、不同权限策略。
- 后台 WebUI 可以切换 active connector，未实现 connector 显示“敬请期待”。

## 核心接口

```python
class AgentConnector:
    id: str
    name: str
    target_agent: str
    transport_id: str
    status: str

    def list_tools(self) -> list[dict]: ...
    def map_request(self, external_request: dict) -> dict: ...
    def call_core(self, mapped_request: dict) -> dict: ...
    def map_response(self, core_response: dict) -> dict: ...
    def health(self) -> dict: ...
```

```python
class TransportAdapter:
    id: str
    transport_type: str

    def start(self): ...
    def stop(self): ...
    def send(self, response: dict): ...
    def receive(self) -> dict: ...
    def health(self) -> dict: ...
```

## Capability Mapper

内部能力统一命名：

```txt
core.health
core.ingest_message
core.search
core.get_chunk
core.reembed_chunk
core.list_modules
```

外部工具名允许根据 connector 改名：

```json
{
  "tool_mapping": {
    "rag_search": "core.search",
    "memory_search": "core.search",
    "vecmem_prefetch": "core.search"
  }
}
```

## 权限模型

每个 connector 必须配置权限：

```json
{
  "permissions": {
    "ingest": true,
    "search": true,
    "get_chunk": true,
    "reembed": false,
    "admin": false,
    "debug_search": false,
    "eval": false
  }
}
```

## 响应策略

不同 Agent 对失败响应的承受能力不同，所以响应策略也模块化：

```json
{
  "response_policy": {
    "on_unavailable": "return_message",
    "on_low_confidence": "return_empty_with_reason",
    "on_timeout": "fallback_keyword_search",
    "message_to_agent": "记忆系统暂时不可用，已跳过外部记忆召回。"
  }
}
```

## API

```txt
GET  /api/interface/connectors
GET  /api/interface/transports
PATCH /api/interface/active-connector
POST /api/interface/connectors/:id/test
GET  /api/interface/connectors/:id/health
```

## 验收标准

- WebUI 可列出 Hermes / UniVA / OpenClaw / Generic MCP / REST 等 connector。
- coming_soon connector 不可启用，只显示“敬请期待”。
- 同一 query 通过 REST 和 MCP 调用，内部检索结果一致。
- Agent-facing response 不包含 Console debug 字段。
