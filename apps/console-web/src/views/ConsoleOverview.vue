<script setup lang="ts">
import { useQuery } from "@tanstack/vue-query";
import { ElButton, ElSkeleton, ElTag } from "element-plus";
import { computed, ref } from "vue";

import {
  fetchAuditLogs,
  fetchConsoleHealth,
  fetchGraphEdges,
  fetchGraphNode,
  fetchGraphNodeNeighbors,
  fetchGraphNodes,
  fetchGraphRagHealth,
  fetchInterfaceCapabilities,
  fetchInterfaceConnectors,
  fetchModules,
  fetchPipelines,
  fetchRuntimeConfig,
  fetchVisualizationChunks,
  fetchVisualizationGraph,
  importCsvGraph,
  importStructuredGraph,
  updateActiveStageModule,
  updateActivePipeline,
  updateRuntimeConfig,
} from "../api/console";
import type {
  InterfaceConnector,
  ModuleInfo,
  ModuleStatus,
  GraphNode,
  GraphNodeNeighborsResponse,
  PipelineProfile,
  PipelineStageModule,
  RuntimeConfigField,
  VisualizationChunkItem,
  StructuredGraphImportPayload,
} from "../api/types";
import { runtimeConfig } from "../config/runtime";
import { useConsoleStore } from "../stores/console";
import { hasConsoleConnectionError } from "./console-state";
import RagDebugPanel from "./RagDebugPanel.vue";

type SectionId =
  | "overview"
  | "ingest"
  | "search"
  | "chunks"
  | "reindex"
  | "eval"
  | "memory"
  | "interface"
  | "audit";

type ModuleCard = ModuleInfo & {
  stage_id: string;
  stage_name: string;
  selected: boolean;
};

const consoleStore = useConsoleStore();
const activeSection = ref<SectionId>("overview");
const selectedConfigModule = ref<ModuleInfo | null>(null);
const isConfigDialogOpen = ref(false);
const configDraft = ref<Record<string, string>>({});
const configSaveMessage = ref("");
const sampleNodesCsv = `node_id,name,type,properties_json
person_ada,Ada Lovelace,person,"{""role"":""mathematician"",""country"":""UK""}"
project_unirag,UniRAG Local Tool,project,"{""domain"":""local-rag"",""stage"":""graph-rag-phase-2""}"
concept_graph_rag,Graph RAG,concept,"{""description"":""nodes and edges stored separately from ordinary RAG chunks""}"`;
const sampleEdgesCsv = `edge_id,source_node_id,target_node_id,relation_type,evidence,confidence,properties_json
edge_ada_unirag,person_ada,project_unirag,contributes_to,Ada contributes graph reasoning examples to UniRAG.,0.92,"{""source_type"":""sample""}"
edge_unirag_graph,project_unirag,concept_graph_rag,implements,UniRAG stores graph nodes and graph edges in an independent SQLite database.,0.88,"{""source_type"":""sample""}"
edge_ada_graph,person_ada,concept_graph_rag,studies,Ada studies graph-based retrieval workflows.,0.74,"{""source_type"":""sample""}"`;
const graphNodesCsvDraft = ref(sampleNodesCsv);
const graphEdgesCsvDraft = ref(sampleEdgesCsv);
const graphCsvImportMessage = ref("");
const graphCsvImportErrors = ref<Array<{ line: number; field: string; message: string }>>([]);
const selectedGraphNode = ref<GraphNode | null>(null);
const selectedGraphNeighbors = ref<GraphNodeNeighborsResponse | null>(null);
const graphBrowseMessage = ref("");
const graphImportDraft = ref(`{
  "source": "manual-structured-import",
  "nodes": [
    { "node_id": "person_ada", "name": "Ada", "type": "person" },
    { "node_id": "project_unirag", "name": "UniRAG", "type": "project" }
  ],
  "edges": [
    {
      "edge_id": "edge_ada_unirag",
      "source_node_id": "person_ada",
      "target_node_id": "project_unirag",
      "relation_type": "builds",
      "evidence": "Ada builds UniRAG.",
      "confidence": 0.9
    }
  ]
}`);
const graphImportMessage = ref("");
const memoryPage = ref(1);
const memoryPageSize = 20;
const memoryOffset = computed(() => (memoryPage.value - 1) * memoryPageSize);
const ragSection = computed(() =>
  ["ingest", "search", "chunks", "reindex", "eval"].includes(activeSection.value)
    ? (activeSection.value as "ingest" | "search" | "chunks" | "reindex" | "eval")
    : undefined,
);

const sections: Array<{ id: SectionId; label: string; hint: string }> = [
  { id: "overview", label: "System Overview", hint: "profiles and modules" },
  { id: "ingest", label: "Ingest", hint: "profile-aware input" },
  { id: "search", label: "Search Test", hint: "retrieval surface" },
  { id: "chunks", label: "Manage", hint: "chunks or nodes" },
  { id: "reindex", label: "Reindex", hint: "embedding jobs" },
  { id: "eval", label: "Eval", hint: "quality loop" },
  { id: "memory", label: "Memory Map", hint: "lineage or graph" },
  { id: "interface", label: "Interface / MCP", hint: "agent boundary" },
  { id: "audit", label: "Audit Log", hint: "admin audit" },
]

