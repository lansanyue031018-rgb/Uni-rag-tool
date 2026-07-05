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

export type PipelineProfileId = "vector_rag" | "graph_rag";

export interface PipelineStageModule {
  module_id: string;
  name: string;
  status: ModuleStatus;
  implementation_path: string;
  description: string;
  capabilities: string[];
  compatible: boolean;
  disabled_reason: string | null;
  config_schema: Record<string, unknown>;
}

export interface PipelineStage {
  stage_id: string;
  name: string;
  order: number;
  description: string;
  selected_module_id: string;
  modules: PipelineStageModule[];
}

export interface PipelineProfile {
  profile_id: PipelineProfileId | string;
  name: string;
  description: string;
  active: boolean;
  surfaces: Record<string, Record<string, unknown>>;
  stages: PipelineStage[];
}

export interface PipelinesResponse {
  ok: boolean;
  active_profile_id: PipelineProfileId | string;
  profiles: PipelineProfile[];
}

export interface ActivePipelineResponse {
  ok: boolean;
  active_profile_id: PipelineProfileId | string;
  active_profile: PipelineProfile;
  persisted?: boolean;
  restart_required?: boolean;
}

export interface ActiveStageModuleResponse {
  ok: boolean;
  profile_id: PipelineProfileId | string;
  stage_id: string;
  module_id: string;
  active_profile: PipelineProfile;
  persisted?: boolean;
}

export interface PipelineStageContract {
  profile_id: string;
  stage_id: string;
  input_kind: string;
  output_kind: string;
  selected_module_id: string;
  implementation_path: string;
}

export interface PipelineSurfacesResponse {
  ok: boolean;
  active_profile_id: PipelineProfileId | string;
  surfaces: Record<string, Record<string, unknown>>;
  contracts: PipelineStageContract[];
}

export interface PipelineExecutionResponse<T> {
  ok: boolean;
  profile_id: PipelineProfileId | string;
  stage_id: string;
  module_id: string;
  implementation_path: string;
  output_kind: string;
  data: T;
  code?: string;
  message?: string;
}

export interface RuntimeConfigField {
  name: string;
  label: string;
  module_ids: string[];
  type: "string" | "password" | "number" | "path" | string;
  value: string;
  has_value: boolean;
  source: "runtime_env" | "process_env" | "default" | string;
  sensitive?: boolean;
  restart_required?: boolean;
  reindex_required?: boolean;
}

export interface RuntimeConfigResponse {
  ok: boolean;
  runtime_config_path: string | null;
  writable: boolean;
  user_data_dir: string | null;
  data_dir: string | null;
  log_dir: string | null;
  fields: RuntimeConfigField[];
  restart_required?: boolean;
  message?: string;
}

export type ConnectorStatus = ModuleStatus;
export type CapabilitySurface = "agent" | "webui_admin";

export interface InterfaceConnector {
  id: string;
  name: string;
  target_agent: string;
  transport_id: string;
  status: ConnectorStatus;
  description: string;
  exposed_tools: string[];
  exposed_capability_ids: string[];
  permissions: Record<string, boolean>;
  config_hint: string[];
  response_policy: Record<string, string>;
}

export interface HttpMcpExposure {
  enabled: boolean;
  endpoint_url: string;
  local_only_safe: boolean;
  host: string;
  port: number;
  host_is_loopback: boolean;
  host_is_wildcard: boolean;
  host_is_lan_like: boolean;
  unauthenticated_warning: string;
  tools: string[];
}

export interface InterfaceConnectorsResponse {
  ok: boolean;
  active_connector: string;
  connectors: InterfaceConnector[];
  count: number;
  agent_exposed_tools: string[];
  admin_only_capabilities: string[];
  http_mcp: HttpMcpExposure;
}

export interface InterfaceCapability {
  id: string;
  name: string;
  core_capability: string;
  surface: CapabilitySurface;
  exposed_to_agent: boolean;
  mcp_tool: string | null;
  rest_endpoint: string | null;
  description: string;
}

export interface InterfaceCapabilitiesResponse {
  ok: boolean;
  capabilities: InterfaceCapability[];
  count: number;
  agent_exposed: string[];
  webui_admin_only: string[];
  mcp_tools: string[];
}

