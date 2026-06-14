# 07-retrieval-module-spec.md — Retrieval 模块 Spec

## 目标

检索策略可切换，允许用户按数据库情况选择。

## 检索模块

- `semantic_search`：纯向量语义检索。
- `keyword_search`：FTS5 / 关键词检索。
- `hybrid_search`：向量语义 + FTS5 BM25 混合检索。
- `coming_soon_rerank_search`：reranker 占位。
- `fallback_keyword_only`：语义不可用时降级。

## 接口

```python
class Retriever:
    id: str
    def search(self, query: str, top_k: int, filters: dict | None = None, caller: str = "mcp_agent") -> SearchResult: ...
    def health(self) -> dict: ...
```

## 混合检索评分

```txt
score = alpha * vector_score + beta * keyword_score + gamma * recency_score
```

配置：

```json
{
  "alpha": 0.65,
  "beta": 0.30,
  "gamma": 0.05,
  "top_k": 8
}
```

## 降级策略

- embedding provider 不可用：回退 keyword_search。
- vector store 不可用：回退 keyword_search。
- 召回最高分低于阈值：返回低置信度提示，可选不注入 Agent。

## 验收标准

- 后台可切换检索策略。
- 每次检索记录 retrieval_logs。
- 调试检索与 MCP 检索 caller 分离。
