<script setup lang="ts">
import { useQuery } from "@tanstack/vue-query";
import { ElButton, ElSkeleton, ElTag } from "element-plus";
import { computed } from "vue";

import {
  fetchConsoleHealth,
  fetchInterfaceCapabilities,
  fetchInterfaceConnectors,
  fetchModules,
  fetchVisualizationChunks,
  fetchVisualizationGraph,
} from "../api/console";
import type {
  InterfaceConnector,
  ModuleInfo,
  ModuleStatus,
  VisualizationChunkItem,
} from "../api/types";
import { runtimeConfig } from "../config/runtime";
import { useConsoleStore } from "../stores/console";
import { hasConsoleConnectionError } from "./console-state";
import RagDebugPanel from "./RagDebugPanel.vue";

const consoleStore = useConsoleStore();

const healthQuery = useQuery({
  queryKey: ["console-health", runtimeConfig.apiBaseUrl],
  queryFn: () => fetchConsoleHealth(runtimeConfig.apiBaseUrl),
  refetchInterval: 15_000,
});

const modulesQuery = useQuery({
  queryKey: ["console-modules", runtimeConfig.apiBaseUrl],
  queryFn: () => fetchModules(runtimeConfig.apiBaseUrl),
});

const interfaceConnectorsQuery = useQuery({
  queryKey: ["interface-connectors", runtimeConfig.apiBaseUrl],
  queryFn: () => fetchInterfaceConnectors(runtimeConfig.apiBaseUrl),
});

const interfaceCapabilitiesQuery = useQuery({
  queryKey: ["interface-capabilities", runtimeConfig.apiBaseUrl],
  queryFn: () => fetchInterfaceCapabilities(runtimeConfig.apiBaseUrl),
});

const visualizationChunksQuery = useQuery({
  queryKey: ["visualization-chunks", runtimeConfig.apiBaseUrl],
  queryFn: () => fetchVisualizationChunks(runtimeConfig.apiBaseUrl),
});

const visualizationGraphQuery = useQuery({
  queryKey: ["visualization-graph", runtimeConfig.apiBaseUrl],
  queryFn: () => fetchVisualizationGraph(runtimeConfig.apiBaseUrl),
});

const categoryLabels: Record<string, string> = {
  all: "全部模块",
  embedding: "嵌入模型",
  vectorstore: "向量存储",
  retrieval: "召回策略",
  evaluation: "评估模块",
  visualization: "可视化",
};

const statusLabels: Record<ModuleStatus, string> = {
  stable: "稳定",
  experimental: "实验性",
  coming_soon: "敬请期待",
  disabled: "已停用",
};

const categories = computed(() => [
  "all",
  ...(modulesQuery.data.value?.categories ?? []),
]);

const filteredModules = computed(() => {
  const modules = modulesQuery.data.value?.modules ?? [];
  if (consoleStore.selectedCategory === "all") {
    return modules;
  }
  return modules.filter(
    (module) => module.category === consoleStore.selectedCategory,
  );
});

const isOffline = computed(
  () =>
    hasConsoleConnectionError({
      healthError: healthQuery.error.value,
      modulesError: modulesQuery.error.value,
      healthFailureCount: healthQuery.failureCount.value,
      modulesFailureCount: modulesQuery.failureCount.value,
    }),
);

const isConnecting = computed(
  () =>
    !isOffline.value &&
    (healthQuery.data.value === undefined ||
      modulesQuery.data.value === undefined ||
      interfaceConnectorsQuery.data.value === undefined ||
      interfaceCapabilitiesQuery.data.value === undefined),
);

const endpointLabel = computed(
  () => runtimeConfig.apiBaseUrl || "Vite 同源代理",
);

function categoryLabel(category: string): string {
  return categoryLabels[category] ?? category;
}

function statusLabel(status: ModuleStatus): string {
  return statusLabels[status];
}

function moduleInitial(module: ModuleInfo): string {
  return module.name.trim().charAt(0).toUpperCase() || "M";
}

function connectorInitial(connector: InterfaceConnector): string {
  return connector.name.trim().charAt(0).toUpperCase() || "C";
}

function lineageLabel(item: VisualizationChunkItem): string {
  return item.lineage.length > 0 ? item.lineage.join(" -> ") : item.chunk_id;
}

function retryAll(): void {
  void healthQuery.refetch();
  void modulesQuery.refetch();
  void interfaceConnectorsQuery.refetch();
  void interfaceCapabilitiesQuery.refetch();
  void visualizationChunksQuery.refetch();
  void visualizationGraphQuery.refetch();
}
</script>

