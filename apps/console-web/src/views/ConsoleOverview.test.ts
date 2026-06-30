import { flushPromises, mount } from "@vue/test-utils";
import { createPinia } from "pinia";
import { VueQueryPlugin, QueryClient } from "@tanstack/vue-query";
import { afterEach, describe, expect, it, vi } from "vitest";

import ConsoleOverview from "./ConsoleOverview.vue";

const healthPayload = {
  status: "ok",
  registry: {
    count: 2,
    categories: ["embedding", "vectorstore"],
  },
  active_modules: {},
};

const modulesPayload = {
  ok: true,
  category: null,
  categories: ["embedding", "chunking", "vectorstore", "graph_rag", "agent_connector"],
  modules: [
    {
      id: "openai_compatible",
      name: "OpenAI Compatible Embedding",
      category: "embedding",
      status: "coming_soon",
      description: "Remote embedding adapter.",
      config_schema: {},
      capabilities: ["embed"],
    },
    {
      id: "fixed_length_chunker",
      name: "Fixed Length Chunker",
      category: "chunking",
      status: "experimental",
      description: "Offline deterministic chunker.",
      config_schema: {},
      capabilities: ["chunk", "offline"],
    },
    {
      id: "sqlite_vec",
      name: "sqlite-vec Vector Store",
      category: "vectorstore",
      status: "experimental",
      description: "Vector storage adapter.",
      config_schema: {},
      capabilities: ["search", "health"],
    },
    {
      id: "generic_mcp_connector",
      name: "Generic MCP Connector",
      category: "agent_connector",
      status: "experimental",
      description: "Agent-safe MCP connector.",
      config_schema: {},
      capabilities: ["mcp", "agent_safe"],
    },
    {
      id: "graph_rag_store_sqlite",
      name: "Graph RAG SQLite Store",
      category: "graph_rag",
      status: "experimental",
      description: "Independent SQLite store for graph nodes and edges.",
      config_schema: {},
      capabilities: ["graph_store", "nodes", "edges"],
    },
    {
      id: "graph_extractor_llm",
      name: "Graph Extractor LLM",
      category: "graph_rag",
      status: "coming_soon",
      description: "Future LLM graph extractor.",
      config_schema: {},
      capabilities: ["llm", "coming_soon"],
    },
  ],
  count: 6,
  active_modules: {},
};

const runtimeConfigPayload = {
  ok: true,
  runtime_config_path: "C:/Users/test/AppData/Roaming/UniRAG Local Tool/config/runtime.env",
  writable: true,
  user_data_dir: "C:/Users/test/AppData/Roaming/UniRAG Local Tool",
  data_dir: "C:/Users/test/AppData/Roaming/UniRAG Local Tool/data",
  log_dir: "C:/Users/test/AppData/Roaming/UniRAG Local Tool/logs",
  fields: [
    {
      name: "VECCORE_CHUNK_SIZE",
      label: "Chunk Size",
      module_ids: ["fixed_length_chunker"],
      type: "number",
      value: "1200",
      has_value: true,
      source: "runtime_env",
      restart_required: true,
      reindex_required: true,
    },
    {
      name: "VECCORE_CHUNK_OVERLAP",
      label: "Chunk Overlap",
      module_ids: ["fixed_length_chunker"],
      type: "number",
      value: "120",
      has_value: true,
      source: "runtime_env",
      restart_required: true,
      reindex_required: true,
    },
  ],
};