const healthQuery = useQuery({
  queryKey: ["console-health", runtimeConfig.apiBaseUrl],
  queryFn: () => fetchConsoleHealth(runtimeConfig.apiBaseUrl),
  refetchInterval: 15_000,
});

const modulesQuery = useQuery({
  queryKey: ["console-modules", runtimeConfig.apiBaseUrl],
  queryFn: () => fetchModules(runtimeConfig.apiBaseUrl),
});

const pipelinesQuery = useQuery({
  queryKey: ["console-pipelines", runtimeConfig.apiBaseUrl],
  queryFn: () => fetchPipelines(runtimeConfig.apiBaseUrl),
});

const runtimeConfigQuery = useQuery({
  queryKey: ["runtime-config", runtimeConfig.apiBaseUrl],
  queryFn: () => fetchRuntimeConfig(runtimeConfig.apiBaseUrl),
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
  queryKey: computed(() => [
    "visualization-chunks",
    runtimeConfig.apiBaseUrl,
    memoryPage.value,
  ]),
  queryFn: () =>
    fetchVisualizationChunks(
      runtimeConfig.apiBaseUrl,
      memoryPageSize,
      memoryOffset.value,
    ),
  enabled: computed(
    () => pipelinesQuery.data.value?.active_profile_id === "vector_rag",
  ),
});

const visualizationGraphQuery = useQuery({
  queryKey: computed(() => [
    "visualization-graph",
    runtimeConfig.apiBaseUrl,
    memoryPage.value,
  ]),
  queryFn: () =>
    fetchVisualizationGraph(
      runtimeConfig.apiBaseUrl,
      memoryPageSize,
      memoryOffset.value,
    ),
  enabled: computed(
    () => pipelinesQuery.data.value?.active_profile_id === "vector_rag",
  ),
});

const auditLogsQuery = useQuery({
  queryKey: ["audit-logs", runtimeConfig.apiBaseUrl],
  queryFn: () => fetchAuditLogs(runtimeConfig.apiBaseUrl),
  refetchInterval: 15_000,
});

const graphHealthQuery = useQuery({
  queryKey: ["graph-rag-health", runtimeConfig.apiBaseUrl],
  queryFn: () => fetchGraphRagHealth(runtimeConfig.apiBaseUrl),
  enabled: computed(
    () => pipelinesQuery.data.value?.active_profile_id === "graph_rag",
  ),
});

const graphNodesQuery = useQuery({
  queryKey: ["graph-rag-nodes", runtimeConfig.apiBaseUrl],
  queryFn: () => fetchGraphNodes(runtimeConfig.apiBaseUrl),
  enabled: computed(
    () => pipelinesQuery.data.value?.active_profile_id === "graph_rag",
  ),
});

const graphEdgesQuery = useQuery({
  queryKey: ["graph-rag-edges", runtimeConfig.apiBaseUrl],
  queryFn: () => fetchGraphEdges(runtimeConfig.apiBaseUrl),
  enabled: computed(
    () => pipelinesQuery.data.value?.active_profile_id === "graph_rag",
  ),
});

const categoryLabels: Record<string, string> = {
  all: "全部模块",
  embedding: "嵌入模型",
  chunking: "分块模块",
  vectorstore: "向量存储",
  retrieval: "召回策略",
  rerank: "重排节点",
  evaluation: "评估模块",
  visualization: "可视化",
  extraction: "抽取模块",
  agent_connector: "Agent 接入",
  transport_adapter: "传输适配",
};

const statusLabels: Record<ModuleStatus, string> = {
  stable: "稳定",
  experimental: "实验可用",
  coming_soon: "敬请期待",
  disabled: "已停用",
};

const isOffline = computed(() =>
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
      pipelinesQuery.data.value === undefined ||
      interfaceConnectorsQuery.data.value === undefined ||
      interfaceCapabilitiesQuery.data.value === undefined),
);

const endpointLabel = computed(
  () => runtimeConfig.apiBaseUrl || "Vite 同源代理",
);

const activePipeline = computed<PipelineProfile | undefined>(() =>
  pipelinesQuery.data.value?.profiles.find((profile) => profile.active),
);

const activePipelineId = computed(
  () =>
    activePipeline.value?.profile_id ??
    pipelinesQuery.data.value?.active_profile_id ??
    "vector_rag",
);

const isGraphPipeline = computed(() => activePipelineId.value === "graph_rag");

function categoryForStage(stageId: string): string {
  if (stageId === "segmentation") {
    return "chunking";
  }
  if (stageId === "store") {
    return "vectorstore";
  }
  if (stageId === "eval") {
    return "evaluation";
  }
  return stageId;
}

