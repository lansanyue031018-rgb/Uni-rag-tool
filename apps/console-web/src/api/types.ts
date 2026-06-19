export type ModuleStatus =
  | "stable"
  | "experimental"
  | "coming_soon"
  | "disabled";

export interface ModuleInfo {
  id: string;
  name: string;
  category: string;
  status: ModuleStatus;
  description: string;
  config_schema: Record<string, unknown>;
  capabilities: string[];
}

export interface RegistryHealth {
  status: string;
  registry: {
    count: number;
    categories: string[];
  };
  active_modules: Record<string, string>;
}

export interface ModulesResponse {
  ok: boolean;
  category: string | null;
  categories: string[];
  modules: ModuleInfo[];
  count: number;
  active_modules: Record<string, string>;
}

export interface RagHealth {
  status: string;
  pipeline: {
    steps: string[];
    retrieval: string[];
    reranker_id: string;
  };
  embedding: Record<string, unknown>;
  embedding_index?: {
    status: string;
    requires_reembedding: boolean;
    message?: string;
    current_model_id: string | null;
    current_model_dimensions: number[];
    models: Array<Record<string, unknown>>;
  };
  vector_store: {
    ok: boolean;
    vector_store_id: string;
    db_path: string;
    chunks: number;
    embeddings: number;
  };
  modules?: {
    embedding?: Record<string, unknown>;
    vectorstore?: Record<string, unknown>;
    retrieval?: Record<string, unknown>;
    rerank?: Record<string, unknown>;
  };
}

export interface RagEmbeddingRecord {
  embedding_id: string;
  model_id: string;
  dimension: number;
  status: string;
  created_at: string;
  updated_at: string;
  error_message: string | null;
}

export interface RagChunk {
  chunk_id: string;
  document_id: string;
  raw_message_id?: string | null;
  content_preview: string;
  content?: string;
  char_count: number;
  chunk_index: number;
  status: string;
  content_hash: string;
  metadata: Record<string, unknown>;
  embedding_count: number;
  embedded_count: number;
  stale_count: number;
  created_at: string;
  updated_at: string;
  edited_at: string | null;
  deleted_at: string | null;
  embeddings?: RagEmbeddingRecord[];
}

export interface RagChunksResponse {
  ok: boolean;
  chunks: RagChunk[];
  count: number;
}

export interface RagChunkResponse {
  ok: boolean;
  chunk?: RagChunk;
  code?: string;
  message?: string;
  embedding?: Record<string, unknown>;
}

export interface RagIngestResponse {
  ok: boolean;
  ingested: number;
  duplicate?: boolean;
  duplicate_count?: number;
  raw_message_id?: string;
  raw_message_ids?: string[];
  document_id?: string;
  chunk_id?: string;
  chunk_ids: string[];
  raw_md_path?: string;
  content_hash?: string;
  messages?: Record<string, unknown>[];
  embedding: {
    ok: boolean;
    error: string | null;
    records: Record<string, unknown>[];
  };
  code?: string;
  message?: string;
}

export interface RagSearchResult {
  chunk_id: string;
  document_id: string;
  content: string;
  score: number;
  retrieval_mode: string;
  reranker_id: string;
  rerank_score: number;
  embedding_id: string | null;
  dimension: number | null;
  model_id: string | null;
}

export interface RagSearchResponse {
  ok: boolean;
  query: string;
  caller?: string;
  mode: string;
  fallback_reason: string | null;
  top_k: number;
  reranker: {
    id: string;
    called: boolean;
  };
  results: RagSearchResult[];
  code?: string;
  message?: string;
}

export interface RetrievalLog {
  retrieval_id: string;
  query: string;
  mode: string;
  top_k: number;
  reranker_id: string;
  fallback_reason: string | null;
  caller: string;
  created_at: string;
}

export interface RetrievalLogsResponse {
  ok: boolean;
  logs: RetrievalLog[];
  count: number;
}
