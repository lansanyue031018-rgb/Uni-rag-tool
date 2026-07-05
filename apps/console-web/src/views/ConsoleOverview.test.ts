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
  categories: ["embedding", "chunking", "vectorstore", "extraction", "agent_connector"],
  modules: [
    {
      id: "openai_compatible",
      name: "OpenAI Compatible Embedding",
      category: "embedding",
      status: "coming_soon",
      description: "远程嵌入适配器。",
      config_schema: {},
      capabilities: ["embed"],
    },
    {
      id: "fixed_length_chunker",
      name: "Fixed Length Chunker",
      category: "chunking",
      status: "experimental",
      description: "离线定长分块器。",
      config_schema: {},
      capabilities: ["chunk", "offline"],
    },
    {
      id: "sqlite_vec",
      name: "sqlite-vec Vector Store",
      category: "vectorstore",
      status: "experimental",
      description: "向量存储适配器。",
      config_schema: {},
      capabilities: ["search", "health"],
    },
    {
      id: "generic_mcp_connector",
      name: "Generic MCP Connector",
      category: "agent_connector",
      status: "experimental",
      description: "面向 Agent 的安全 MCP 连接器。",
      config_schema: {},
      capabilities: ["mcp", "agent_safe"],
    },
    {
      id: "graph_rag_store_sqlite",
      name: "Graph RAG SQLite Store",
      category: "vectorstore",
      status: "experimental",
      description: "独立保存图节点与图边的 SQLite 存储。",
      config_schema: {},
      capabilities: ["graph_store", "nodes", "edges"],
    },
    {
      id: "graph_extractor_llm",
      name: "Graph Extractor LLM",
      category: "extraction",
      status: "coming_soon",
      description: "基于 LLM 的预留图抽取模块。",
      config_schema: {},
      capabilities: ["llm", "coming_soon"],
    },
  ],
  count: 6,
  active_modules: {},
};

let activePipelineProfile = "vector_rag";