export interface VisualizationChunkItem {
  chunk_id: string;
  document_id: string;
  raw_message_id: string | null;
  content_preview: string;
  char_count: number;
  chunk_index: number;
  status: string;
  chunker_id: string | null;
  chunk_size: number | null;
  chunk_overlap: number | null;
  start_char: number | null;
  end_char: number | null;
  created_at: string;
  updated_at: string;
  edited_at: string | null;
  deleted_at: string | null;
  document: {
    document_id: string;
    source: string | null;
    doc_type: string | null;
    md_path: string | null;
    deleted_at: string | null;
  };
  raw_message: {
    raw_message_id: string | null;
    source: string | null;
    role: string | null;
    raw_md_path: string | null;
  };
  embedding_status: {
    embedding_count: number;
    embedded_count: number;
    stale_count: number;
    deleted: boolean;
    needs_embedding: boolean;
  };
  embeddings: Array<{
    embedding_id: string;
    model_id: string;
    dimension: number;
    status: string;
  }>;
  lineage: string[];
}

export interface VisualizationChunksResponse {
  ok: boolean;
  type: "list";
  view_id: "list_chunk_view";
  items: VisualizationChunkItem[];
  count: number;
  limit?: number;
  offset?: number;
  has_more?: boolean;
  message: string;
}

export interface VisualizationGraphNode {
  id: string;
  type: "raw_message" | "document" | "chunk" | "embedding" | string;
  label: string;
  data: Record<string, unknown>;
}

export interface VisualizationGraphEdge {
  id: string;
  source: string;
  target: string;
  type: string;
}

export interface VisualizationGraphResponse {
  ok: boolean;
  type: "graph";
  view_id: "graph_knowledge_view";
  status: string;
  nodes: VisualizationGraphNode[];
  edges: VisualizationGraphEdge[];
  count: {
    nodes: number;
    edges: number;
    chunks: number;
  };
  limit?: number;
  offset?: number;
  has_more?: boolean;
  message: string;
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
  pending_embedding_jobs?: number;
  pending_reembedding_count?: number;
  latest_reindex_job?: ReindexJob | null;
  vector_store: {
    ok: boolean;
    vector_store_id: string;
    db_path: string;
    chunks: number;
    embeddings: number;
  };
  modules?: {
    embedding?: Record<string, unknown>;
    chunking?: Record<string, unknown>;
    vectorstore?: Record<string, unknown>;
    retrieval?: Record<string, unknown>;
    rerank?: Record<string, unknown>;
  };
}

export type ReindexScope = "model_mismatch" | "stale" | "all";
export type RetrieverId =
  | "semantic_search"
  | "fallback_keyword_only"
  | "hybrid_search"
  | "graph_vector_retriever";
export type ChunkStatusFilter =
  | "active"
  | "all"
  | "embedded"
  | "needs_embedding"
  | "stale"
  | "deleted";

export interface ReindexJob {
  job_id: string;
  scope: ReindexScope;
  status: string;
  target_model_id: string | null;
  total_chunks: number;
  processed_chunks: number;
  succeeded_chunks: number;
  failed_chunks: number;
  error_message: string | null;
  created_at: string;
  started_at: string | null;
  updated_at: string;
  finished_at: string | null;
}

export interface ReindexEmbeddingResponse {
  ok: boolean;
  job?: ReindexJob | null;
  processed_chunk_ids?: string[];
  failed_chunks?: Array<{ chunk_id: string; message: string }>;
  code?: string;
  message?: string;
}

export interface ReindexJobsResponse {
  ok: boolean;
  jobs: ReindexJob[];
  count: number;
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
  chunker_id?: string | null;
  chunk_size?: number | null;
  chunk_overlap?: number | null;
  start_char?: number | null;
  end_char?: number | null;
  metadata: Record<string, unknown>;
  embedding_count: number;
  embedded_count: number;
  stale_count: number;
  created_at: string;
  updated_at: string;
  edited_at: string | null;
  deleted_at: string | null;
  embeddings?: RagEmbeddingRecord[];
  hard_deleted?: boolean;
  deleted_embedding_count?: number;
}

export interface RagChunksResponse {
  ok: boolean;
  chunks: RagChunk[];
  count: number;
  limit?: number;
  offset?: number;
  status?: ChunkStatusFilter;
  has_more?: boolean;
}

export interface RagChunkResponse {
  ok: boolean;
  chunk?: RagChunk;
  code?: string;
  message?: string;
  embedding?: Record<string, unknown>;
  hard_deleted?: boolean;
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
  chunking?: {
    chunker_id: string;
    chunk_size: number;
    overlap: number;
    chunk_count: number;
  };
  chunks?: Array<Record<string, unknown>>;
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
  semantic_score?: number;
  keyword_score?: number;
  keyword_raw_score?: number;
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
  retriever_id: RetrieverId;
  fallback_reason: string | null;
  top_k: number;
  reranker: {
    id: string;
    called: boolean;
  };
  results: RagSearchResult[];
  debug?: Record<string, unknown>;
  code?: string;
  message?: string;
}