function moduleCardFromStageModule(
  module: PipelineStageModule,
  stageId: string,
  stageName: string,
  selectedModuleId: string,
): ModuleCard {
  return {
    id: module.module_id,
    name: module.name,
    category: categoryForStage(stageId),
    status: module.status,
    description: module.description,
    config_schema: module.config_schema,
    capabilities: module.capabilities,
    stage_id: stageId,
    stage_name: stageName,
    selected: module.module_id === selectedModuleId,
  };
}

const compatibleStageModules = computed(
  () =>
    activePipeline.value?.stages.flatMap((stage) =>
      stage.modules
        .filter((module) => module.compatible)
        .map((module) => ({
          ...module,
          stage_id: stage.stage_id,
          stage_name: stage.name,
          selected: module.module_id === stage.selected_module_id,
        })),
    ) ?? [],
);

const visiblePipelineModules = computed<ModuleCard[]>(
  () =>
    activePipeline.value?.stages.flatMap((stage) =>
      stage.modules
        .filter((module) => module.compatible)
        .map((module) =>
          moduleCardFromStageModule(
            module,
            stage.stage_id,
            stage.name,
            stage.selected_module_id,
          ),
        ),
    ) ?? [],
);

const categories = computed(() => [
  "all",
  ...Array.from(new Set(visiblePipelineModules.value.map((module) => module.category))).sort(),
]);

const filteredModules = computed(() => {
  if (consoleStore.selectedCategory === "all") {
    return visiblePipelineModules.value;
  }
  return visiblePipelineModules.value.filter(
    (module) => module.category === consoleStore.selectedCategory,
  );
});

const selectedConfigFields = computed<RuntimeConfigField[]>(() => {
  const moduleId = selectedConfigModule.value?.id;
  if (!moduleId) {
    return [];
  }
  return (runtimeConfigQuery.data.value?.fields ?? []).filter((field) =>
    field.module_ids.includes(moduleId),
  );
});

const selectedConfigTitle = computed(() =>
  selectedConfigModule.value
    ? `${selectedConfigModule.value.name} runtime config`
    : "Runtime config",
);

function categoryLabel(category: string): string {
  return categoryLabels[category] ?? category;
}

function statusLabel(status: ModuleStatus): string {
  return statusLabels[status];
}