function pipelinesPayload() {
  const vectorStages = [
    {
      stage_id: "ingest",
      name: "Ingest",
      order: 10,
      description: "文本消息入库。",
      selected_module_id: "raw_message_ingest",
      modules: [
        {
          module_id: "raw_message_ingest",
          name: "Raw Message Ingest",
          status: "experimental",
          implementation_path: "veccore.pipelines.vector_rag.ingest_message",
          description: "写入原始消息。",
          capabilities: ["text"],
          compatible: true,
          disabled_reason: null,
          config_schema: {},
        },
      ],
    },
    {
      stage_id: "segmentation",
      name: "Segmentation",
      order: 20,
      description: "文本分块。",
      selected_module_id: "fixed_length_chunker",
      modules: [
        {
          module_id: "fixed_length_chunker",
          name: "Fixed Length Chunker",
          status: "experimental",
          implementation_path: "veccore.pipelines.vector_rag.fixed_length_chunk",
          description: "离线定长分块器。",
          capabilities: ["chunk", "offline"],
          compatible: true,
          disabled_reason: null,
          config_schema: {},
        },
      ],
    },
    {
      stage_id: "embedding",
      name: "Embedding",
      order: 40,
      description: "嵌入适配。",
      selected_module_id: "openai_compatible_embedding",
      modules: [
        {
          module_id: "openai_compatible_embedding",
          name: "OpenAI Compatible Embedding",
          status: "experimental",
          implementation_path: "veccore.pipelines.vector_rag.embed_chunks",
          description: "远程嵌入适配器。",
          capabilities: ["embed"],
          compatible: true,
          disabled_reason: null,
          config_schema: {},
        },
      ],
    },
    {
      stage_id: "store",
      name: "Store",
      order: 50,
      description: "向量存储。",
      selected_module_id: "sqlite_blob_vectorstore",
      modules: [
        {
          module_id: "sqlite_blob_vectorstore",
          name: "SQLite BLOB Vector Store",
          status: "experimental",
          implementation_path: "veccore.pipelines.vector_rag.store_chunks",
          description: "保存 chunk 与嵌入记录。",
          capabilities: ["sqlite", "vector"],
          compatible: true,
          disabled_reason: null,
          config_schema: {},
        },
      ],
    },
    {
      stage_id: "visualization",
      name: "Visualization",
      order: 80,
      description: "Chunk 血缘视图。",
      selected_module_id: "list_chunk_view",
      modules: [
        {
          module_id: "list_chunk_view",
          name: "Chunk Lineage View",
          status: "experimental",
          implementation_path: "veccore.pipelines.vector_rag.visualize_lineage",
          description: "显示 chunk 血缘。",
          capabilities: ["lineage"],
          compatible: true,
          disabled_reason: null,
          config_schema: {},
        },
      ],
    },
  ];
  const graphStages = [
    {
      stage_id: "ingest",
      name: "Ingest",
      order: 10,
      description: "结构化图导入。",
      selected_module_id: "csv_graph_importer",
      modules: [
        {
          module_id: "csv_graph_importer",
          name: "CSV Graph Importer",
          status: "experimental",
          implementation_path: "veccore.pipelines.graph_rag.import_csv",
          description: "导入 CSV 图表。",
          capabilities: ["csv"],
          compatible: true,
          disabled_reason: null,
          config_schema: {},
        },
        {
          module_id: "raw_message_ingest",
          name: "Raw Message Ingest",
          status: "experimental",
          implementation_path: "veccore.pipelines.vector_rag.ingest_message",
          description: "Vector RAG 入库流程。",
          capabilities: ["text"],
          compatible: false,
          disabled_reason: "Only compatible with Vector RAG; current profile is Graph RAG.",
          config_schema: {},
        },
      ],
    },
    {
      stage_id: "retrieval",
      name: "Retrieval",
      order: 60,
      description: "图检索浏览。",
      selected_module_id: "graph_node_edge_browser",
      modules: [
        {
          module_id: "graph_node_edge_browser",
          name: "Graph Node/Edge Browser",
          status: "experimental",
          implementation_path: "veccore.pipelines.graph_rag.browse_graph",
          description: "浏览图节点邻居。",
          capabilities: ["one_hop"],
          compatible: true,
          disabled_reason: null,
          config_schema: {},
        },
      ],
    },
    {
      stage_id: "visualization",
      name: "Visualization",
      order: 80,
      description: "图谱视图。",
      selected_module_id: "graph_knowledge_view",
      modules: [
        {
          module_id: "graph_knowledge_view",
          name: "Graph Knowledge View",
          status: "experimental",
          implementation_path: "veccore.pipelines.graph_rag.visualize_graph",
          description: "显示图节点与图边。",
          capabilities: ["graph"],
          compatible: true,
          disabled_reason: null,
          config_schema: {},
        },
      ],
    },
  ];
  return {
    ok: true,
    active_profile_id: activePipelineProfile,
    profiles: [
      {
        profile_id: "vector_rag",
        name: "Vector RAG",
        description: "文本 chunk 与向量检索。",
        active: activePipelineProfile === "vector_rag",
        surfaces: {
          ingest: { mode: "message_ingest" },
          memory: { mode: "chunk_lineage" },
        },
        stages: vectorStages,
      },
      {
        profile_id: "graph_rag",
        name: "Graph RAG",
        description: "节点与边的图检索流程。",
        active: activePipelineProfile === "graph_rag",
        surfaces: {
          ingest: { mode: "graph_structured_import" },
          search: { mode: "graph_retrieval_placeholder" },
          chunks: { mode: "node_edge_management" },
          memory: { mode: "graph_knowledge_view" },
        },
        stages: graphStages,
      },
    ],
  };
}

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
  count: 3,
  agent_exposed_tools: ["rag_health", "rag_ingest_message", "rag_search"],
  admin_only_capabilities: ["admin.chunk_management", "admin.eval_loop"],
  http_mcp: {
    enabled: true,
    endpoint_url: "http://127.0.0.1:8765/mcp",
    local_only_safe: true,
    host: "127.0.0.1",
    port: 8765,
    host_is_loopback: true,
    host_is_wildcard: false,
    host_is_lan_like: false,
    unauthenticated_warning: "当前 HTTP MCP 无认证，仅建议本机 127.0.0.1 使用，不建议公网暴露。",
    tools: ["rag_health", "rag_ingest_message", "rag_search"],
  },
  connectors: [
    {
      id: "generic_mcp_connector",
      name: "Generic MCP Connector",
      target_agent: "generic_mcp_client",
      transport_id: "mcp_stdio_transport",
      status: "stable",
      description: "面向本地 Agent 的标准 MCP stdio 连接器。",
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
      id: "unirag_http_mcp_connector",
      name: "UniRAG HTTP MCP Connector",
      target_agent: "codex_or_http_mcp_client",
      transport_id: "http_streamable_mcp_transport",
      status: "stable",
      description: "复用 Console API 端口的 HTTP MCP 连接器，适合常驻 HTTP MCP 客户端。",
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
      config_hint: [
        "url=http://127.0.0.1:8765/mcp",
        "enabled_tools=rag_health,rag_ingest_message,rag_search",
      ],
      response_policy: { on_unavailable: "return_message", on_timeout: "retry_http_request" },
    },
    {
      id: "openclaw_mcp_connector",
      name: "OpenClaw MCP Connector",
      target_agent: "openclaw",
      transport_id: "mcp_stdio_transport",
      status: "coming_soon",
      description: "OpenClaw 风格工具连接器，当前尚未启用。",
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
      dimension: 3,
    },
    retrieval: {
      id: "semantic_search",
      status: "ready",
    },
    rerank: {
      id: "passthrough_reranker",
      status: "ready",
    },
  },
  fallback: {
    enabled: true,
    retriever_id: "fallback_keyword_only",
  },
};

