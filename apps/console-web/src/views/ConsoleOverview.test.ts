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
  categories: ["embedding", "vectorstore"],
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
      id: "sqlite_vec",
      name: "sqlite-vec Vector Store",
      category: "vectorstore",
      status: "experimental",
      description: "Vector storage adapter.",
      config_schema: {},
      capabilities: ["search", "health"],
    },
  ],
  count: 2,
  active_modules: {},
};

const ragHealthPayload = {
  status: "ok",
  pipeline: {
    steps: ["retrieve", "rerank", "response"],
    retrieval: ["semantic", "keyword_fallback"],
    reranker_id: "passthrough_reranker",
  },
  embedding: {
    ok: true,
    model: "fake-embedding",
  },
  vector_store: {
    ok: true,
    vector_store_id: "sqlite_blob",
    db_path: "data/sqlite/rag-demo.db",
    chunks: 1,
    embeddings: 1,
  },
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

function jsonResponse(payload: unknown): Response {
  return new Response(JSON.stringify(payload), {
    status: 200,
    headers: { "Content-Type": "application/json" },
  });
}

function stubConsoleFetch(): void {
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string) => {
      if (url.endsWith("/health")) {
        return Promise.resolve(jsonResponse(healthPayload));
      }
      if (url.endsWith("/api/modules")) {
        return Promise.resolve(jsonResponse(modulesPayload));
      }
      if (url.endsWith("/api/rag/health")) {
        return Promise.resolve(jsonResponse(ragHealthPayload));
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

  it("shows backend health, modules, and the RAG admin panel", async () => {
    stubConsoleFetch();

    const wrapper = mountOverview();
    await flushPromises();
    await flushPromises();

    expect(wrapper.text()).toContain("OpenAI Compatible Embedding");
    expect(wrapper.text()).toContain("RAG admin panel");
    expect(wrapper.text()).toContain("alpha chunk memory");
    expect(wrapper.text()).toContain("passthrough_reranker");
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
      .mockResolvedValueOnce(jsonResponse(ragHealthPayload))
      .mockResolvedValueOnce(jsonResponse(chunksPayload))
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
