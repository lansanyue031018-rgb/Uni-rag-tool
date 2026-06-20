-- UniRAG SQLite baseline schema.
-- Migrations are intentionally idempotent so existing local databases can be
-- upgraded without data loss.

CREATE TABLE IF NOT EXISTS raw_messages (
    id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT,
    content_hash TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    raw_md_path TEXT
);

CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT,
    raw_message_id TEXT,
    doc_type TEXT NOT NULL DEFAULT 'demo',
    title TEXT,
    source_uri TEXT,
    md_path TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    content_hash TEXT,
    deleted_at TEXT
);

CREATE TABLE IF NOT EXISTS chunks (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    content TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    metadata_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT,
    raw_message_id TEXT,
    char_count INTEGER,
    status TEXT NOT NULL DEFAULT 'embedded',
    edited_at TEXT,
    deleted_at TEXT,
    content_hash TEXT,
    chunker_id TEXT,
    chunk_size INTEGER,
    chunk_overlap INTEGER,
    start_char INTEGER,
    end_char INTEGER
);

CREATE TABLE IF NOT EXISTS embeddings (
    id TEXT PRIMARY KEY,
    chunk_id TEXT NOT NULL,
    model_id TEXT NOT NULL,
    dimension INTEGER NOT NULL,
    vector BLOB NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT,
    status TEXT NOT NULL DEFAULT 'embedded',
    error_message TEXT,
    UNIQUE(chunk_id, model_id)
);

CREATE TABLE IF NOT EXISTS retrieval_logs (
    id TEXT PRIMARY KEY,
    query TEXT NOT NULL,
    mode TEXT NOT NULL,
    retriever_id TEXT,
    top_k INTEGER NOT NULL,
    reranker_id TEXT NOT NULL,
    fallback_reason TEXT,
    caller TEXT NOT NULL DEFAULT 'mcp_agent',
    debug_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS eval_queries (
    id TEXT PRIMARY KEY,
    query TEXT NOT NULL,
    expected_chunk_ids_json TEXT NOT NULL,
    tags_json TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS eval_runs (
    id TEXT PRIMARY KEY,
    eval_query_id TEXT NOT NULL,
    top_k INTEGER NOT NULL,
    retrieved_chunk_ids_json TEXT NOT NULL,
    recall_at_k REAL,
    mrr REAL,
    ndcg REAL,
    vector_store TEXT,
    embedding_model TEXT,
    retriever TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS embedding_jobs (
    id TEXT PRIMARY KEY,
    scope TEXT NOT NULL,
    status TEXT NOT NULL,
    target_model_id TEXT,
    total_chunks INTEGER NOT NULL DEFAULT 0,
    processed_chunks INTEGER NOT NULL DEFAULT 0,
    succeeded_chunks INTEGER NOT NULL DEFAULT 0,
    failed_chunks INTEGER NOT NULL DEFAULT 0,
    error_message TEXT,
    created_at TEXT NOT NULL,
    started_at TEXT,
    updated_at TEXT NOT NULL,
    finished_at TEXT
);
