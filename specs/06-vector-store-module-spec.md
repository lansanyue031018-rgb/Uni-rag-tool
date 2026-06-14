# 06-vector-store-module-spec.md — Vector Store 模块 Spec

## 目标

把向量存储抽象成 adapter，长期支持多种向量数据库。

## 初期模块

- `sqlite_blob_vectorstore`：SQLite BLOB + Python cosine，最小可用。
- `sqlite_vec_vectorstore`：sqlite-vec。
- `pgvector_vectorstore`：PostgreSQL + pgvector。
- `coming_soon_qdrant`
- `coming_soon_milvus`

## 接口

```python
class VectorStore:
    id: str
    dimension: int
    def init(self): ...
    def upsert(self, chunk_id: str, embedding_id: str, vector: list[float], metadata: dict): ...
    def delete(self, vector_id: str): ...
    def search(self, vector: list[float], top_k: int, filters: dict | None = None): ...
    def health(self) -> dict: ...
```

## 迁移要求

- 不同 vector store 之间可重新生成索引。
- 不要求直接复制旧向量；优先使用 raw chunk 重新 embedding。
- 保存 `vector_store_id`、`dimension`、`model_id`。

## 验收标准

- 至少一个本地 vector store 可工作。
- coming_soon vector store 可在 UI 显示但不可启用。
- vector store health 能报告连接状态。