const graphHealthPayload = {
  status: "ok",
  store: {
    store_id: "graph_rag_store_sqlite",
    db_path: "data/sqlite/graph-rag.db",
    counts: {
      nodes: 2,
      edges: 1,
    },
    latest_embedding_job: null,
  },
};

const graphNodesPayload = {
  ok: true,
  count: 1,
  nodes: [
    {
      node_id: "person_ada",
      name: "Ada",
      type: "person",
      source: "manual",
      properties: {},
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:00Z",
    },
  ],
};

const graphEdgesPayload = {
  ok: true,
  count: 1,
  edges: [
    {
      edge_id: "edge_ada_unirag",
      source_node_id: "person_ada",
      target_node_id: "project_unirag",
      relation_type: "builds",
      confidence: 0.9,
      evidence: "Ada builds UniRAG.",
      source: "manual",
      properties: {},
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:00Z",
    },
  ],
};

const graphNodeDetailPayload = {
  ok: true,
  node: {
    ...graphNodesPayload.nodes[0],
    embeddings: [
      {
        embedding_id: "emb_person_ada",
        model_id: "test-embedding-model",
        dimension: 3,
        status: "active",
        created_at: "2026-01-01T00:00:00Z",
      },
    ],
  },
};

const graphNodeNeighborsPayload = {
  ok: true,
  node_id: "person_ada",
  incoming_edges: [],
  outgoing_edges: graphEdgesPayload.edges,
  neighbor_nodes: [],
  count: {
    incoming_edges: 0,
    outgoing_edges: 1,
    neighbor_nodes: 0,
  },
};

const emptyListPayload = { ok: true, items: [], count: 0, offset: 0, limit: 20, has_more: false, view_id: "list_chunk_view", message: "ok" };
const emptyGraphPayload = { ok: true, nodes: [], edges: [], count: { nodes: 0, edges: 0 }, offset: 0, limit: 20, has_more: false, view_id: "lineage_graph_view", message: "ok", status: "ok" };
const emptyAuditPayload = { ok: true, items: [] };

const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
  const url = typeof input === "string" ? input : input.toString();
  if (url.endsWith("/health")) {
    return Response.json(healthPayload);
  }
  if (url.endsWith("/api/modules")) {
    return Response.json(modulesPayload);
  }
  if (url.endsWith("/api/pipelines")) {
    return Response.json(pipelinesPayload());
  }
  if (url.endsWith("/api/runtime/config")) {
    if (init?.method === "PATCH") {
      return Response.json(runtimeConfigPayload);
    }
    return Response.json(runtimeConfigPayload);
  }
  if (url.endsWith("/api/interface/connectors")) {
    return Response.json(interfaceConnectorsPayload);
  }
  if (url.endsWith("/api/interface/capabilities")) {
    return Response.json(interfaceCapabilitiesPayload);
  }
  if (url.includes("/api/pipeline/memory?view=chunks")) {
    return Response.json({ ok: true, profile_id: activePipelineProfile, stage_id: "visualization", module_id: "list_chunk_view", implementation_path: "veccore.pipelines.vector_rag.visualize_lineage", output_kind: "visualization", data: emptyListPayload });
  }
  if (url.includes("/api/pipeline/memory?view=graph&node_id=person_ada")) {
    return Response.json({ ok: true, profile_id: activePipelineProfile, stage_id: "visualization", module_id: "graph_knowledge_view", implementation_path: "veccore.pipelines.graph_rag.visualize_graph", output_kind: "visualization", data: graphNodeNeighborsPayload });
  }
  if (url.includes("/api/pipeline/memory?view=graph")) {
    return Response.json({ ok: true, profile_id: activePipelineProfile, stage_id: "visualization", module_id: "graph_knowledge_view", implementation_path: "veccore.pipelines.graph_rag.visualize_graph", output_kind: "visualization", data: emptyGraphPayload });
  }
  if (url.endsWith("/api/audit/logs")) {
    return Response.json(emptyAuditPayload);
  }
  if (url.endsWith("/api/graph-rag/health")) {
    return Response.json(graphHealthPayload);
  }
  if (url.includes("/api/pipeline/manage?resource=node&node_id=person_ada")) {
    return Response.json({ ok: true, profile_id: activePipelineProfile, stage_id: "manage", module_id: "graph_node_edge_browser", implementation_path: "veccore.pipelines.graph_rag.browse_graph", output_kind: "node", data: graphNodeDetailPayload });
  }
  if (
    url.includes("/api/pipeline/manage?resource=nodes")
  ) {
    return Response.json({ ok: true, profile_id: activePipelineProfile, stage_id: "manage", module_id: "graph_node_edge_browser", implementation_path: "veccore.pipelines.graph_rag.browse_graph", output_kind: "nodes", data: graphNodesPayload });
  }
  if (url.endsWith("/api/graph-rag/nodes") || url.endsWith("/api/graph/nodes")) {
    return Response.json(graphNodesPayload);
  }
  if (
    url.includes("/api/pipeline/manage?resource=edges")
  ) {
    return Response.json({ ok: true, profile_id: activePipelineProfile, stage_id: "manage", module_id: "graph_node_edge_browser", implementation_path: "veccore.pipelines.graph_rag.browse_graph", output_kind: "edges", data: graphEdgesPayload });
  }
  if (url.endsWith("/api/graph-rag/edges") || url.endsWith("/api/graph/edges")) {
    return Response.json(graphEdgesPayload);
  }
  if (url.endsWith("/api/rag/health")) {
    return Response.json(ragHealthPayload);
  }
  if (url.endsWith("/api/pipelines/active") && init?.method === "PATCH") {
    const body = init.body ? JSON.parse(String(init.body)) : {};
    activePipelineProfile = body.profile_id ?? activePipelineProfile;
    const payload = pipelinesPayload();
    const activeProfile = payload.profiles.find((profile) => profile.profile_id === activePipelineProfile) ?? payload.profiles[0];
    return Response.json({
      ok: true,
      active_profile_id: activePipelineProfile,
      active_profile: activeProfile,
      persisted: true,
      restart_required: false,
    });
  }
  return Response.json({ ok: true });
});

