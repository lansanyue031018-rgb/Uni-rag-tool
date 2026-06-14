# 10-health-fallback-spec.md — 健康检查与降级 Spec

## 目标

当 RAG 服务不可用、召回结果低于阈值、embedding 或 vector store 异常时，系统不应崩溃，而应按配置降级。

## Health API

```txt
GET /api/rag/health
```

返回：

```json
{
  "ok": true,
  "modules": {
    "embedder": { "ok": true, "id": "openai_compatible_embedding" },
    "vector_store": { "ok": true, "id": "sqlite_vec_vectorstore" },
    "retriever": { "ok": true, "id": "hybrid_search" }
  },
  "pending_embedding_jobs": 0,
  "last_error": null
}
```

## 降级策略

配置：

```json
{
  "min_score_threshold": 0.42,
  "on_rag_unavailable": "return_message",
  "fallback_retriever": "keyword_search",
  "message_to_agent": "记忆系统暂时不可用，已跳过外部记忆召回。"
}
```

## MCP 行为

- RAG 正常：返回召回 chunks。
- RAG 不可用：返回 `ok=false` 与自定义 message。
- 低置信度：返回空结果或低置信度说明，取决于配置。

## 验收标准

- embedding 服务断开时不会导致 MCP 崩溃。
- vector store 异常时能 fallback。
- 低召回阈值能触发自定义消息。
