# 01-architecture-spec.md — 总体架构 Spec

## 架构图文字版

```txt
Agent / Hermes / UniVA / OpenClaw / Custom Apps
  ↓
Interface Gateway
  ├─ Agent Connector Registry
  ├─ Transport Adapter Registry
  ├─ Capability Mapping
  ├─ Auth / RateLimit / Permission
  └─ Fallback Response Mapping
  ↓
RAG Gateway
  ├─ Module Registry
  ├─ Ingest Pipeline
  ├─ Chunk Pipeline
  ├─ Embedding Pipeline
  ├─ Vector Store Adapter
  ├─ Retrieval Strategy
  ├─ Evaluation Engine
  ├─ Health & Fallback
  ├─ Console API
  └─ Visualization Engine
```

## Module Registry

所有可切换模块均注册到 `ModuleRegistry`。

```python
class ModuleRegistry:
    def register(self, info: ModuleInfo, factory: Callable): ...
    def get(self, module_id: str): ...
    def list(self, category: str | None = None): ...
    def create(self, module_id: str, config: dict): ...
```

## 模块状态

- `stable`：可生产使用。
- `experimental`：可测试，但 UI 标注实验。
- `coming_soon`：占位模块，UI 显示敬请期待。
- `disabled`：配置禁用。

## 验收标准

- 后台 API 可列出所有模块。
- 切换到 coming_soon 模块不会崩溃。
- 当前激活模块状态可通过 health 返回。

## Interface Gateway

Interface Gateway 是 RAG Core 与外部 Agent 之间的协议适配层。它必须可模块化切换，不能把外部 Agent 的调用细节写入 RAG Core。

```txt
External Agent
  ↓
Agent Connector：Hermes / UniVA / OpenClaw / Generic MCP / REST
  ↓
Transport Adapter：stdio / streamable-http / sse / provider-hook / rest / websocket
  ↓
Capability Mapper：rag_search / rag_ingest / rag_health / rag_get_chunk
  ↓
RAG Gateway Core
```

## Interface 模块类别

- `agent_connector`：面向具体 Agent 或宿主框架的适配模块。
- `transport_adapter`：面向具体通信方式的适配模块。
- `capability_mapper`：把内部 RAG 能力映射成外部工具、函数或 API。
- `response_policy`：控制错误、低置信度、不可用时返回给 Agent 的消息。

## 接入层验收标准

- 同一个 `rag_search` 内部能力可被 Hermes、UniVA、OpenClaw 通过不同 adapter 调用。
- 切换 adapter 不需要改动 embedding、vector store、retrieval 模块。
- Console debug API 和 Agent-facing API 明确隔离。
- 未实现的 adapter 可在 WebUI 显示“敬请期待”。
