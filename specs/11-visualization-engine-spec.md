# 11-visualization-engine-spec.md — 可视化引擎 Spec

## 目标

根据不同 RAG 数据结构选择可视化方式。

## 模块

- `list_chunk_view`：普通 RAG，列表展示 chunk。
- `timeline_memory_view`：按时间展示 daily memory。
- `graph_knowledge_view`：知识图谱节点与边，敬请期待。
- `embedding_space_view`：向量降维可视化，敬请期待。

## 接口

```python
class VisualizationEngine:
    id: str
    def build_view(self, query: dict) -> dict: ...
```

## list_chunk_view 返回

```json
{
  "type": "list",
  "items": [
    {
      "chunk_id": "...",
      "title": "...",
      "content_preview": "...",
      "status": "embedded",
      "score": 0.82
    }
  ]
}
```

## graph_knowledge_view 返回

```json
{
  "type": "graph",
  "nodes": [],
  "edges": [],
  "message": "该模块敬请期待"
}
```

## 验收标准

- 普通 chunk 可以列表展示。
- coming_soon 可视化模块不会报错。
