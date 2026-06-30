import { afterEach, describe, expect, it, vi } from "vitest";

import {
  deleteChunk,
  fetchGraphEdges,
  fetchGraphNode,
  fetchGraphNodeNeighbors,
  fetchGraphNodes,
  fetchGraphRagHealth,
  fetchInterfaceCapabilities,
  fetchInterfaceConnectors,
  fetchEvalQueries,
  fetchEvalRuns,
  fetchChunk,
  fetchChunks,
  fetchConsoleHealth,
  fetchModules,
  fetchPipelines,
  fetchRagHealth,
  fetchReindexJobs,
  fetchRetrievalLogs,
  fetchVisualizationChunks,
  fetchVisualizationGraph,
  hardDeleteChunk,
  ingestDemoText,
  ingestMessage,
  importCsvGraph,
  importStructuredGraph,
  reembedChunk,
  reindexEmbeddings,
  restoreChunk,
  runEval,
  searchRag,
  seedEvalQuery,
  updateChunk,
  updateActivePipeline,
} from "./console";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("Console API", () => {
  it("loads health and modules from the configured base URL", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ status: "ok", registry: { count: 11 } }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            ok: true,
            categories: ["embedding"],
            modules: [],
            count: 0,
            active_modules: {},
          }),
          {
            status: 200,
            headers: { "Content-Type": "application/json" },
          },
        ),
      );
    vi.stubGlobal("fetch", fetchMock);

    await fetchConsoleHealth("http://127.0.0.1:8765");
    await fetchModules("http://127.0.0.1:8765");

    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      "http://127.0.0.1:8765/health",
      expect.objectContaining({ headers: { Accept: "application/json" } }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      "http://127.0.0.1:8765/api/modules",
      expect.objectContaining({ headers: { Accept: "application/json" } }),
    );
  });

  it("loads interface connector metadata", async () => {
    const fetchMock = vi.fn().mockImplementation(() =>
      Promise.resolve(new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      })),
    );
    vi.stubGlobal("fetch", fetchMock);

    await fetchInterfaceConnectors("http://127.0.0.1:8765");
    await fetchInterfaceCapabilities("http://127.0.0.1:8765");
    await fetchVisualizationChunks("http://127.0.0.1:8765");
    await fetchVisualizationGraph("http://127.0.0.1:8765");
    await fetchGraphRagHealth("http://127.0.0.1:8765");
    await fetchGraphNodes("http://127.0.0.1:8765");
    await fetchGraphEdges("http://127.0.0.1:8765");
    await fetchGraphNode("http://127.0.0.1:8765", "node/with space");
    await fetchGraphNodeNeighbors("http://127.0.0.1:8765", "node/with space");

    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      "http://127.0.0.1:8765/api/interface/connectors",
      expect.objectContaining({ headers: { Accept: "application/json" } }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      "http://127.0.0.1:8765/api/interface/capabilities",
      expect.objectContaining({ headers: { Accept: "application/json" } }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      3,
      "http://127.0.0.1:8765/api/pipeline/memory?view=chunks&limit=20&offset=0",
      expect.objectContaining({ headers: { Accept: "application/json" } }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      4,
      "http://127.0.0.1:8765/api/pipeline/memory?view=graph&limit=20&offset=0",
      expect.objectContaining({ headers: { Accept: "application/json" } }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      5,
      "http://127.0.0.1:8765/api/graph-rag/health",
      expect.objectContaining({ headers: { Accept: "application/json" } }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      6,
      "http://127.0.0.1:8765/api/pipeline/manage?resource=nodes&limit=50&offset=0",
      expect.objectContaining({ headers: { Accept: "application/json" } }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      7,
      "http://127.0.0.1:8765/api/pipeline/manage?resource=edges&limit=50&offset=0",
      expect.objectContaining({ headers: { Accept: "application/json" } }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      8,
      "http://127.0.0.1:8765/api/pipeline/manage?resource=node&node_id=node%2Fwith%20space",
      expect.objectContaining({ headers: { Accept: "application/json" } }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      9,
      "http://127.0.0.1:8765/api/pipeline/memory?view=graph&node_id=node%2Fwith%20space&limit=50&offset=0",
      expect.objectContaining({ headers: { Accept: "application/json" } }),
    );
  });

  it("loads and updates pipeline profiles", async () => {
    const fetchMock = vi.fn().mockImplementation(() =>
      Promise.resolve(new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      })),
    );
    vi.stubGlobal("fetch", fetchMock);

    await fetchPipelines("http://127.0.0.1:8765");
    await updateActivePipeline("http://127.0.0.1:8765", "graph_rag");

    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      "http://127.0.0.1:8765/api/pipelines",
      expect.objectContaining({ headers: { Accept: "application/json" } }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      "http://127.0.0.1:8765/api/pipelines/active",
      expect.objectContaining({
        method: "PATCH",
        body: JSON.stringify({ profile_id: "graph_rag" }),
      }),
    );
  });

  it("throws a useful error for an unavailable backend", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response("Service unavailable", {
          status: 503,
          statusText: "Service Unavailable",
        }),
      ),
    );

    await expect(fetchConsoleHealth("")).rejects.toThrow(
      "Console API request failed (503)",
    );
  });

  it("calls the RAG management endpoints", async () => {
    const fetchMock = vi.fn().mockImplementation(() =>
      Promise.resolve(new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      })),
    );
    vi.stubGlobal("fetch", fetchMock);

    await fetchRagHealth("http://127.0.0.1:8765");
    await ingestMessage("http://127.0.0.1:8765", "alpha");
    await searchRag("http://127.0.0.1:8765", "alpha", 3);
    await fetchRetrievalLogs("http://127.0.0.1:8765");
    await fetchChunks("http://127.0.0.1:8765");
    await fetchChunk("http://127.0.0.1:8765", "chunk_1");
    await updateChunk("http://127.0.0.1:8765", "chunk_1", "edited");
    await reembedChunk("http://127.0.0.1:8765", "chunk_1");
    await reindexEmbeddings("http://127.0.0.1:8765", "stale");
    await fetchReindexJobs("http://127.0.0.1:8765");
    await seedEvalQuery("http://127.0.0.1:8765", "alpha", ["chunk_1"], ["smoke"]);
    await fetchEvalQueries("http://127.0.0.1:8765");
    await runEval(
      "http://127.0.0.1:8765",
      "eval_query_1",
      "hybrid_search",
      3,
    );
    await fetchEvalRuns("http://127.0.0.1:8765");
    await deleteChunk("http://127.0.0.1:8765", "chunk_1");
    await restoreChunk("http://127.0.0.1:8765", "chunk_1");
    await hardDeleteChunk("http://127.0.0.1:8765", "chunk_1");
    await importStructuredGraph("http://127.0.0.1:8765", {
      nodes: [{ node_id: "node_1", name: "Node 1" }],
      edges: [],
    });
    await importCsvGraph("http://127.0.0.1:8765", {
      source: "csv-test",
      nodes_csv: "node_id,name,type,properties_json\nnode_1,Node 1,concept,{}\n",
      edges_csv: "edge_id,source_node_id,target_node_id,relation_type,evidence,confidence,properties_json\n",
    });

    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      "http://127.0.0.1:8765/api/rag/health",
      expect.objectContaining({ headers: { Accept: "application/json" } }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      "http://127.0.0.1:8765/api/pipeline/ingest",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({
          import_type: "message",
          content: "alpha",
          source: "console-web",
          role: "user",
          metadata: { surface: "rag_admin_panel" },
        }),
      }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      3,
      "http://127.0.0.1:8765/api/pipeline/search",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({
          query: "alpha",
          top_k: 3,
          retriever_id: "semantic_search",
          debug: true,
        }),
      }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      4,
      "http://127.0.0.1:8765/api/retrieval-logs?limit=20",
      expect.objectContaining({ headers: { Accept: "application/json" } }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      5,
      "http://127.0.0.1:8765/api/pipeline/manage?resource=chunks&limit=50&offset=0&status=active",
      expect.objectContaining({ headers: { Accept: "application/json" } }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      6,
      "http://127.0.0.1:8765/api/chunks/chunk_1?include_deleted=false",
      expect.objectContaining({ headers: { Accept: "application/json" } }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      7,
      "http://127.0.0.1:8765/api/chunks/chunk_1",
      expect.objectContaining({
        method: "PATCH",
        body: JSON.stringify({ content: "edited" }),
      }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      8,
      "http://127.0.0.1:8765/api/chunks/chunk_1/re-embedding",
      expect.objectContaining({ method: "POST" }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      9,
      "http://127.0.0.1:8765/api/pipeline/reindex",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ scope: "stale" }),
      }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      10,
      "http://127.0.0.1:8765/api/reindex/jobs?limit=20",
      expect.objectContaining({ headers: { Accept: "application/json" } }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      11,
      "http://127.0.0.1:8765/api/eval/seed",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({
          query: "alpha",
          expected_chunk_ids: ["chunk_1"],
          tags: ["smoke"],
        }),
      }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      12,
      "http://127.0.0.1:8765/api/eval/queries?limit=20",
      expect.objectContaining({ headers: { Accept: "application/json" } }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      13,
      "http://127.0.0.1:8765/api/pipeline/eval",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({
          action: "run",
          eval_query_id: "eval_query_1",
          retriever_id: "hybrid_search",
          top_k: 3,
        }),
      }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      14,
      "http://127.0.0.1:8765/api/eval/runs?limit=20",
      expect.objectContaining({ headers: { Accept: "application/json" } }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      15,
      "http://127.0.0.1:8765/api/chunks/chunk_1",
      expect.objectContaining({ method: "DELETE" }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      16,
      "http://127.0.0.1:8765/api/chunks/chunk_1/restore",
      expect.objectContaining({ method: "POST" }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      17,
      "http://127.0.0.1:8765/api/chunks/chunk_1/hard",
      expect.objectContaining({ method: "DELETE" }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      18,
      "http://127.0.0.1:8765/api/pipeline/ingest",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({
          import_type: "structured",
          nodes: [{ node_id: "node_1", name: "Node 1" }],
          edges: [],
        }),
      }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      19,
      "http://127.0.0.1:8765/api/pipeline/ingest",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({
          import_type: "csv",
          source: "csv-test",
          nodes_csv: "node_id,name,type,properties_json\nnode_1,Node 1,concept,{}\n",
          edges_csv: "edge_id,source_node_id,target_node_id,relation_type,evidence,confidence,properties_json\n",
        }),
      }),
    );
  });

  it("keeps the old ingest helper as a formal ingest alias", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await ingestDemoText("http://127.0.0.1:8765", "alpha");

    expect(fetchMock).toHaveBeenCalledWith(
      "http://127.0.0.1:8765/api/pipeline/ingest",
      expect.objectContaining({ method: "POST" }),
    );
  });
});
