import type {
  AuditLogsResponse,
  ChunkStatusFilter,
  CsvGraphImportPayload,
  CsvGraphImportResponse,
  EvalQueriesResponse,
  EvalRunResponse,
  EvalRunsResponse,
  GraphEdgesResponse,
  GraphEdgeResponse,
  GraphEdgeDeleteResponse,
  GraphEdgeUpdatePayload,
  GraphEdgeUpdateResponse,
  GraphEmbeddingJobsResponse,
  GraphEmbeddingReindexResponse,
  GraphNodeNeighborsResponse,
  GraphNodeDeleteResponse,
  GraphNodeResponse,
  GraphNodeUpdatePayload,
  GraphNodesResponse,
  GraphRagHealth,
  GraphSearchResponse,
  EvalSeedResponse,
  StructuredGraphImportPayload,
  StructuredGraphImportResponse,
  ActiveStageModuleResponse,
  InterfaceCapabilitiesResponse,
  InterfaceConnectorsResponse,
  ModulesResponse,
  ActivePipelineResponse,
  PipelinesResponse,
  PipelineExecutionResponse,
  PipelineSurfacesResponse,
  RagChunkResponse,
  RagChunksResponse,
  RagHealth,
  RagIngestResponse,
  RagSearchResponse,
  ReindexEmbeddingResponse,
  ReindexJobsResponse,
  ReindexScope,
  RegistryHealth,
  RetrievalLogsResponse,
  RetrieverId,
  RuntimeConfigResponse,
  VisualizationChunksResponse,
  VisualizationGraphResponse,
  WordbookGraphImportPayload,
  WordbookGraphImportResponse,
} from "./types";

function endpoint(baseUrl: string, path: string): string {
  return `${baseUrl}${path}`;
}

async function requestJson<T>(url: string): Promise<T> {
  const response = await fetch(url, {
    headers: { Accept: "application/json" },
  });
  if (!response.ok) {
    throw new Error(`Console API request failed (${response.status})`);
  }
  return (await response.json()) as T;
}

