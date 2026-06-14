# 14-reindex-migration-spec.md — 重嵌入与迁移 Spec

## 触发条件

- embedding model 变化。
- embedding dimension 变化。
- vector store 变化。
- chunk 批量编辑。
- 用户手动点击“重建向量库”。

## 配置

```json
{
  "auto_reembed_on_model_change": false,
  "auto_reindex_on_vectorstore_change": false,
  "batch_size": 64,
  "max_retry": 3
}
```

## 状态流

```txt
active chunk
  ↓ model changed
embedding status = stale
  ↓ create jobs
embedding_jobs = pending
  ↓ worker
embedding status = ready
vector_index status = ready
```

## API

```txt
POST /api/reindex/all
POST /api/reindex/document/:document_id
POST /api/reindex/chunk/:chunk_id
GET  /api/reindex/jobs
```

## 验收标准

- 维度变化时 UI 有明确提醒。
- 用户可选择手动或自动重建。
- 重建失败可重试。