describe("ConsoleOverview", () => {
  afterEach(() => {
    fetchMock.mockClear();
    activePipelineProfile = "vector_rag";
    document.body.innerHTML = "";
  });

  it("renders Chinese module descriptions in overview cards", async () => {
    vi.stubGlobal("fetch", fetchMock);

    const wrapper = mount(ConsoleOverview, {
      global: {
        plugins: [
          createPinia(),
          [VueQueryPlugin, { queryClient: new QueryClient() }],
        ],
      },
    });

    await flushPromises();

    expect(wrapper.text()).toContain("远程嵌入适配器。");
    expect(wrapper.text()).toContain("离线定长分块器。");
    expect(modulesPayload.modules.some((module) => module.description === "面向 Agent 的安全 MCP 连接器。")).toBe(true);
  });

  it("switches pipeline cards to Chinese graph descriptions", async () => {
    vi.stubGlobal("fetch", fetchMock);

    const wrapper = mount(ConsoleOverview, {
      global: {
        plugins: [
          createPinia(),
          [VueQueryPlugin, { queryClient: new QueryClient() }],
        ],
      },
    });

    await flushPromises();

    const graphButton = wrapper.findAll("button").find((button) => button.text() === "Graph RAG");
    expect(graphButton).toBeTruthy();
    await graphButton!.trigger("click");
    await flushPromises();

    expect(wrapper.text()).toContain("结构化图导入。");
    expect(pipelinesPayload().profiles.find((profile) => profile.profile_id === "graph_rag")?.description).toBe("节点与边的图检索流程。");
    expect(wrapper.text()).toContain("浏览图节点邻居。");
  });

  it("opens graph node details in a dialog from memory map", async () => {
    vi.stubGlobal("fetch", fetchMock);

    const wrapper = mount(ConsoleOverview, {
      attachTo: document.body,
      global: {
        plugins: [
          createPinia(),
          [VueQueryPlugin, { queryClient: new QueryClient() }],
        ],
      },
    });

    await flushPromises();

    const graphButton = wrapper.findAll("button").find((button) => button.text() === "Graph RAG");
    expect(graphButton).toBeTruthy();
    await graphButton!.trigger("click");
    await flushPromises();

    (wrapper.vm as unknown as { activeSection: string }).activeSection = "memory";
    await flushPromises();

    const adaButton = wrapper.findAll("button").find((button) => button.text().includes("Ada"));
    expect(adaButton).toBeTruthy();
    await adaButton!.trigger("click");
    await flushPromises();

    expect(document.body.querySelector(".el-dialog")).toBeTruthy();
    expect(document.body.textContent).toContain("person_ada");

    wrapper.unmount();
  });
});