const interfaceConnectorsPayload = {
  ok: true,
  active_connector: "generic_mcp_connector",
  count: 2,
  agent_exposed_tools: ["rag_health", "rag_ingest_message", "rag_search"],
  admin_only_capabilities: ["admin.chunk_management", "admin.eval_loop"],
  connectors: [
    {
      id: "generic_mcp_connector",
      name: "Generic MCP Connector",
      target_agent: "generic_mcp_client",
      transport_id: "mcp_stdio_transport",
      status: "stable",
      description: "Standard MCP stdio connector for local agents.",
      exposed_tools: ["rag_health", "rag_ingest_message", "rag_search"],
      exposed_capability_ids: ["core.health", "core.ingest_message", "core.search"],
      permissions: {
        health: true,
        ingest: true,
        search: true,
        admin: false,
        debug_search: false,
        eval: false,
      },
      config_hint: ["python -m veccore.interface_gateway.mcp_stdio_server"],
      response_policy: { on_unavailable: "return_message" },
    },
    {
      id: "openclaw_mcp_connector",
      name: "OpenClaw MCP Connector",
      target_agent: "openclaw",
      transport_id: "mcp_stdio_transport",
      status: "coming_soon",
      description: "Future OpenClaw-style tool connector.",
      exposed_tools: [],
      exposed_capability_ids: [],
      permissions: {
        health: true,
        ingest: false,
        search: false,
        admin: false,
        debug_search: false,
        eval: false,
      },
      config_hint: ["coming soon"],
      response_policy: { on_unavailable: "return_message" },
    },
  ],
};

const interfaceCapabilitiesPayload = {
  ok: true,
  count: 5,
  agent_exposed: ["core.health", "core.ingest_message", "core.search"],
  webui_admin_only: ["admin.chunk_management", "admin.eval_loop"],
  mcp_tools: ["rag_health", "rag_ingest_message", "rag_search"],
  capabilities: [],
};

const ragHealthPayload = {
  status: "ok",
  pipeline: {
    steps: ["retrieve", "rerank", "response"],
    retrieval: [
      "semantic_search",
      "keyword_search",
      "fallback_keyword_only",
      "hybrid_search",
    ],
    reranker_id: "passthrough_reranker",
  },
  embedding: {
    ok: true,
    model: "fake-embedding",
  },
  embedding_index: {
    status: "compatible",
    requires_reembedding: false,
    current_model_id: "fake-embedding",
    current_model_dimensions: [3],
    models: [],
  },
  pending_embedding_jobs: 0,
  pending_reembedding_count: 0,
  latest_reindex_job: null,
  vector_store: {
    ok: true,
    vector_store_id: "sqlite_blob_vectorstore",
    db_path: "data/sqlite/rag-demo.db",
    chunks: 1,
    embeddings: 1,
  },
  modules: {
    embedding: {
      id: "openai_compatible_embedding",
      status: "ready",
      model_id: "fake-embedding",
    },
    chunking: {
      id: "fixed_length_chunker",
      status: "experimental",
      chunk_size: 1200,
      overlap: 120,
    },
    vectorstore: {
      id: "sqlite_blob_vectorstore",
      status: "ready",
    },
    retrieval: {
      active: "semantic_search",
      fallback: "fallback_keyword_only",
      available: [
        "semantic_search",
        "keyword_search",
        "fallback_keyword_only",
        "hybrid_search",
      ],
      status: "ready",
    },
    rerank: {
      id: "passthrough_reranker",
      status: "passthrough",
    },
  },
};

const reindexJobsPayload = {
  ok: true,
  count: 1,
  jobs: [
    {
      job_id: "embedding_job_1",
      scope: "stale",
      status: "completed",
      target_model_id: "fake-embedding",
      total_chunks: 1,
      processed_chunks: 1,
      succeeded_chunks: 1,
      failed_chunks: 0,
      error_message: null,
      created_at: "2026-06-18T00:00:00Z",
      started_at: "2026-06-18T00:00:00Z",
      updated_at: "2026-06-18T00:00:00Z",
      finished_at: "2026-06-18T00:00:00Z",
    },
  ],
};

const chunksPayload = {
  ok: true,
  count: 1,
  chunks: [
    {
      chunk_id: "chunk_1",
      document_id: "doc_1",
      content_preview: "alpha chunk memory",
      char_count: 18,
      chunk_index: 0,
      status: "embedded",
      chunker_id: "fixed_length_chunker",
      chunk_size: 1200,
      chunk_overlap: 120,
      start_char: 0,
      end_char: 18,
      content_hash: "hash",
      metadata: {},
      embedding_count: 1,
      embedded_count: 1,
      stale_count: 0,
      created_at: "2026-06-18T00:00:00Z",
      updated_at: "2026-06-18T00:00:00Z",
      edited_at: null,
      deleted_at: null,
    },
  ],
};