<template>
  <div class="console-shell">
    <aside class="sidebar">
      <div class="brand">
        <div class="brand-mark">U</div>
        <div>
          <strong>UniRAG</strong>
          <span>Control Plane</span>
        </div>
      </div>

      <nav class="primary-nav" aria-label="主导航">
        <a class="nav-item active" href="#/">
          <span class="nav-icon">01</span>
          系统总览
        </a>
        <span class="nav-item disabled">
          <span class="nav-icon">02</span>
          召回测试
          <small>后续阶段</small>
        </span>
        <span class="nav-item disabled">
          <span class="nav-icon">03</span>
          数据治理
          <small>后续阶段</small>
        </span>
      </nav>

      <div class="sidebar-footer">
        <span class="eyebrow">运行环境</span>
        <strong>{{ runtimeConfig.runtime === "electron" ? "Desktop" : "Browser" }}</strong>
        <code>{{ endpointLabel }}</code>
      </div>
    </aside>

    <main class="workspace">
      <header class="topbar">
        <div>
          <span class="eyebrow">RAG MODULE REGISTRY</span>
          <h1>模块控制台</h1>
          <p>观察服务状态，并确认后续可切换模块的注册情况。</p>
        </div>
        <ElButton class="refresh-button" :loading="healthQuery.isFetching.value || modulesQuery.isFetching.value" @click="retryAll">
          刷新状态
        </ElButton>
      </header>

      <section v-if="isOffline" class="offline-panel" aria-live="polite">
        <div class="offline-icon">!</div>
        <div>
          <span class="eyebrow">CONNECTION LOST</span>
          <h2>Console API 无法连接</h2>
          <p>
            请确认 FastAPI 服务已启动。当前目标：
            <code>{{ endpointLabel }}</code>
          </p>
        </div>
        <ElButton type="primary" @click="retryAll">重新连接</ElButton>
      </section>

      <section v-else-if="isConnecting" class="offline-panel connecting-panel" aria-live="polite">
        <div class="offline-icon">...</div>
        <div>
          <span class="eyebrow">CONNECTING</span>
          <h2>正在连接 Console API</h2>
          <p>
            正在读取健康状态和模块注册表。当前目标：
            <code>{{ endpointLabel }}</code>
          </p>
        </div>
      </section>

      <template v-else>
        <section class="metrics-grid">
          <article class="metric-card health-card">
            <div class="metric-head">
              <span>服务状态</span>
              <span class="status-dot" />
            </div>
            <strong>服务在线</strong>
            <p>Console API 正常响应</p>
          </article>
          <article class="metric-card">
            <div class="metric-head">
              <span>注册模块</span>
              <span class="metric-index">01</span>
            </div>
            <strong>{{ healthQuery.data.value?.registry.count ?? 0 }}</strong>
            <p>跨 {{ healthQuery.data.value?.registry.categories.length ?? 0 }} 个分类</p>
          </article>
          <article class="metric-card">
            <div class="metric-head">
              <span>已激活</span>
              <span class="metric-index">02</span>
            </div>
            <strong>{{ Object.keys(healthQuery.data.value?.active_modules ?? {}).length }}</strong>
            <p>Phase 1 配置仅保存在进程内</p>
          </article>
          <article class="metric-card accent-card">
            <div class="metric-head">
              <span>下一里程碑</span>
              <span class="metric-index">1.5</span>
            </div>
            <strong>Console Shell</strong>
            <p>为桌面端和调试业务建立前端入口</p>
          </article>
        </section>

        <section class="interface-section">
          <div class="section-heading">
            <div>
              <span class="eyebrow">INTERFACE GATEWAY</span>
              <h2>Agent connectors</h2>
            </div>
            <span class="module-summary">
              active: {{ interfaceConnectorsQuery.data.value?.active_connector ?? "loading" }}
            </span>
          </div>

          <div class="interface-summary-grid">
            <article class="interface-summary-card">
              <span>Agent-facing MCP tools</span>
              <div class="capability-list">
                <span
                  v-for="tool in interfaceConnectorsQuery.data.value?.agent_exposed_tools ?? []"
                  :key="tool"
                >
                  {{ tool }}
                </span>
              </div>
            </article>
            <article class="interface-summary-card">
              <span>WebUI/admin only</span>
              <div class="capability-list">
                <span
                  v-for="capability in interfaceCapabilitiesQuery.data.value?.webui_admin_only ?? []"
                  :key="capability"
                >
                  {{ capability }}
                </span>
              </div>
            </article>
          </div>

          <div class="connector-grid">
            <article
              v-for="connector in interfaceConnectorsQuery.data.value?.connectors ?? []"
              :key="connector.id"
              class="connector-card"
              :class="`status-${connector.status}`"
            >
              <div class="module-card-head">
                <div class="module-avatar">{{ connectorInitial(connector) }}</div>
                <ElTag
                  :type="connector.status === 'experimental' ? 'warning' : 'info'"
                  effect="plain"
                  round
                >
                  {{ statusLabel(connector.status) }}
                </ElTag>
              </div>
              <span class="module-category">{{ connector.target_agent }}</span>
              <h3>{{ connector.name }}</h3>
              <code>{{ connector.id }}</code>
              <p>{{ connector.description }}</p>
              <div class="connector-meta">
                <span>transport: {{ connector.transport_id }}</span>
                <span>admin: {{ connector.permissions.admin ? "enabled" : "blocked" }}</span>
                <span>debug: {{ connector.permissions.debug_search ? "enabled" : "blocked" }}</span>
              </div>
              <div class="capability-list">
                <span v-for="tool in connector.exposed_tools" :key="tool">
                  {{ tool }}
                </span>
                <span v-if="connector.exposed_tools.length === 0">
                  no agent tools exposed
                </span>
              </div>
            </article>
          </div>
        </section>

        <section class="memory-map-section">
          <div class="section-heading">
            <div>
              <span class="eyebrow">VISUALIZATION ENGINE</span>
              <h2>Memory Map</h2>
            </div>
            <span class="module-summary">
              {{ visualizationChunksQuery.data.value?.count ?? 0 }} chunks /
              {{ visualizationGraphQuery.data.value?.count.nodes ?? 0 }} nodes
            </span>
          </div>

          <div class="memory-map-grid">
            <article class="memory-map-card">
              <span>Chunk status</span>
              <strong>{{ visualizationChunksQuery.data.value?.view_id ?? "list_chunk_view" }}</strong>
              <p>{{ visualizationChunksQuery.data.value?.message ?? "Loading memory list view" }}</p>
              <div class="capability-list">
                <span
                  v-for="item in (visualizationChunksQuery.data.value?.items ?? []).slice(0, 6)"
                  :key="item.chunk_id"
                >
                  {{ item.status }} / {{ item.embedding_status.embedded_count }} embedded /
                  {{ item.embedding_status.stale_count }} stale
                </span>
              </div>
            </article>

            <article class="memory-map-card">
              <span>Lineage graph</span>
              <strong>{{ visualizationGraphQuery.data.value?.view_id ?? "graph_knowledge_view" }}</strong>
              <p>{{ visualizationGraphQuery.data.value?.message ?? "Loading minimal graph view" }}</p>
              <div class="connector-meta">
                <span>nodes: {{ visualizationGraphQuery.data.value?.count.nodes ?? 0 }}</span>
                <span>edges: {{ visualizationGraphQuery.data.value?.count.edges ?? 0 }}</span>
                <span>status: {{ visualizationGraphQuery.data.value?.status ?? "loading" }}</span>
              </div>
            </article>
          </div>

          <div class="memory-lineage-list">
            <article
              v-for="item in (visualizationChunksQuery.data.value?.items ?? []).slice(0, 5)"
              :key="item.chunk_id"
              class="memory-lineage-card"
            >
              <div>
                <span class="module-category">{{ item.raw_message.source ?? "unknown_source" }}</span>
                <h3>{{ item.content_preview }}</h3>
                <code>{{ lineageLabel(item) }}</code>
              </div>
              <div class="connector-meta">
                <span>raw: {{ item.raw_message_id ?? "none" }}</span>
                <span>doc: {{ item.document_id }}</span>
                <span>chunk: {{ item.chunk_id }}</span>
                <span>embeddings: {{ item.embedding_status.embedding_count }}</span>
              </div>
            </article>
            <p
              v-if="(visualizationChunksQuery.data.value?.items ?? []).length === 0"
              class="empty-state"
            >
              No chunks yet. Ingest a message in the RAG admin panel to populate
              the memory map.
            </p>
          </div>
        </section>

        <section class="module-section">
          <div class="section-heading">
            <div>
              <span class="eyebrow">AVAILABLE CAPABILITIES</span>
              <h2>模块目录</h2>
            </div>
            <span class="module-summary">
              显示 {{ filteredModules.length }} / {{ modulesQuery.data.value?.count ?? 0 }}
            </span>
          </div>

          <div class="category-tabs" role="tablist" aria-label="模块分类">
            <button
              v-for="category in categories"
              :key="category"
              type="button"
              :class="{ active: consoleStore.selectedCategory === category }"
              @click="consoleStore.selectCategory(category)"
            >
              {{ categoryLabel(category) }}
            </button>
          </div>

          <div v-if="modulesQuery.isLoading.value" class="module-grid">
            <ElSkeleton v-for="index in 6" :key="index" animated class="module-card skeleton-card" />
          </div>

          <div v-else class="module-grid">
            <article
              v-for="module in filteredModules"
              :key="module.id"
              class="module-card"
              :class="`status-${module.status}`"
            >
              <div class="module-card-head">
                <div class="module-avatar">{{ moduleInitial(module) }}</div>
                <ElTag
                  :type="module.status === 'experimental' ? 'warning' : 'info'"
                  effect="plain"
                  round
                >
                  {{ statusLabel(module.status) }}
                </ElTag>
              </div>
              <span class="module-category">{{ categoryLabel(module.category) }}</span>
              <h3>{{ module.name }}</h3>
              <code>{{ module.id }}</code>
              <p>{{ module.description }}</p>
              <div class="capability-list">
                <span v-for="capability in module.capabilities" :key="capability">
                  {{ capability }}
                </span>
              </div>
              <button
                class="module-action"
                type="button"
                :disabled="module.status === 'coming_soon' || module.status === 'disabled'"
              >
                {{ module.status === "coming_soon" ? "敬请期待" : "查看配置" }}
              </button>
            </article>
          </div>
        </section>

        <RagDebugPanel />
      </template>
    </main>
  </div>
</template>
