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

    expect(wrapper.text()).toContain("正在连接 Console API");
    expect(wrapper.text()).not.toContain("服务在线");
  });

  it("shows backend health, categories, modules and coming-soon state", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValueOnce(
          new Response(JSON.stringify(healthPayload), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        )
        .mockResolvedValueOnce(
          new Response(JSON.stringify(modulesPayload), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        ),
    );

    const wrapper = mountOverview();
    await flushPromises();

    expect(wrapper.text()).toContain("服务在线");
    expect(wrapper.text()).toContain("OpenAI Compatible Embedding");
    expect(wrapper.text()).toContain("敬请期待");
    expect(wrapper.text()).toContain("向量存储");
  });

  it("shows a retryable error when the backend is offline", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));

    const wrapper = mountOverview();
    await flushPromises();

    expect(wrapper.text()).toContain("Console API 无法连接");
    expect(wrapper.text()).toContain("重新连接");
  });

  it("switches to offline state when a refresh fails after initial success", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify(healthPayload), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify(modulesPayload), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      )
      .mockRejectedValue(new TypeError("Failed to fetch"));
    vi.stubGlobal("fetch", fetchMock);

    const wrapper = mountOverview();
    await flushPromises();
    expect(wrapper.text()).toContain("服务在线");

    await wrapper.get(".refresh-button").trigger("click");
    await flushPromises();

    expect(wrapper.text()).toContain("Console API 无法连接");
  });
});