const visualizationChunksPayload = {
  ok: true,
  type: "list",
  view_id: "list_chunk_view",
  count: 1,
  message: "read-only chunk, document, raw message, and embedding status view",
  items: [
    {
      chunk_id: "chunk_1",
      document_id: "doc_1",
      raw_message_id: "raw_1",
      content_preview: "alpha chunk memory",
      char_count: 18,
      chunk_index: 0,
      status: "embedded",
      chunker_id: "fixed_length_chunker",
      chunk_size: 1200,
      chunk_overlap: 120,
      start_char: 0,
      end_char: 18,
      created_at: "2026-06-18T00:00:00Z",
      updated_at: "2026-06-18T00:00:00Z",
      edited_at: null,
      deleted_at: null,
      document: {
        document_id: "doc_1",
        source: "manual",
        doc_type: "raw_message",
        md_path: "data/raw-md/2026-06-18.md",
        deleted_at: null,
      },
      raw_message: {
        raw_message_id: "raw_1",
        source: "manual",
        role: "user",
        raw_md_path: "data/raw-md/2026-06-18.md",
      },
      embedding_status: {
        embedding_count: 1,
        embedded_count: 1,
        stale_count: 0,
        deleted: false,
        needs_embedding: false,
      },
      embeddings: [
        {
          embedding_id: "emb_1",
          model_id: "fake-embedding",
          dimension: 3,
          status: "embedded",
        },
      ],
      lineage: ["raw_1", "doc_1", "chunk_1", "emb_1"],
    },
  ],
};

const visualizationGraphPayload = {
  ok: true,
  type: "graph",
  view_id: "graph_knowledge_view",
  status: "minimal",
  nodes: [
    { id: "raw_1", type: "raw_message", label: "raw_1", data: {} },
    { id: "doc_1", type: "document", label: "doc_1", data: {} },
    { id: "chunk_1", type: "chunk", label: "chunk_1", data: {} },
    { id: "emb_1", type: "embedding", label: "fake-embedding", data: {} },
  ],
  edges: [
    {
      id: "raw_1->doc_1:creates_document",
      source: "raw_1",
      target: "doc_1",
      type: "creates_document",
    },
  ],
  count: { nodes: 4, edges: 1, chunks: 1 },
  message: "minimal lineage graph; full knowledge graph remains coming_soon",
};

const retrievalLogsPayload = {
  ok: true,
  count: 1,
  logs: [
    {
      retrieval_id: "retrieval_1",
      query: "alpha",
      mode: "semantic",
      retriever_id: "semantic_search",
      top_k: 3,
      reranker_id: "passthrough_reranker",
      fallback_reason: null,
      caller: "webui_debug",
      debug: {},
      created_at: "2026-06-18T00:00:00Z",
    },
  ],
};

const auditLogsPayload = {
  ok: true,
  count: 1,
  logs: [
    {
      audit_id: "audit_1",
      action: "ingest",
      target_type: "document",
      target_id: "doc_1",
      surface: "webui_admin",
      status: "success",
      metadata: { chunk_count: 1 },
      created_at: "2026-06-18T00:00:00Z",
    },
  ],
};

const graphHealthPayload = {
  status: "ok",
  modules: {
    store: { id: "graph_rag_store_sqlite", status: "experimental" },
    structured_importer: { id: "structured_graph_importer", status: "experimental" },
    extractor: { id: "graph_extractor_llm", status: "coming_soon" },
  },
  store: {
    ok: true,
    store_id: "graph_rag_store_sqlite",
    db_path: "data/sqlite/graph-rag.db",
    counts: {
      nodes: 2,
      edges: 1,
      node_embeddings: 0,
      edge_embeddings: 0,
      import_jobs: 1,
    },
  },
  message: "Graph RAG Phase 1 supports structured import only.",
};

