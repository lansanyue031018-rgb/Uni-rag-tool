# 08-console-api-spec.md — RAG 控制台 API Spec

## 目标

为后台 WebUI 提供可观察、可调试、可治理能力。

## API

```txt
GET  /api/modules
GET  /api/rag/health
GET  /api/chunks
GET  /api/chunks/:id
PATCH /api/chunks/:id
POST /api/chunks/:id/re-embedding
POST /api/search/test
GET  /api/retrieval-logs
POST /api/eval/run
GET  /api/eval/runs/:id
```

## 纯检索测试

`POST /api/search/test` 仅供后台 WebUI 使用，不直接返回给 MCP 调用方。

请求：

```json
{
  "query": "白发女性雨夜街道追黑衣男",
  "top_k": 10,
  "retriever_id": "hybrid_search",
  "debug": true
}
```

返回：

```json
{
  "ok": true,
  "caller": "webui_debug",
  "results": [
    {
      "chunk_id": "...",
      "score": 0.83,
      "content_preview": "...",
      "source": "daily_memory_md"
    }
  ]
}
```

## 验收标准

- 可查看 chunk。
- 可编辑 chunk。
- 可手动 re-embedding。
- 可测试检索，不影响 MCP Agent。