function stageForRagSection(section: string): string {
  if (section === "search") {
    return "retrieval";
  }
  if (section === "chunks") {
    return "store";
  }
  if (section === "reindex") {
    return "embedding";
  }
  return section;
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

function openModuleConfig(module: ModuleInfo): void {
  selectedConfigModule.value = module;
  isConfigDialogOpen.value = true;
  configSaveMessage.value = "";
  configDraft.value = Object.fromEntries(
    (runtimeConfigQuery.data.value?.fields ?? [])
      .filter((field) => field.module_ids.includes(module.id))
      .map((field) => [field.name, field.sensitive ? "" : field.value]),
  );
}

function isModuleActivatable(module: ModuleCard): boolean {
  return !module.selected && module.status !== "coming_soon" && module.status !== "disabled";
}

async function activatePipelineModule(module: ModuleCard): Promise<void> {
  if (!isModuleActivatable(module)) {
    return;
  }
  await updateActiveStageModule(
    runtimeConfig.apiBaseUrl,
    module.stage_id,
    module.id,
  );
  await pipelinesQuery.refetch();
}

function updateConfigDraft(name: string, event: Event): void {
  configDraft.value = {
    ...configDraft.value,
    [name]: (event.target as HTMLInputElement).value,
  };
}

async function saveModuleConfig(): Promise<void> {
  const values = Object.fromEntries(
    Object.entries(configDraft.value).filter(([, value]) => value.trim() !== ""),
  );
  await updateRuntimeConfig(runtimeConfig.apiBaseUrl, values);
  await runtimeConfigQuery.refetch();
  configSaveMessage.value =
    "Config saved. Restart the desktop backend to apply changes.";
}

function retryAll(): void {
  void healthQuery.refetch();
  void modulesQuery.refetch();
  void pipelinesQuery.refetch();
  void runtimeConfigQuery.refetch();
  void interfaceConnectorsQuery.refetch();
  void interfaceCapabilitiesQuery.refetch();
  void visualizationChunksQuery.refetch();
  void visualizationGraphQuery.refetch();
  void auditLogsQuery.refetch();
  void graphHealthQuery.refetch();
  void graphNodesQuery.refetch();
  void graphEdgesQuery.refetch();
}

async function switchPipeline(profileId: string): Promise<void> {
  await updateActivePipeline(runtimeConfig.apiBaseUrl, profileId);
  selectedGraphNode.value = null;
  selectedGraphNeighbors.value = null;
  memoryPage.value = 1;
  await pipelinesQuery.refetch();
  await healthQuery.refetch();
  await runtimeConfigQuery.refetch();
  if (profileId === "graph_rag") {
    await refreshGraphViews();
  } else {
    refreshRagViews();
  }
}

function refreshRagViews(): void {
  void healthQuery.refetch();
  void visualizationChunksQuery.refetch();
  void visualizationGraphQuery.refetch();
  void auditLogsQuery.refetch();
}

function previousMemoryPage(): void {
  memoryPage.value = Math.max(1, memoryPage.value - 1);
}

function nextMemoryPage(): void {
  if (visualizationChunksQuery.data.value?.has_more) {
    memoryPage.value += 1;
  }
}

function fillGraphCsvExample(): void {
  graphNodesCsvDraft.value = sampleNodesCsv;
  graphEdgesCsvDraft.value = sampleEdgesCsv;
  graphCsvImportMessage.value = "Sample CSV loaded.";
  graphCsvImportErrors.value = [];
}

async function refreshGraphViews(): Promise<void> {
  await graphHealthQuery.refetch();
  await graphNodesQuery.refetch();
  await graphEdgesQuery.refetch();
  if (selectedGraphNode.value) {
    await selectGraphNode(selectedGraphNode.value.node_id);
  }
}

async function submitCsvGraphImport(): Promise<void> {
  graphCsvImportMessage.value = "";
  graphCsvImportErrors.value = [];
  const result = await importCsvGraph(runtimeConfig.apiBaseUrl, {
    source: "webui-csv-import",
    nodes_csv: graphNodesCsvDraft.value,
    edges_csv: graphEdgesCsvDraft.value,
  });
  graphCsvImportErrors.value = result.errors ?? [];
  if (!result.ok) {
    graphCsvImportMessage.value = `CSV import failed. No graph rows were written. ${graphCsvImportErrors.value.length} error(s).`;
    return;
  }
  graphCsvImportMessage.value =
    `CSV imported nodes ${result.report?.nodes.inserted ?? 0} inserted / ${result.report?.nodes.updated ?? 0} updated, ` +
    `edges ${result.report?.edges.inserted ?? 0} inserted / ${result.report?.edges.updated ?? 0} updated.`;
  await refreshGraphViews();
}

async function selectGraphNode(nodeId: string): Promise<void> {
  graphBrowseMessage.value = "";
  try {
    const [nodeResult, neighborsResult] = await Promise.all([
      fetchGraphNode(runtimeConfig.apiBaseUrl, nodeId),
      fetchGraphNodeNeighbors(runtimeConfig.apiBaseUrl, nodeId),
    ]);
    selectedGraphNode.value = nodeResult.node;
    selectedGraphNeighbors.value = neighborsResult;
  } catch (error) {
    selectedGraphNode.value = null;
    selectedGraphNeighbors.value = null;
    graphBrowseMessage.value =
      error instanceof Error ? error.message : "Failed to load graph node.";
  }
}

async function submitStructuredGraphImport(): Promise<void> {
  graphImportMessage.value = "";
  try {
    const payload = JSON.parse(graphImportDraft.value) as StructuredGraphImportPayload;
    const result = await importStructuredGraph(runtimeConfig.apiBaseUrl, payload);
    graphImportMessage.value = `Imported ${result.job?.node_count ?? 0} nodes and ${result.job?.edge_count ?? 0} edges.`;
    await refreshGraphViews();
  } catch (error) {
    graphImportMessage.value =
      error instanceof Error ? error.message : "Graph import failed.";
  }
}
</script>

<template>
  <div class="console-shell">
    <aside class="sidebar">
      <div class="brand">
        <div class="brand-mark">U</div>
        <div>
          <strong>UniRAG</strong>
          <span>Local Tool</span>
        </div>
      </div>

      <nav class="primary-nav" aria-label="主导航">
        <button
          v-for="section in sections"
          :key="section.id"
          class="nav-item"
          :class="{ active: activeSection === section.id }"
          type="button"
          @click="activeSection = section.id"
        >
          <span class="nav-icon">{{ section.id === "overview" ? "00" : sections.indexOf(section).toString().padStart(2, "0") }}</span>
          {{ section.label }}
          <small>{{ section.hint }}</small>
        </button>
      </nav>

      <div class="sidebar-footer">
        <span class="eyebrow">运行环境</span>
        <strong>{{ runtimeConfig.runtime === "electron" ? "Desktop" : "Browser" }}</strong>
        <span v-if="runtimeConfig.runtime === 'electron'">
          backend: {{ runtimeConfig.backendMode }}
        </span>
        <code>{{ endpointLabel }}</code>
      </div>
    </aside>

    <main class="workspace">
      <header class="topbar">
        <div>
          <span class="eyebrow">UNIRAG LOCAL CONSOLE</span>
          <h1>{{ sections.find((section) => section.id === activeSection)?.label }}</h1>
          <p>本地 RAG 工具控制台：入库、召回、分块、重建、评估、可视化、MCP 边界和审计日志。</p>
        </div>
        <ElButton
          class="refresh-button"
          :loading="healthQuery.isFetching.value || modulesQuery.isFetching.value"
          @click="retryAll"
        >
          刷新状态
        </ElButton>
      </header>

      <section v-if="isOffline" class="offline-panel" aria-live="polite">
        <div class="offline-icon">!</div>
        <div>
          <span class="eyebrow">CONNECTION LOST</span>
          <h2>Console API 无法连接</h2>
          <p>请确认 FastAPI 服务已启动。当前目标：<code>{{ endpointLabel }}</code></p>
        </div>
        <ElButton type="primary" @click="retryAll">重新连接</ElButton>
      </section>

      <section v-else-if="isConnecting" class="offline-panel connecting-panel" aria-live="polite">
        <div class="offline-icon">...</div>
        <div>
          <span class="eyebrow">CONNECTING</span>
          <h2>正在连接 Console API</h2>
          <p>正在读取健康状态、模块注册表和接口边界。当前目标：<code>{{ endpointLabel }}</code></p>
        </div>
      </section>

      <template v-else>
        <section v-if="activeSection === 'overview'" class="metrics-grid">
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
            <p>共 {{ healthQuery.data.value?.registry.categories.length ?? 0 }} 个分类</p>
          </article>
          <article class="metric-card">
            <div class="metric-head">
              <span>Agent 工具</span>
              <span class="metric-index">02</span>
            </div>
            <strong>{{ interfaceCapabilitiesQuery.data.value?.mcp_tools.length ?? 0 }}</strong>
            <p>{{ interfaceCapabilitiesQuery.data.value?.mcp_tools.join(", ") }}</p>
          </article>
          <article class="metric-card accent-card">
            <div class="metric-head">
              <span>本阶段重点</span>
              <span class="metric-index">09</span>
            </div>
            <strong>个人长期使用版</strong>
            <p>分块、审计、后台 reindex、migration、桌面打包准备</p>
          </article>
        </section>

        <section v-if="activeSection === 'overview'" class="module-section">
          <div class="section-heading">
            <div>
              <span class="eyebrow">PIPELINE PROFILE</span>
              <h2>Active RAG flow: {{ activePipeline?.name ?? activePipelineId }}</h2>
              <p>
                Backend-defined profile, stage modules, and compatibility rules.
                Switching profile changes ingest, manage, search, eval, and Memory Map surfaces.
              </p>
            </div>
            <span class="module-summary">
              {{ activePipeline?.stages.length ?? 0 }} stages
            </span>
          </div>

          <div class="category-tabs" role="tablist" aria-label="pipeline profiles">
            <button
              v-for="profile in pipelinesQuery.data.value?.profiles ?? []"
              :key="profile.profile_id"
              type="button"
              :class="{ active: profile.active }"
              @click="switchPipeline(profile.profile_id)"
            >
              {{ profile.name }}
            </button>
          </div>

          <div class="module-grid pipeline-stage-grid">
            <article
              v-for="stage in activePipeline?.stages ?? []"
              :key="stage.stage_id"
              class="module-card"
            >
              <span class="module-category">{{ stage.stage_id }}</span>
              <h3>{{ stage.name }}</h3>
              <code>{{ stage.selected_module_id }}</code>
              <p>{{ stage.description || "Stage modules are selected by the active pipeline profile." }}</p>
              <div class="capability-list">
                <span
                  v-for="module in stage.modules"
                  :key="module.module_id"
                  :class="{ disabled: !module.compatible }"
                  :title="module.disabled_reason ?? module.implementation_path"
                >
                  {{ module.compatible ? "" : "incompatible: " }}{{ module.module_id }}
                </span>
              </div>
            </article>
          </div>
        </section>

        <section v-if="activeSection === 'overview'" class="module-section">
          <div class="section-heading">
            <div>
              <span class="eyebrow">MODULE REGISTRY</span>
              <h2>模块目录</h2>
            </div>
            <span class="module-summary">
              显示 {{ filteredModules.length }} / {{ visiblePipelineModules.length }}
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
              <div class="connector-meta">
                <span>stage: {{ module.stage_name }}</span>
                <span>{{ module.selected ? "已启用" : "可切换" }}</span>
              </div>
              <div class="capability-list">
                <span v-for="capability in module.capabilities" :key="capability">
                  {{ capability }}
                </span>
              </div>
              <button
                class="module-action"
                type="button"
                :disabled="!isModuleActivatable(module)"
                @click="activatePipelineModule(module)"
              >
                {{ module.selected ? "已启用" : module.status === "coming_soon" ? "敬请期待" : "启用模块" }}
              </button>
              <button
                class="module-action"
                type="button"
                :disabled="module.status === 'coming_soon' || module.status === 'disabled'"
                @click="openModuleConfig(module)"
              >
                {{ module.status === "coming_soon" ? "敬请期待" : "查看配置" }}
              </button>
            </article>
          </div>
        </section>

        <div
          v-if="isConfigDialogOpen && selectedConfigModule"
          class="config-modal-backdrop"
          role="presentation"
          @click.self="isConfigDialogOpen = false"
        >
          <section
            class="config-modal"
            role="dialog"
            aria-modal="true"
            :aria-label="selectedConfigTitle"
          >
            <div class="section-heading">
              <div>
                <span class="eyebrow">RUNTIME CONFIG</span>
                <h2>{{ selectedConfigTitle }}</h2>
                <p>
                  Source file:
                  <code>{{ runtimeConfigQuery.data.value?.runtime_config_path ?? "read only process env" }}</code>
                </p>
              </div>
              <button
                class="modal-close-button"
                type="button"
                aria-label="Close runtime config"
                @click="isConfigDialogOpen = false"
              >
                x
              </button>
            </div>

            <p v-if="selectedConfigFields.length === 0" class="empty-state">
              This module has no editable runtime config yet.
            </p>

            <div v-else class="config-editor-grid">
              <label
                v-for="field in selectedConfigFields"
                :key="field.name"
                class="config-field"
              >
                <span>{{ field.label }}</span>
                <input
                  :type="field.type === 'password' ? 'password' : 'text'"
                  :placeholder="field.sensitive && field.has_value ? field.value : ''"
                  :value="configDraft[field.name] ?? ''"
                  @input="updateConfigDraft(field.name, $event)"
                />
                <small>
                  {{ field.name }} / source: {{ field.source }}
                  <template v-if="field.reindex_required"> / reindex may be required</template>
                </small>
              </label>
            </div>

            <div class="config-actions">
              <ElButton
                type="primary"
                :disabled="!runtimeConfigQuery.data.value?.writable"
                @click="saveModuleConfig"
              >
                Save runtime config
              </ElButton>
              <ElButton @click="isConfigDialogOpen = false">Close</ElButton>
              <span>{{ configSaveMessage }}</span>
            </div>
          </section>
        </div>

        <RagDebugPanel
          v-if="ragSection && !isGraphPipeline"
          :section="ragSection"
          @rag-data-changed="refreshRagViews"
        />

        <section
          v-if="ragSection && isGraphPipeline"
          class="rag-admin-section"
        >
          <div class="section-heading">
            <div>
              <span class="eyebrow">GRAPH RAG PROFILE</span>
              <h2>{{ activePipeline?.surfaces[ragSection]?.mode ?? "graph surface" }}</h2>
              <p>
                Graph RAG reuses the same console sections. Data is stored in
                graph-rag.db, separate from ordinary RAG chunks and embeddings.
              </p>
            </div>
            <span class="module-summary">
              {{ graphHealthQuery.data.value?.store?.counts?.nodes ?? 0 }} nodes /
              {{ graphHealthQuery.data.value?.store?.counts?.edges ?? 0 }} edges
            </span>
          </div>

          <div
            v-if="ragSection === 'ingest'"
            class="rag-admin-grid"
          >
            <article class="rag-admin-card wide-card">
              <span class="eyebrow">CSV TABLE IMPORT</span>
              <h3>Import graph nodes and edges CSV</h3>
              <p class="empty-state">
                nodes CSV fields: node_id,name,type,properties_json. edges CSV
                fields: edge_id,source_node_id,target_node_id,relation_type,evidence,confidence,properties_json.
                The import is all-or-nothing.
              </p>
              <label class="graph-csv-field">
                <span>nodes_csv</span>
                <textarea
                  v-model="graphNodesCsvDraft"
                  class="rag-textarea"
                  rows="7"
                  spellcheck="false"
                />
              </label>
              <label class="graph-csv-field">
                <span>edges_csv</span>
                <textarea
                  v-model="graphEdgesCsvDraft"
                  class="rag-textarea"
                  rows="7"
                  spellcheck="false"
                />
              </label>
              <div class="panel-actions">
                <ElButton type="primary" @click="submitCsvGraphImport">
                  Import CSV graph
                </ElButton>
                <ElButton @click="fillGraphCsvExample">
                  Fill sample CSV
                </ElButton>
                <span>{{ graphCsvImportMessage }}</span>
              </div>
              <ul v-if="graphCsvImportErrors.length > 0" class="graph-error-list">
                <li v-for="error in graphCsvImportErrors" :key="`${error.line}-${error.field}-${error.message}`">
                  line {{ error.line }} / {{ error.field }}: {{ error.message }}
                </li>
              </ul>
            </article>

            <article class="rag-admin-card wide-card">
              <span class="eyebrow">STRUCTURED IMPORT</span>
              <h3>Import nodes and edges JSON</h3>
              <textarea
                v-model="graphImportDraft"
                class="rag-textarea"
                rows="14"
                spellcheck="false"
              />
              <div class="panel-actions">
                <ElButton type="primary" @click="submitStructuredGraphImport">
                  Import structured graph
                </ElButton>
                <span>{{ graphImportMessage }}</span>
              </div>
            </article>
          </div>

          <div
            v-else-if="ragSection === 'chunks'"
            class="memory-map-grid"
          >
            <article class="memory-map-card">
              <span>Nodes - click to browse neighbors</span>
              <strong>{{ graphNodesQuery.data.value?.count ?? 0 }}</strong>
              <div class="chunk-list graph-node-list">
                <button
                  v-for="node in graphNodesQuery.data.value?.nodes ?? []"
                  :key="node.node_id"
                  type="button"
                  :class="{ active: selectedGraphNode?.node_id === node.node_id }"
                  @click="selectGraphNode(node.node_id)"
                >
                  <span>{{ node.node_id }} / {{ node.type }}</span>
                  <strong>{{ node.name }}</strong>
                  <small>{{ node.source ?? "unknown_source" }}</small>
                </button>
              </div>
              <p v-if="(graphNodesQuery.data.value?.nodes ?? []).length === 0" class="empty-state">
                no graph nodes yet
              </p>
            </article>

            <article class="memory-map-card">
              <span>Edges</span>
              <strong>{{ graphEdgesQuery.data.value?.count ?? 0 }}</strong>
              <div class="capability-list">
                <span
                  v-for="edge in graphEdgesQuery.data.value?.edges ?? []"
                  :key="edge.edge_id"
                >
                  {{ edge.source_node_id }} -[{{ edge.relation_type }}]-> {{ edge.target_node_id }}
                </span>
                <span v-if="(graphEdgesQuery.data.value?.edges ?? []).length === 0">
                  no graph edges yet
                </span>
              </div>
            </article>
          </div>

          <div v-else class="memory-map-grid">
            <article class="memory-map-card">
              <span>{{ ragSection }}</span>
              <strong>Coming soon for Graph RAG</strong>
              <p>
                The backend exposes this stage as a Graph RAG module, but the
                executable implementation is still a placeholder.
              </p>
              <div class="capability-list">
                <span
                  v-for="module in compatibleStageModules.filter((item) => item.stage_id === stageForRagSection(ragSection ?? ''))"
                  :key="module.module_id"
                >
                  {{ module.module_id }} / {{ module.status }}
                </span>
              </div>
            </article>
          </div>
        </section>

        <section v-if="activeSection === 'interface'" class="interface-section">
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

        <section v-if="activeSection === 'memory'" class="memory-map-section">
          <div class="section-heading">
            <div>
              <span class="eyebrow">VISUALIZATION ENGINE</span>
              <h2>Memory Map</h2>
              <p>
                Current view is raw_message -> document -> chunk -> embedding lineage.
                It is not a full knowledge graph and not a raw-md file browser.
              </p>
            </div>
            <span v-if="!isGraphPipeline" class="module-summary">
              page {{ memoryPage }} /
              {{ visualizationChunksQuery.data.value?.count ?? 0 }} chunks /
              {{ visualizationGraphQuery.data.value?.count?.nodes ?? 0 }} nodes
            </span>
            <span v-else class="module-summary">
              {{ graphNodesQuery.data.value?.count ?? 0 }} graph nodes /
              {{ graphEdgesQuery.data.value?.count ?? 0 }} graph edges
            </span>
          </div>

          <template v-if="!isGraphPipeline">
          <div class="memory-pagination">
            <button type="button" :disabled="memoryPage <= 1" @click="previousMemoryPage">
              Previous page
            </button>
            <span>
              Page {{ memoryPage }} / offset {{ visualizationChunksQuery.data.value?.offset ?? memoryOffset }}
            </span>
            <button
              type="button"
              :disabled="!visualizationChunksQuery.data.value?.has_more"
              @click="nextMemoryPage"
            >
              Next page
            </button>
          </div>

          <div class="memory-map-grid">
            <article class="memory-map-card">
              <span>Chunk status</span>
              <strong>{{ visualizationChunksQuery.data.value?.view_id ?? "list_chunk_view" }}</strong>
              <p>{{ visualizationChunksQuery.data.value?.message ?? "Loading memory list view" }}</p>
              <div class="capability-list">
                <span
                  v-for="item in visualizationChunksQuery.data.value?.items ?? []"
                  :key="item.chunk_id"
                >
                  {{ item.status }} / {{ item.chunker_id ?? "fixed_length_chunker" }} /
                  {{ item.embedding_status.embedded_count }} embedded /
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
              v-for="item in visualizationChunksQuery.data.value?.items ?? []"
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
              还没有 chunk。请先在“RAG 入库”写入一段文本。
            </p>
          </div>
          </template>

          <template v-else>
          <div class="memory-map-grid">
            <article class="memory-map-card">
              <span>Graph store</span>
              <strong>{{ graphHealthQuery.data.value?.store?.store_id ?? "graph_rag_store_sqlite" }}</strong>
              <p>
                Graph RAG Memory Map reads graph_nodes and graph_edges from
                graph-rag.db. It is not a raw-md file browser and not the
                ordinary chunk lineage view.
              </p>
              <div class="connector-meta">
                <span>db: {{ graphHealthQuery.data.value?.store?.db_path ?? "data/sqlite/graph-rag.db" }}</span>
                <span>nodes: {{ graphHealthQuery.data.value?.store?.counts?.nodes ?? 0 }}</span>
                <span>edges: {{ graphHealthQuery.data.value?.store?.counts?.edges ?? 0 }}</span>
              </div>
            </article>

            <article class="memory-map-card">
              <span>Node detail</span>
              <strong>{{ selectedGraphNode?.name ?? "Select a node" }}</strong>
              <p v-if="selectedGraphNode">
                {{ selectedGraphNode.node_id }} / {{ selectedGraphNode.type }} /
                source: {{ selectedGraphNode.source ?? "unknown_source" }}
              </p>
              <p v-else>
                Select a graph node in Manage to load one-hop incoming and outgoing edges.
              </p>
              <div v-if="selectedGraphNode" class="connector-meta">
                <span>created: {{ selectedGraphNode.created_at }}</span>
                <span>updated: {{ selectedGraphNode.updated_at }}</span>
                <span>properties: {{ JSON.stringify(selectedGraphNode.properties) }}</span>
              </div>
              <p v-if="graphBrowseMessage" class="rag-message error">
                {{ graphBrowseMessage }}
              </p>
            </article>
          </div>

          <div class="memory-map-grid">
            <article class="memory-map-card">
              <span>Nodes - click to browse neighbors</span>
              <strong>{{ graphNodesQuery.data.value?.count ?? 0 }}</strong>
              <div class="chunk-list graph-node-list">
                <button
                  v-for="node in graphNodesQuery.data.value?.nodes ?? []"
                  :key="node.node_id"
                  type="button"
                  :class="{ active: selectedGraphNode?.node_id === node.node_id }"
                  @click="selectGraphNode(node.node_id)"
                >
                  <span>{{ node.node_id }} / {{ node.type }}</span>
                  <strong>{{ node.name }}</strong>
                  <small>{{ node.source ?? "unknown_source" }}</small>
                </button>
              </div>
            </article>

            <article class="memory-map-card">
              <span>One-hop graph view</span>
              <strong>{{ selectedGraphNeighbors?.count.neighbor_nodes ?? 0 }} neighbors</strong>
              <p>
                Lightweight SVG graph view. This is not Canvas, not a large
                graph editor, and not graph vector retrieval.
              </p>
              <svg
                v-if="selectedGraphNode && selectedGraphNeighbors"
                class="graph-neighbor-svg"
                viewBox="0 0 420 220"
                role="img"
                aria-label="One hop graph view"
              >
                <line
                  v-for="(neighbor, index) in selectedGraphNeighbors.neighbor_nodes"
                  :key="`${neighbor.node_id}-line`"
                  x1="210"
                  y1="110"
                  :x2="80 + (index % 3) * 130"
                  :y2="55 + (index % 2) * 110"
                />
                <circle cx="210" cy="110" r="32" class="graph-center-node" />
                <text x="210" y="115" text-anchor="middle">{{ selectedGraphNode.name }}</text>
                <g
                  v-for="(neighbor, index) in selectedGraphNeighbors.neighbor_nodes"
                  :key="neighbor.node_id"
                >
                  <circle
                    :cx="80 + (index % 3) * 130"
                    :cy="55 + (index % 2) * 110"
                    r="26"
                    class="graph-neighbor-node"
                  />
                  <text
                    :x="80 + (index % 3) * 130"
                    :y="60 + (index % 2) * 110"
                    text-anchor="middle"
                  >
                    {{ neighbor.name }}
                  </text>
                </g>
              </svg>
            </article>
          </div>

          <div v-if="selectedGraphNeighbors" class="memory-map-grid">
            <article class="memory-map-card">
              <span>Incoming edges</span>
              <strong>{{ selectedGraphNeighbors.count.incoming_edges }}</strong>
              <div class="capability-list">
                <span
                  v-for="edge in selectedGraphNeighbors.incoming_edges"
                  :key="edge.edge_id"
                >
                  {{ edge.source_node_id }} -[{{ edge.relation_type }}]-> {{ edge.target_node_id }}
                </span>
                <span v-if="selectedGraphNeighbors.incoming_edges.length === 0">
                  no incoming edges
                </span>
              </div>
            </article>

            <article class="memory-map-card">
              <span>Outgoing edges</span>
              <strong>{{ selectedGraphNeighbors.count.outgoing_edges }}</strong>
              <div class="capability-list">
                <span
                  v-for="edge in selectedGraphNeighbors.outgoing_edges"
                  :key="edge.edge_id"
                >
                  {{ edge.source_node_id }} -[{{ edge.relation_type }}]-> {{ edge.target_node_id }}
                </span>
                <span v-if="selectedGraphNeighbors.outgoing_edges.length === 0">
                  no outgoing edges
                </span>
              </div>
            </article>
          </div>
          </template>
        </section>

        <section v-if="activeSection === 'audit'" class="rag-admin-section">
          <div class="section-heading">
            <div>
              <span class="eyebrow">AUDIT LOG</span>
              <h2>操作日志</h2>
            </div>
            <span class="module-summary">{{ auditLogsQuery.data.value?.count ?? 0 }} logs</span>
          </div>
          <div class="chunk-list">
            <button
              v-for="log in auditLogsQuery.data.value?.logs ?? []"
              :key="log.audit_id"
              type="button"
            >
              <span>{{ log.surface }} / {{ log.status }}</span>
              <strong>{{ log.action }} -> {{ log.target_type }}</strong>
              <small>{{ log.target_id ?? "none" }} / {{ log.created_at }}</small>
            </button>
          </div>
          <p v-if="(auditLogsQuery.data.value?.logs ?? []).length === 0" class="empty-state">
            暂无操作日志。执行入库、编辑、删除、reindex 或 eval 后会出现记录。
          </p>
        </section>

      </template>
    </main>
  </div>
</template>