const graphNodesPayload = {
  ok: true,
  count: 2,
  limit: 50,
  offset: 0,
  has_more: false,
  nodes: [
    {
      node_id: "person_ada",
      name: "Ada",
      type: "person",
      properties: {},
      source: "manual-structured-import",
      created_at: "2026-06-18T00:00:00Z",
      updated_at: "2026-06-18T00:00:00Z",
    },
    {
      node_id: "project_unirag",
      name: "UniRAG",
      type: "project",
      properties: {},
      source: "manual-structured-import",
      created_at: "2026-06-18T00:00:00Z",
      updated_at: "2026-06-18T00:00:00Z",
    },
  ],
};

const graphEdgesPayload = {
  ok: true,
  count: 1,
  limit: 50,
  offset: 0,
  has_more: false,
  edges: [
    {
      edge_id: "edge_ada_unirag",
      source_node_id: "person_ada",
      target_node_id: "project_unirag",
      relation_type: "builds",
      evidence: "Ada builds UniRAG.",
      confidence: 0.9,
      properties: {},
      source: "manual-structured-import",
      created_at: "2026-06-18T00:00:00Z",
      updated_at: "2026-06-18T00:00:00Z",
    },
  ],
};

const graphNodePayload = {
  ok: true,
  node: graphNodesPayload.nodes[0],
};

const graphNodeNeighborsPayload = {
  ok: true,
  center: graphNodesPayload.nodes[0],
  incoming_edges: [],
  outgoing_edges: graphEdgesPayload.edges,
  neighbor_nodes: [graphNodesPayload.nodes[1]],
  count: {
    incoming_edges: 0,
    outgoing_edges: 1,
    neighbor_nodes: 1,
  },
  limit: 50,
  offset: 0,
  has_more: false,
};

const runtimeConfigPatchSpy = vi.fn();

function jsonResponse(payload: unknown): Response {
  return new Response(JSON.stringify(payload), {
    status: 200,
    headers: { "Content-Type": "application/json" },
  });
}