async function sendJson<T>(
  url: string,
  method: "POST" | "PATCH" | "DELETE",
  body?: unknown,
): Promise<T> {
  const response = await fetch(url, {
    method,
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    throw new Error(`Console API request failed (${response.status})`);
  }
  return (await response.json()) as T;
}

function unwrapPipelineData<T>(response: PipelineExecutionResponse<T>): T {
  return response.data;
}

export function fetchConsoleHealth(baseUrl: string): Promise<RegistryHealth> {
  return requestJson<RegistryHealth>(endpoint(baseUrl, "/health"));
}

export function fetchModules(baseUrl: string): Promise<ModulesResponse> {
  return requestJson<ModulesResponse>(endpoint(baseUrl, "/api/modules"));
}

export function fetchPipelines(baseUrl: string): Promise<PipelinesResponse> {
  return requestJson<PipelinesResponse>(endpoint(baseUrl, "/api/pipelines"));
}

export function fetchActivePipeline(
  baseUrl: string,
): Promise<ActivePipelineResponse> {
  return requestJson<ActivePipelineResponse>(
    endpoint(baseUrl, "/api/pipelines/active"),
  );
}

export function fetchPipelineSurfaces(
  baseUrl: string,
): Promise<PipelineSurfacesResponse> {
  return requestJson<PipelineSurfacesResponse>(
    endpoint(baseUrl, "/api/pipeline/surfaces"),
  );
}

export function updateActivePipeline(
  baseUrl: string,
  profileId: string,
): Promise<ActivePipelineResponse> {
  return sendJson<ActivePipelineResponse>(
    endpoint(baseUrl, "/api/pipelines/active"),
    "PATCH",
    { profile_id: profileId },
  );
}

export function updateActiveStageModule(
  baseUrl: string,
  stageId: string,
  moduleId: string,
): Promise<ActiveStageModuleResponse> {
  return sendJson<ActiveStageModuleResponse>(
    endpoint(baseUrl, `/api/pipelines/active/stages/${stageId}`),
    "PATCH",
    { module_id: moduleId },
  );
}

export function fetchRuntimeConfig(
  baseUrl: string,
): Promise<RuntimeConfigResponse> {
  return requestJson<RuntimeConfigResponse>(
    endpoint(baseUrl, "/api/runtime/config"),
  );
}

export function updateRuntimeConfig(
  baseUrl: string,
  values: Record<string, string>,
): Promise<RuntimeConfigResponse> {
  return sendJson<RuntimeConfigResponse>(
    endpoint(baseUrl, "/api/runtime/config"),
    "PATCH",
    { values },
  );
}

export function fetchInterfaceConnectors(
  baseUrl: string,
): Promise<InterfaceConnectorsResponse> {
  return requestJson<InterfaceConnectorsResponse>(
    endpoint(baseUrl, "/api/interface/connectors"),
  );
}

export function fetchInterfaceCapabilities(
  baseUrl: string,
): Promise<InterfaceCapabilitiesResponse> {
  return requestJson<InterfaceCapabilitiesResponse>(
    endpoint(baseUrl, "/api/interface/capabilities"),
  );
}

export function fetchVisualizationChunks(
  baseUrl: string,
  limit = 20,
  offset = 0,
): Promise<VisualizationChunksResponse> {
  return requestJson<PipelineExecutionResponse<VisualizationChunksResponse>>(
    endpoint(baseUrl, `/api/pipeline/memory?view=chunks&limit=${limit}&offset=${offset}`),
  ).then(unwrapPipelineData);
}

export function fetchVisualizationGraph(
  baseUrl: string,
  limit = 20,
  offset = 0,
): Promise<VisualizationGraphResponse> {
  return requestJson<PipelineExecutionResponse<VisualizationGraphResponse>>(
    endpoint(baseUrl, `/api/pipeline/memory?view=graph&limit=${limit}&offset=${offset}`),
  ).then(unwrapPipelineData);
}

export function fetchRagHealth(baseUrl: string): Promise<RagHealth> {
  return requestJson<RagHealth>(endpoint(baseUrl, "/api/rag/health"));
}

export function ingestMessage(
  baseUrl: string,
  text: string,
): Promise<RagIngestResponse> {
  return sendJson<PipelineExecutionResponse<RagIngestResponse>>(
    endpoint(baseUrl, "/api/pipeline/ingest"),
    "POST",
    {
      import_type: "message",
      content: text,
      source: "console-web",
      role: "user",
      metadata: { surface: "rag_admin_panel" },
    },
  ).then(unwrapPipelineData);
}

export function ingestDemoText(
  baseUrl: string,
  text: string,
): Promise<RagIngestResponse> {
  return ingestMessage(baseUrl, text);
}

export function searchRag(
  baseUrl: string,
  query: string,
  topK: number,
  retrieverId: RetrieverId = "semantic_search",
  debug = true,
): Promise<RagSearchResponse> {
  return sendJson<PipelineExecutionResponse<RagSearchResponse>>(endpoint(baseUrl, "/api/pipeline/search"), "POST", {
    query,
    top_k: topK,
    retriever_id: retrieverId,
    debug,
  }).then(unwrapPipelineData);
}

export function searchGraphRag(
  baseUrl: string,
  query: string,
  topK: number,
  debug = true,
): Promise<GraphSearchResponse> {
  return sendJson<PipelineExecutionResponse<GraphSearchResponse>>(endpoint(baseUrl, "/api/pipeline/search"), "POST", {
    query,
    top_k: topK,
    retriever_id: "graph_vector_retriever",
    debug,
  }).then(unwrapPipelineData);
}

export function fetchRetrievalLogs(
  baseUrl: string,
  limit = 20,
): Promise<RetrievalLogsResponse> {
  return requestJson<RetrievalLogsResponse>(
    endpoint(baseUrl, `/api/retrieval-logs?limit=${limit}`),
  );
}

export function fetchAuditLogs(
  baseUrl: string,
  limit = 30,
): Promise<AuditLogsResponse> {
  return requestJson<AuditLogsResponse>(
    endpoint(baseUrl, `/api/audit/logs?limit=${limit}`),
  );
}

export function fetchChunks(
  baseUrl: string,
  limit = 50,
  offset = 0,
  status: ChunkStatusFilter = "active",
): Promise<RagChunksResponse> {
  return requestJson<PipelineExecutionResponse<RagChunksResponse>>(
    endpoint(baseUrl, `/api/pipeline/manage?resource=chunks&limit=${limit}&offset=${offset}&status=${status}`),
  ).then(unwrapPipelineData);
}

export function fetchChunk(
  baseUrl: string,
  chunkId: string,
  includeDeleted = false,
): Promise<RagChunkResponse> {
  return requestJson<RagChunkResponse>(
    endpoint(baseUrl, `/api/chunks/${chunkId}?include_deleted=${includeDeleted}`),
  );
}

export function updateChunk(
  baseUrl: string,
  chunkId: string,
  content: string,
): Promise<RagChunkResponse> {
  return sendJson<RagChunkResponse>(
    endpoint(baseUrl, `/api/chunks/${chunkId}`),
    "PATCH",
    { content },
  );
}

export function deleteChunk(
  baseUrl: string,
  chunkId: string,
): Promise<RagChunkResponse> {
  return sendJson<RagChunkResponse>(
    endpoint(baseUrl, `/api/chunks/${chunkId}`),
    "DELETE",
  );
}

export function restoreChunk(
  baseUrl: string,
  chunkId: string,
): Promise<RagChunkResponse> {
  return sendJson<RagChunkResponse>(
    endpoint(baseUrl, `/api/chunks/${chunkId}/restore`),
    "POST",
  );
}

export function hardDeleteChunk(
  baseUrl: string,
  chunkId: string,
): Promise<RagChunkResponse> {
  return sendJson<RagChunkResponse>(
    endpoint(baseUrl, `/api/chunks/${chunkId}/hard`),
    "DELETE",
  );
}

export function reembedChunk(
  baseUrl: string,
  chunkId: string,
): Promise<RagChunkResponse> {
  return sendJson<RagChunkResponse>(
    endpoint(baseUrl, `/api/chunks/${chunkId}/re-embedding`),
    "POST",
  );
}

export function reindexEmbeddings(
  baseUrl: string,
  scope: ReindexScope,
): Promise<ReindexEmbeddingResponse> {
  return sendJson<PipelineExecutionResponse<ReindexEmbeddingResponse>>(
    endpoint(baseUrl, "/api/pipeline/reindex"),
    "POST",
    { scope },
  ).then(unwrapPipelineData);
}

export function reindexGraphEmbeddings(
  baseUrl: string,
  scope: ReindexScope,
): Promise<GraphEmbeddingReindexResponse> {
  return sendJson<PipelineExecutionResponse<GraphEmbeddingReindexResponse>>(
    endpoint(baseUrl, "/api/pipeline/reindex"),
    "POST",
    { scope },
  ).then(unwrapPipelineData);
}

export function fetchGraphEmbeddingJobs(
  baseUrl: string,
  limit = 20,
): Promise<GraphEmbeddingJobsResponse> {
  return requestJson<GraphEmbeddingJobsResponse>(
    endpoint(baseUrl, `/api/graph-rag/embeddings/jobs?limit=${limit}`),
  );
}

export function fetchReindexJobs(
  baseUrl: string,
  limit = 20,
): Promise<ReindexJobsResponse> {
  return requestJson<ReindexJobsResponse>(
    endpoint(baseUrl, `/api/reindex/jobs?limit=${limit}`),
  );
}

export function seedEvalQuery(
  baseUrl: string,
  query: string,
  expectedChunkIds: string[],
  tags: string[] = [],
): Promise<EvalSeedResponse> {
  return sendJson<EvalSeedResponse>(endpoint(baseUrl, "/api/eval/seed"), "POST", {
    query,
    expected_chunk_ids: expectedChunkIds,
    tags,
  });
}

export function fetchEvalQueries(
  baseUrl: string,
  limit = 20,
): Promise<EvalQueriesResponse> {
  return requestJson<EvalQueriesResponse>(
    endpoint(baseUrl, `/api/eval/queries?limit=${limit}`),
  );
}

export function runEval(
  baseUrl: string,
  evalQueryId: string,
  retrieverId: RetrieverId,
  topK: number,
): Promise<EvalRunResponse> {
  return sendJson<PipelineExecutionResponse<EvalRunResponse>>(endpoint(baseUrl, "/api/pipeline/eval"), "POST", {
    action: "run",
    eval_query_id: evalQueryId,
    retriever_id: retrieverId,
    top_k: topK,
  }).then(unwrapPipelineData);
}

export function fetchEvalRuns(
  baseUrl: string,
  limit = 20,
): Promise<EvalRunsResponse> {
  return requestJson<EvalRunsResponse>(
    endpoint(baseUrl, `/api/eval/runs?limit=${limit}`),
  );
}

export function fetchGraphRagHealth(baseUrl: string): Promise<GraphRagHealth> {
  return requestJson<GraphRagHealth>(endpoint(baseUrl, "/api/graph-rag/health"));
}

export function fetchGraphNodes(
  baseUrl: string,
  limit = 50,
  offset = 0,
): Promise<GraphNodesResponse> {
  return requestJson<PipelineExecutionResponse<GraphNodesResponse>>(
    endpoint(baseUrl, `/api/pipeline/manage?resource=nodes&limit=${limit}&offset=${offset}`),
  ).then(unwrapPipelineData);
}

export function fetchGraphEdges(
  baseUrl: string,
  limit = 50,
  offset = 0,
): Promise<GraphEdgesResponse> {
  return requestJson<PipelineExecutionResponse<GraphEdgesResponse>>(
    endpoint(baseUrl, `/api/pipeline/manage?resource=edges&limit=${limit}&offset=${offset}`),
  ).then(unwrapPipelineData);
}

export function fetchGraphNode(
  baseUrl: string,
  nodeId: string,
): Promise<GraphNodeResponse> {
  return requestJson<PipelineExecutionResponse<GraphNodeResponse>>(
    endpoint(baseUrl, `/api/pipeline/manage?resource=node&node_id=${encodeURIComponent(nodeId)}`),
  ).then(unwrapPipelineData);
}

export function updateGraphNode(
  baseUrl: string,
  nodeId: string,
  payload: GraphNodeUpdatePayload,
): Promise<GraphNodeResponse> {
  return sendJson<GraphNodeResponse>(
    endpoint(baseUrl, `/api/graph-rag/nodes/${encodeURIComponent(nodeId)}`),
    "PATCH",
    payload,
  );
}

export function deleteGraphNode(
  baseUrl: string,
  nodeId: string,
): Promise<GraphNodeDeleteResponse> {
  return sendJson<GraphNodeDeleteResponse>(
    endpoint(baseUrl, `/api/graph-rag/nodes/${encodeURIComponent(nodeId)}`),
    "DELETE",
  );
}

export function fetchGraphEdge(
  baseUrl: string,
  edgeId: string,
): Promise<GraphEdgeResponse> {
  return requestJson<GraphEdgeResponse>(
    endpoint(baseUrl, `/api/graph-rag/edges/${encodeURIComponent(edgeId)}`),
  );
}

export function updateGraphEdge(
  baseUrl: string,
  edgeId: string,
  payload: GraphEdgeUpdatePayload,
): Promise<GraphEdgeUpdateResponse> {
  return sendJson<GraphEdgeUpdateResponse>(
    endpoint(baseUrl, `/api/graph-rag/edges/${encodeURIComponent(edgeId)}`),
    "PATCH",
    payload,
  );
}

export function deleteGraphEdge(
  baseUrl: string,
  edgeId: string,
): Promise<GraphEdgeDeleteResponse> {
  return sendJson<GraphEdgeDeleteResponse>(
    endpoint(baseUrl, `/api/graph-rag/edges/${encodeURIComponent(edgeId)}`),
    "DELETE",
  );
}

export function fetchGraphNodeNeighbors(
  baseUrl: string,
  nodeId: string,
  limit = 50,
  offset = 0,
): Promise<GraphNodeNeighborsResponse> {
  return requestJson<PipelineExecutionResponse<GraphNodeNeighborsResponse>>(
    endpoint(
      baseUrl,
      `/api/pipeline/memory?view=graph&node_id=${encodeURIComponent(nodeId)}&limit=${limit}&offset=${offset}`,
    ),
  ).then(unwrapPipelineData);
}

export function importStructuredGraph(
  baseUrl: string,
  payload: StructuredGraphImportPayload,
): Promise<StructuredGraphImportResponse> {
  return sendJson<PipelineExecutionResponse<StructuredGraphImportResponse>>(
    endpoint(baseUrl, "/api/pipeline/ingest"),
    "POST",
    { import_type: "structured", ...payload },
  ).then(unwrapPipelineData);
}

export function importCsvGraph(
  baseUrl: string,
  payload: CsvGraphImportPayload,
): Promise<CsvGraphImportResponse> {
  return sendJson<PipelineExecutionResponse<CsvGraphImportResponse>>(
    endpoint(baseUrl, "/api/pipeline/ingest"),
    "POST",
    { import_type: "csv", ...payload },
  ).then(unwrapPipelineData);
}

export function importWordbookJsonGraph(
  baseUrl: string,
  payload: WordbookGraphImportPayload,
): Promise<WordbookGraphImportResponse> {
  return sendJson<PipelineExecutionResponse<WordbookGraphImportResponse>>(
    endpoint(baseUrl, "/api/pipeline/ingest"),
    "POST",
    { import_type: "wordbook_json", ...payload },
  ).then(unwrapPipelineData);
}
