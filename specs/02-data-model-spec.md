# 02-data-model-spec.md — 数据库模型 Spec

## 必须表

### raw_messages

保存每次收到的原始对话。

```sql
CREATE TABLE raw_messages (
  id TEXT PRIMARY KEY,
  session_id TEXT,
  conversation_id TEXT,
  role TEXT NOT NULL,
  source TEXT NOT NULL,
  raw_text TEXT NOT NULL,
  raw_md_path TEXT NOT NULL,
  content_hash TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  deleted_at TEXT
);
```

### documents

把每日 MD、上传文档、手动知识都视为 document。

```sql
CREATE TABLE documents (
  id TEXT PRIMARY KEY,
  doc_type TEXT NOT NULL,
  title TEXT,
  source_uri TEXT,
  md_path TEXT,
  metadata_json TEXT,
  content_hash TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  deleted_at TEXT
);
```

### chunks

```sql
CREATE TABLE chunks (
  id TEXT PRIMARY KEY,
  document_id TEXT NOT NULL,
  raw_message_id TEXT,
  chunk_index INTEGER NOT NULL,
  title TEXT,
  content TEXT NOT NULL,
  content_hash TEXT NOT NULL,
  token_count INTEGER,
  char_count INTEGER,
  chunk_type TEXT NOT NULL,
  status TEXT NOT NULL,
  metadata_json TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  edited_at TEXT,
  deleted_at TEXT
);
```

### embeddings

```sql
CREATE TABLE embeddings (
  id TEXT PRIMARY KEY,
  chunk_id TEXT NOT NULL,
  provider TEXT NOT NULL,
  model TEXT NOT NULL,
  dimension INTEGER NOT NULL,
  vector_store TEXT NOT NULL,
  vector_id TEXT,
  vector_blob BLOB,
  content_hash TEXT NOT NULL,
  embedding_hash TEXT NOT NULL,
  status TEXT NOT NULL,
  error_message TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
```

### embedding_jobs

```sql
CREATE TABLE embedding_jobs (
  id TEXT PRIMARY KEY,
  chunk_id TEXT NOT NULL,
  job_type TEXT NOT NULL,
  status TEXT NOT NULL,
  reason TEXT,
  scheduled_at TEXT NOT NULL,
  started_at TEXT,
  finished_at TEXT,
  retry_count INTEGER DEFAULT 0,
  error_message TEXT
);
```

### retrieval_logs

```sql
CREATE TABLE retrieval_logs (
  id TEXT PRIMARY KEY,
  query TEXT NOT NULL,
  query_hash TEXT NOT NULL,
  mode TEXT NOT NULL,
  top_k INTEGER NOT NULL,
  filters_json TEXT,
  result_json TEXT NOT NULL,
  latency_ms INTEGER,
  vector_store TEXT,
  embedding_model TEXT,
  caller TEXT NOT NULL,
  created_at TEXT NOT NULL
);
```

## 验收标准

- 空库可完成 migration。
- raw message、chunk、embedding 可以独立查询。
- chunk 编辑不会丢失原始 raw message。