function stubConsoleFetch(): void {
  runtimeConfigPatchSpy.mockReset();
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string, init?: RequestInit) => {
      if (url.endsWith("/api/runtime/config") && init?.method === "PATCH") {
        runtimeConfigPatchSpy(JSON.parse(String(init.body)));
        return Promise.resolve(
          jsonResponse({
            ...runtimeConfigPayload,
            restart_required: true,
            message: "Runtime config saved. Restart the desktop backend to apply changes.",
          }),
        );
      }
      if (url.endsWith("/health")) {
        return Promise.resolve(jsonResponse(healthPayload));
      }
      if (url.endsWith("/api/modules")) {
        return Promise.resolve(jsonResponse(modulesPayload));
      }
      if (url.endsWith("/api/runtime/config")) {
        return Promise.resolve(jsonResponse(runtimeConfigPayload));
      }
      if (url.endsWith("/api/interface/connectors")) {
        return Promise.resolve(jsonResponse(interfaceConnectorsPayload));
      }
      if (url.endsWith("/api/interface/capabilities")) {
        return Promise.resolve(jsonResponse(interfaceCapabilitiesPayload));
      }
      if (url.endsWith("/api/rag/health")) {
        return Promise.resolve(jsonResponse(ragHealthPayload));
      }
      if (url.includes("/api/visualization/chunks")) {
        return Promise.resolve(jsonResponse(visualizationChunksPayload));
      }
      if (url.includes("/api/visualization/graph")) {
        return Promise.resolve(jsonResponse(visualizationGraphPayload));
      }
      if (url.includes("/api/retrieval-logs")) {
        return Promise.resolve(jsonResponse(retrievalLogsPayload));
      }
      if (url.includes("/api/audit/logs")) {
        return Promise.resolve(jsonResponse(auditLogsPayload));
      }
      if (url.endsWith("/api/graph-rag/health")) {
        return Promise.resolve(jsonResponse(graphHealthPayload));
      }
      if (url.includes("/api/graph-rag/nodes/person_ada/neighbors")) {
        return Promise.resolve(jsonResponse(graphNodeNeighborsPayload));
      }
      if (url.endsWith("/api/graph-rag/nodes/person_ada")) {
        return Promise.resolve(jsonResponse(graphNodePayload));
      }
      if (url.includes("/api/graph-rag/nodes")) {
        return Promise.resolve(jsonResponse(graphNodesPayload));
      }
      if (url.includes("/api/graph-rag/edges")) {
        return Promise.resolve(jsonResponse(graphEdgesPayload));
      }
      if (url.endsWith("/api/graph-rag/import/csv")) {
        return Promise.resolve(
          jsonResponse({
            ok: true,
            partial: false,
            job: {
              job_id: "graph_csv_import_1",
              source: "webui-csv-import",
              status: "completed",
              node_count: 2,
              edge_count: 1,
              error_message: null,
              created_at: "2026-06-18T00:00:00Z",
              finished_at: "2026-06-18T00:00:00Z",
            },
            imported: {
              nodes: graphNodesPayload.nodes,
              edges: graphEdgesPayload.edges,
            },
            report: {
              nodes: { inserted: 2, updated: 0, total: 2 },
              edges: { inserted: 1, updated: 0, total: 1 },
            },
            errors: [],
          }),
        );
      }
      if (url.endsWith("/api/graph-rag/import/structured")) {
        return Promise.resolve(
          jsonResponse({
            ok: true,
            job: {
              job_id: "graph_import_1",
              source: "manual-structured-import",
              status: "completed",
              node_count: 2,
              edge_count: 1,
              error_message: null,
              created_at: "2026-06-18T00:00:00Z",
              finished_at: "2026-06-18T00:00:00Z",
            },
            imported: {
              nodes: graphNodesPayload.nodes,
              edges: graphEdgesPayload.edges,
            },
          }),
        );
      }
      if (url.includes("/api/reindex/jobs")) {
        return Promise.resolve(jsonResponse(reindexJobsPayload));
      }
      if (url.includes("/api/chunks")) {
        return Promise.resolve(jsonResponse(chunksPayload));
      }
      return Promise.resolve(jsonResponse({ ok: true }));
    }),
  );
}

