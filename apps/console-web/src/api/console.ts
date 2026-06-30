import type {
  AuditLogsResponse,
  ChunkStatusFilter,
  CsvGraphImportPayload,
  CsvGraphImportResponse,
  EvalQueriesResponse,
  EvalRunResponse,
  EvalRunsResponse,
  GraphEdgesResponse,
  GraphNodeNeighborsResponse,
  GraphNodeResponse,
  GraphNodesResponse,
  GraphRagHealth,
  EvalSeedResponse,
  StructuredGraphImportPayload,
  StructuredGraphImportResponse,
  InterfaceCapabilitiesResponse,
  InterfaceConnectorsResponse,
  ModulesResponse,
  ActivePipelineResponse,
  PipelinesResponse,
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
  return requestJson<VisualizationChunksResponse>(
    endpoint(baseUrl, `/api/visualization/chunks?limit=${limit}&offset=${offset}`),
  );
}

export function fetchVisualizationGraph(
  baseUrl: string,
  limit = 20,
  offset = 0,
): Promise<VisualizationGraphResponse> {
  return requestJson<VisualizationGraphResponse>(
    endpoint(baseUrl, `/api/visualization/graph?limit=${limit}&offset=${offset}`),
  );
}

export function fetchRagHealth(baseUrl: string): Promise<RagHealth> {
  return requestJson<RagHealth>(endpoint(baseUrl, "/api/rag/health"));
}

export function ingestMessage(
  baseUrl: string,
  text: string,
): Promise<RagIngestResponse> {
  return sendJson<RagIngestResponse>(
    endpoint(baseUrl, "/api/ingest/message"),
    "POST",
    {
      content: text,
      source: "console-web",
      role: "user",
      metadata: { surface: "rag_admin_panel" },
    },
  );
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
  return sendJson<RagSearchResponse>(endpoint(baseUrl, "/api/search/test"), "POST", {
    query,
    top_k: topK,
    retriever_id: retrieverId,
    debug,
  });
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
  return requestJson<RagChunksResponse>(
    endpoint(baseUrl, `/api/chunks?limit=${limit}&offset=${offset}&status=${status}`),
  );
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
  return sendJson<ReindexEmbeddingResponse>(
    endpoint(baseUrl, "/api/reindex/embedding"),
    "POST",
    { scope },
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
  return sendJson<EvalRunResponse>(endpoint(baseUrl, "/api/eval/run"), "POST", {
    eval_query_id: evalQueryId,
    retriever_id: retrieverId,
    top_k: topK,
  });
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
  return requestJson<GraphNodesResponse>(
    endpoint(baseUrl, `/api/graph-rag/nodes?limit=${limit}&offset=${offset}`),
  );
}

export function fetchGraphEdges(
  baseUrl: string,
  limit = 50,
  offset = 0,
): Promise<GraphEdgesResponse> {
  return requestJson<GraphEdgesResponse>(
    endpoint(baseUrl, `/api/graph-rag/edges?limit=${limit}&offset=${offset}`),
  );
}

export function fetchGraphNode(
  baseUrl: string,
  nodeId: string,
): Promise<GraphNodeResponse> {
  return requestJson<GraphNodeResponse>(
    endpoint(baseUrl, `/api/graph-rag/nodes/${encodeURIComponent(nodeId)}`),
  );
}

export function fetchGraphNodeNeighbors(
  baseUrl: string,
  nodeId: string,
  limit = 50,
  offset = 0,
): Promise<GraphNodeNeighborsResponse> {
  return requestJson<GraphNodeNeighborsResponse>(
    endpoint(
      baseUrl,
      `/api/graph-rag/nodes/${encodeURIComponent(nodeId)}/neighbors?limit=${limit}&offset=${offset}`,
    ),
  );
}

export function importStructuredGraph(
  baseUrl: string,
  payload: StructuredGraphImportPayload,
): Promise<StructuredGraphImportResponse> {
  return sendJson<StructuredGraphImportResponse>(
    endpoint(baseUrl, "/api/graph-rag/import/structured"),
    "POST",
    payload,
  );
}

export function importCsvGraph(
  baseUrl: string,
  payload: CsvGraphImportPayload,
): Promise<CsvGraphImportResponse> {
  return sendJson<CsvGraphImportResponse>(
    endpoint(baseUrl, "/api/graph-rag/import/csv"),
    "POST",
    payload,
  );
}