export interface RetrievalLog {
  retrieval_id: string;
  query: string;
  mode: string;
  retriever_id: RetrieverId | string;
  top_k: number;
  reranker_id: string;
  fallback_reason: string | null;
  caller: string;
  debug: Record<string, unknown>;
  created_at: string;
}

export interface RetrievalLogsResponse {
  ok: boolean;
  logs: RetrievalLog[];
  count: number;
}

export interface AuditLog {
  audit_id: string;
  action: string;
  target_type: string;
  target_id: string | null;
  surface: string;
  status: string;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface AuditLogsResponse {
  ok: boolean;
  logs: AuditLog[];
  count: number;
}

export interface EvalQuery {
  eval_query_id: string;
  query: string;
  expected_chunk_ids: string[];
  tags: string[];
  created_at: string;
  updated_at: string;
}

export interface EvalRun {
  eval_run_id: string;
  eval_query_id: string;
  top_k: number;
  retrieved_chunk_ids: string[];
  recall_at_k: number;
  mrr: number;
  ndcg: number;
  vector_store: string;
  embedding_model: string | null;
  retriever: string;
  created_at: string;
}

export interface EvalSeedResponse {
  ok: boolean;
  eval_query?: EvalQuery;
  code?: string;
  message?: string;
}

export interface EvalQueriesResponse {
  ok: boolean;
  queries: EvalQuery[];
  count: number;
}

export interface EvalRunResponse {
  ok: boolean;
  eval_query?: EvalQuery;
  run?: EvalRun;
  search?: RagSearchResponse;
  code?: string;
  message?: string;
}

export interface EvalRunsResponse {
  ok: boolean;
  runs: EvalRun[];
  count: number;
}

export interface GraphRagHealth {
  status: string;
  modules: Record<string, Record<string, unknown>>;
  store: {
    ok: boolean;
    store_id: string;
    db_path: string;
    counts: {
      nodes: number;
      edges: number;
      node_embeddings: number;
      edge_embeddings: number;
      stale_node_embeddings?: number;
      stale_edge_embeddings?: number;
      import_jobs: number;
      embedding_jobs?: number;
      pending_embedding_jobs?: number;
    };
    latest_embedding_job?: GraphEmbeddingJob | null;
  };
  embedding?: Record<string, unknown>;
  message: string;
}

export interface GraphEmbeddingRecord {
  embedding_id: string;
  model_id: string;
  dimension: number;
  status: string;
  created_at: string;
  updated_at: string;
  node_id?: string;
  edge_id?: string;
}

export interface GraphEmbeddingStatus {
  status: "missing" | "missing_current_model" | "stale" | "embedded" | string;
  embedding_count: number;
  embedded_count: number;
  stale_count: number;
  model_ids: string[];
  current_model_id: string | null;
  current_model_embedded: boolean;
  missing_current_model: boolean;
  latest_embedding_updated_at: string | null;
}

export interface GraphNode {
  node_id: string;
  name: string;
  type: string;
  properties: Record<string, unknown>;
  source: string | null;
  created_at: string;
  updated_at: string;
  embeddings?: GraphEmbeddingRecord[];
  embedding_status?: GraphEmbeddingStatus;
}

export interface GraphEdge {
  edge_id: string;
  source_node_id: string;
  target_node_id: string;
  relation_type: string;
  evidence: string | null;
  confidence: number | null;
  properties: Record<string, unknown>;
  source: string | null;
  created_at: string;
  updated_at: string;
  embeddings?: GraphEmbeddingRecord[];
  embedding_status?: GraphEmbeddingStatus;
}

export interface GraphNodesResponse {
  ok: boolean;
  nodes: GraphNode[];
  count: number;
  limit: number;
  offset: number;
  has_more: boolean;
}

export interface GraphEdgesResponse {
  ok: boolean;
  edges: GraphEdge[];
  count: number;
  limit: number;
  offset: number;
  has_more: boolean;
}

export interface GraphNodeResponse {
  ok: boolean;
  node: GraphNode;
}

export interface GraphNodeUpdatePayload {
  name?: string;
  type?: string;
  properties?: Record<string, unknown>;
}

export interface GraphNodeDeleteResponse {
  ok: boolean;
  deleted_node_id: string;
  deleted_node: GraphNode;
  deleted_edge_count: number;
  message?: string;
}

export interface GraphEdgeResponse {
  ok: boolean;
  edge: GraphEdge;
  source_node: GraphNode | null;
  target_node: GraphNode | null;
  embeddings: GraphEmbeddingRecord[];
}

export interface GraphEdgeUpdatePayload {
  source_node_id?: string;
  target_node_id?: string;
  relation_type?: string;
  evidence?: string | null;
  confidence?: number | null;
  properties?: Record<string, unknown>;
}

export interface GraphEdgeUpdateResponse {
  ok: boolean;
  edge: GraphEdge;
}

export interface GraphEdgeDeleteResponse {
  ok: boolean;
  deleted_edge_id: string;
  deleted_edge: GraphEdge;
  message?: string;
}

export interface GraphNodeNeighborsResponse {
  ok: boolean;
  center: GraphNode;
  incoming_edges: GraphEdge[];
  outgoing_edges: GraphEdge[];
  neighbor_nodes: GraphNode[];
  count: {
    incoming_edges: number;
    outgoing_edges: number;
    neighbor_nodes: number;
  };
  limit: number;
  offset: number;
  has_more: boolean;
}

export interface GraphSearchHit {
  hit_type: "node" | "edge";
  score: number;
  node_id?: string;
  edge_id?: string;
  node?: GraphNode;
  edge?: GraphEdge;
  embedding_id: string;
  model_id: string;
  dimension: number;
}

export interface GraphSearchResponse {
  ok: boolean;
  query: string;
  mode: string;
  retriever_id: "graph_vector_retriever" | string;
  top_k: number;
  embedding_model?: string;
  hits: GraphSearchHit[];
  nodes: GraphNode[];
  edges: GraphEdge[];
  subgraph: {
    nodes: GraphNode[];
    edges: GraphEdge[];
    count: {
      nodes: number;
      edges: number;
    };
  };
  debug?: Record<string, unknown>;
  code?: string;
  message?: string;
}

export interface GraphEmbeddingReindexResponse {
  ok: boolean;
  queued?: boolean;
  job?: GraphEmbeddingJob | null;
  scope?: string;
  model_id?: string;
  processed?: {
    nodes: number;
    edges: number;
  };
  records?: {
    nodes: Array<Record<string, unknown>>;
    edges: Array<Record<string, unknown>>;
  };
  failures?: Array<{
    target_type: string;
    target_id: string;
    message: string;
  }>;
  code?: string;
  message?: string;
}

export interface GraphEmbeddingJob {
  job_id: string;
  scope: ReindexScope | string;
  status: "pending" | "running" | "completed" | "partial_failed" | "failed" | string;
  target_model_id: string | null;
  total_nodes: number;
  total_edges: number;
  processed_nodes: number;
  processed_edges: number;
  succeeded_nodes: number;
  succeeded_edges: number;
  failed_nodes: number;
  failed_edges: number;
  error_message: string | null;
  created_at: string;
  started_at: string | null;
  updated_at: string;
  finished_at: string | null;
}

export interface GraphEmbeddingJobsResponse {
  ok: boolean;
  jobs: GraphEmbeddingJob[];
  count: number;
}

export interface StructuredGraphImportPayload {
  source?: string;
  nodes: Array<{
    node_id?: string;
    name: string;
    type?: string;
    properties?: Record<string, unknown>;
  }>;
  edges: Array<{
    edge_id?: string;
    source_node_id: string;
    target_node_id: string;
    relation_type: string;
    evidence?: string;
    confidence?: number;
    properties?: Record<string, unknown>;
  }>;
}

export interface StructuredGraphImportResponse {
  ok: boolean;
  job?: {
    job_id: string;
    source: string | null;
    status: string;
    node_count: number;
    edge_count: number;
    error_message: string | null;
    created_at: string;
    finished_at: string | null;
  };
  imported?: {
    nodes: GraphNode[];
    edges: GraphEdge[];
  };
  code?: string;
  message?: string;
}

export interface CsvGraphImportPayload {
  source?: string;
  nodes_csv: string;
  edges_csv: string;
}

export interface CsvGraphImportError {
  line: number;
  field: string;
  message: string;
}

export interface CsvGraphImportResponse extends StructuredGraphImportResponse {
  partial?: boolean;
  report?: {
    nodes: {
      inserted: number;
      updated: number;
      total: number;
    };
    edges: {
      inserted: number;
      updated: number;
      total: number;
    };
  };
  errors?: CsvGraphImportError[];
}

export interface WordbookGraphImportPayload {
  source?: string;
  payload: Record<string, unknown>;
}

export interface WordbookGraphImportResponse extends StructuredGraphImportResponse {
  parser_id?: string;
  report?: {
    nodes: {
      total: number;
      types: string[];
    };
    edges: {
      total: number;
      types: string[];
    };
  };
}