function mountOverview() {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
    },
  });

  return mount(ConsoleOverview, {
    global: {
      plugins: [
        createPinia(),
        [VueQueryPlugin, { queryClient }],
      ],
    },
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("ConsoleOverview", () => {
  it("does not report online while the initial requests are pending", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => new Promise(() => {})));

    const wrapper = mountOverview();
    await flushPromises();

    expect(wrapper.text()).toContain("CONNECTING");
    expect(wrapper.text()).not.toContain("OpenAI Compatible Embedding");
  });

  it("shows backend health, modules, and sectioned admin panels", async () => {
    stubConsoleFetch();

    const wrapper = mountOverview();
    await flushPromises();
    await flushPromises();

    expect(wrapper.text()).toContain("OpenAI Compatible Embedding");
    expect(wrapper.text()).toContain("fixed_length_chunker");

    await wrapper.findAll("button.module-action")[1].trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("runtime config");
    expect(wrapper.text()).toContain("Source file:");
    expect(wrapper.text()).toContain("VECCORE_CHUNK_SIZE");
    expect(wrapper.findAll(".config-field input")).toHaveLength(2);
    expect(wrapper.findAll(".config-field input").some((input) =>
      String((input.element as HTMLInputElement).value).includes("runtime.env"),
    )).toBe(false);

    await wrapper.find('input[placeholder=""]').setValue("1400");
    await wrapper.find(".config-actions .el-button").trigger("click");
    await flushPromises();
    expect(runtimeConfigPatchSpy).toHaveBeenCalledWith({
      values: {
        VECCORE_CHUNK_SIZE: "1400",
        VECCORE_CHUNK_OVERLAP: "120",
      },
    });
    expect(wrapper.text()).toContain("Config saved.");

    await wrapper.get("button.nav-item:nth-of-type(2)").trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("RAG admin panel");
    expect(wrapper.text()).toContain("Chunking preview");

    await wrapper.get("button.nav-item:nth-of-type(3)").trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("passthrough_reranker");
    expect(wrapper.text()).toContain("webui_debug");

    await wrapper.get("button.nav-item:nth-of-type(4)").trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("alpha chunk memory");

    await wrapper.get("button.nav-item:nth-of-type(5)").trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("Rebuild embedding index");
    expect(wrapper.text()).toContain("1 / 1 embedded");

    await wrapper.get("button.nav-item:nth-of-type(6)").trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("Eval seed");

    await wrapper.get("button.nav-item:nth-of-type(7)").trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("Memory Map");
    expect(wrapper.text()).toContain("not a full knowledge graph");
    expect(wrapper.text()).toContain("not a raw-md file browser");
    expect(wrapper.text()).toContain("graph_knowledge_view");
    expect(wrapper.text()).toContain("raw_1 -> doc_1 -> chunk_1 -> emb_1");

    await wrapper.get("button.nav-item:nth-of-type(8)").trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("Agent connectors");
    expect(wrapper.text()).toContain("Generic MCP Connector");
    expect(wrapper.text()).toContain("OpenClaw MCP Connector");
    expect(wrapper.text()).toContain("rag_search");
    expect(wrapper.text()).toContain("admin.eval_loop");

    await wrapper.get("button.nav-item:nth-of-type(9)").trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("操作日志");
    expect(wrapper.text()).toContain("ingest -> document");

    await wrapper.get("button.nav-item:nth-of-type(10)").trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("Structured Graph Import");
    expect(wrapper.text()).toContain("CSV TABLE IMPORT");
    expect(wrapper.text()).toContain("nodes_csv");
    expect(wrapper.text()).toContain("graph-rag.db");
    expect(wrapper.text()).toContain("person_ada");
    expect(wrapper.text()).toContain("person_ada -[builds]-> project_unirag");

    await wrapper
      .findAll(".graph-node-list button")
      .find((button) => button.text().includes("person_ada"))!
      .trigger("click");
    await flushPromises();
    await flushPromises();
    expect(wrapper.text()).toContain("Node detail");
    expect(wrapper.text()).toContain("One-hop graph view");
    expect(wrapper.text()).toContain("1 neighbors");

    await wrapper
      .findAll(".panel-actions .el-button")
      .find((button) => button.text().includes("Import CSV graph"))!
      .trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("CSV imported nodes 2 inserted / 0 updated");
  });

  it("shows a retryable error when the backend is offline", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));

    const wrapper = mountOverview();
    await flushPromises();

    expect(wrapper.text()).toContain("CONNECTION LOST");
    expect(wrapper.text()).toContain("Console API");
  });

  it("switches to offline state when a refresh fails after initial success", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(healthPayload))
      .mockResolvedValueOnce(jsonResponse(modulesPayload))
      .mockResolvedValueOnce(jsonResponse(runtimeConfigPayload))
      .mockResolvedValueOnce(jsonResponse(interfaceConnectorsPayload))
      .mockResolvedValueOnce(jsonResponse(interfaceCapabilitiesPayload))
      .mockResolvedValueOnce(jsonResponse(visualizationChunksPayload))
      .mockResolvedValueOnce(jsonResponse(visualizationGraphPayload))
      .mockResolvedValueOnce(jsonResponse(auditLogsPayload))
      .mockRejectedValue(new TypeError("Failed to fetch"));
    vi.stubGlobal("fetch", fetchMock);

    const wrapper = mountOverview();
    await flushPromises();
    expect(wrapper.text()).toContain("OpenAI Compatible Embedding");

    await wrapper.get(".refresh-button").trigger("click");
    await flushPromises();

    expect(wrapper.text()).toContain("CONNECTION LOST");
  });
});
