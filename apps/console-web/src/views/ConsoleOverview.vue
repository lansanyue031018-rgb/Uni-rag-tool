<script setup lang="ts">
import { useQuery } from "@tanstack/vue-query";
import { ElButton, ElDialog, ElSkeleton, ElTag } from "element-plus";
import { computed, ref } from "vue";

import {
  fetchAuditLogs,
  fetchConsoleHealth,
  fetchGraphEmbeddingJobs,
  fetchGraphEdges,
  fetchGraphEdge,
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
  deleteGraphEdge,
  deleteGraphNode,
  importCsvGraph,
  importStructuredGraph,
  importWordbookJsonGraph,
  reindexGraphEmbeddings,
  searchGraphRag,
  updateGraphEdge,
  updateGraphNode,
  updateActiveStageModule,
  updateActivePipeline,
  updateRuntimeConfig,
} from "../api/console";
import type {
  InterfaceConnector,
  ModuleInfo,
  ModuleStatus,
  GraphEdge,
  GraphEdgeResponse,
  GraphEmbeddingJob,
  GraphNode,
  GraphNodeNeighborsResponse,
  GraphSearchResponse,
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

type GraphCanvasNode = GraphNode & {
  x: number;
  y: number;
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
const sampleWordbookJson = `{
  "source_app": "wordbook-export",
  "exportVersion": "example",
  "dictionary": {
    "dictName": "Command Tips",
    "words": [
      {
        "word": "unirag",
        "linkKey": "main-link-1",
        "definition": "<p>Use <span data-link-word-key=\\"hidden-link-1\\" data-link-display-text=\\"sqlite mcp\\" data-link-scope=\\"linkplus-hidden\\">sqlite mcp</span>.</p>",
        "example": "<p><span data-extra-word=\\"self build\\" data-extra-def=\\"local notes\\">self build</span></p>"
      }
    ]
  },
  "linkedHiddenDictionaries": [
    {
      "dictName": "Command Tips Hidden",
      "hiddenKind": "linklink_plus",
      "words": [
        {
          "word": "sqlite mcp",
          "linkKey": "hidden-link-1",
          "definition": "<p>See <span data-link-word-key=\\"hidden-link-2\\" data-link-display-text=\\"vector table\\" data-link-scope=\\"linkplus-hidden\\">vector table</span>.</p>"
        },
        {
          "word": "vector table",
          "linkKey": "hidden-link-2",
          "definition": "<p>Stores graph vectors.</p>"
        }
      ]
    }
  ]
}`;
const wordbookJsonDraft = ref(sampleWordbookJson);
const wordbookJsonImportMessage = ref("");
const selectedGraphNode = ref<GraphNode | null>(null);
const selectedGraphEdge = ref<GraphEdgeResponse | null>(null);
const selectedGraphNeighbors = ref<GraphNodeNeighborsResponse | null>(null);
const graphNodeDetailDialogOpen = ref(false);
const graphEdgeDetailDialogOpen = ref(false);
const graphBrowseMessage = ref("");
const graphManageMessage = ref("");
const graphNodeEditDraft = ref({ name: "", type: "", propertiesJson: "{}" });
const graphEdgeEditDraft = ref({
  sourceNodeId: "",
  targetNodeId: "",
  relationType: "",
  evidence: "",
  confidence: "",
  propertiesJson: "{}",
});
const graphSearchQuery = ref("Graph RAG");
const graphSearchTopK = ref(5);
const graphSearchResult = ref<GraphSearchResponse | null>(null);
const graphSearchMessage = ref("");
const graphReindexScope = ref<"stale" | "model_mismatch" | "all">("all");
const graphReindexMessage = ref("");
const graphNodeTypeFilter = ref("");
const graphRelationFilter = ref("");
const graphKeywordFilter = ref("");
const graphCanvasScale = ref(1);
const graphCanvasOffset = ref({ x: 0, y: 0 });
const graphDragStart = ref<{ x: number; y: number; offsetX: number; offsetY: number } | null>(null);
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
  { id: "overview", label: "系统总览", hint: "流程与模块" },
  { id: "ingest", label: "入库", hint: "按流程切换输入" },
  { id: "search", label: "检索测试", hint: "召回入口" },
  { id: "chunks", label: "管理", hint: "Chunk 或节点" },
  { id: "reindex", label: "重建索引", hint: "嵌入任务" },
  { id: "eval", label: "评估", hint: "质量闭环" },
  { id: "memory", label: "记忆图谱（Memory Map）", hint: "血缘或图结构" },
  { id: "interface", label: "接口 / MCP", hint: "Agent 边界" },
  { id: "audit", label: "审计日志", hint: "管理操作记录" },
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

const graphEmbeddingJobsQuery = useQuery({
  queryKey: ["graph-embedding-jobs", runtimeConfig.apiBaseUrl],
  queryFn: () => fetchGraphEmbeddingJobs(runtimeConfig.apiBaseUrl),
  enabled: computed(
    () => pipelinesQuery.data.value?.active_profile_id === "graph_rag",
  ),
  refetchInterval: 3_000,
});

const categoryLabels: Record<string, string> = {
  all: "全部模块",
  ingest: "入库",
  segmentation: "分块",
  embedding: "嵌入模型",
  store: "存储",
  vectorstore: "向量存储",
  retrieval: "召回策略",
  rerank: "重排节点",
  evaluation: "评估模块",
  eval: "评估",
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
  () => runtimeConfig.apiBaseUrl || "Vite 同源代理（same-origin proxy）",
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

const graphCanvasNodes = computed<GraphCanvasNode[]>(() => {
  const sourceNodes =
    graphSearchResult.value?.subgraph?.nodes ??
    (selectedGraphNeighbors.value
      ? [
          ...(selectedGraphNode.value ? [selectedGraphNode.value] : []),
          ...(selectedGraphNeighbors.value?.neighbor_nodes ?? []),
        ]
      : graphNodesQuery.data.value?.nodes ?? []);
  const deduped = Array.from(
    new Map(sourceNodes.map((node) => [node.node_id, node])).values(),
  );
  const centerX = 360;
  const centerY = 220;
  const radius = Math.max(120, Math.min(260, deduped.length * 34));
  return deduped.map((node, index) => {
    if (selectedGraphNode.value?.node_id === node.node_id) {
      return { ...node, x: centerX, y: centerY };
    }
    const angle = (Math.PI * 2 * index) / Math.max(1, deduped.length);
    return {
      ...node,
      x: centerX + Math.cos(angle) * radius,
      y: centerY + Math.sin(angle) * radius,
    };
  });
});

const graphCanvasEdges = computed<GraphEdge[]>(() => {
  const sourceEdges =
    graphSearchResult.value?.subgraph?.edges ??
    (selectedGraphNeighbors.value
      ? [
          ...(selectedGraphNeighbors.value?.incoming_edges ?? []),
          ...(selectedGraphNeighbors.value?.outgoing_edges ?? []),
        ]
      : graphEdgesQuery.data.value?.edges ?? []);
  return Array.from(new Map(sourceEdges.map((edge) => [edge.edge_id, edge])).values());
});

const graphCanvasNodeMap = computed(() =>
  new Map(graphCanvasNodes.value.map((node) => [node.node_id, node])),
);

const graphSearchHitNodeIds = computed(
  () =>
    new Set(
      (graphSearchResult.value?.hits ?? [])
        .filter((hit) => hit.hit_type === "node" && hit.node_id)
        .map((hit) => String(hit.node_id)),
    ),
);

const graphSearchHitEdgeIds = computed(
  () =>
    new Set(
      (graphSearchResult.value?.hits ?? [])
        .filter((hit) => hit.hit_type === "edge" && hit.edge_id)
        .map((hit) => String(hit.edge_id)),
    ),
);

const latestGraphEmbeddingJob = computed<GraphEmbeddingJob | null>(
  () =>
    graphEmbeddingJobsQuery.data.value?.jobs[0] ??
    graphHealthQuery.data.value?.store?.latest_embedding_job ??
    null,
);

const graphMemorySourceLabel = computed(() => {
  if (graphSearchResult.value?.subgraph) {
    return "最近检索子图";
  }
  if (selectedGraphNeighbors.value) {
    return "选中节点一跳图";
  }
  return "全量图数据";
});

const filteredGraphNodes = computed(() => {
  const nodeType = graphNodeTypeFilter.value.trim().toLowerCase();
  const keyword = graphKeywordFilter.value.trim().toLowerCase();
  return (graphNodesQuery.data.value?.nodes ?? []).filter((node) => {
    const matchesType = !nodeType || node.type.toLowerCase().includes(nodeType);
    const text = `${node.node_id} ${node.name} ${node.type} ${node.source ?? ""} ${JSON.stringify(node.properties)}`.toLowerCase();
    return matchesType && (!keyword || text.includes(keyword));
  });
});

const filteredGraphEdges = computed(() => {
  const relation = graphRelationFilter.value.trim().toLowerCase();
  const keyword = graphKeywordFilter.value.trim().toLowerCase();
  return (graphEdgesQuery.data.value?.edges ?? []).filter((edge) => {
    const matchesRelation =
      !relation || edge.relation_type.toLowerCase().includes(relation);
    const text = `${edge.edge_id} ${edge.source_node_id} ${edge.target_node_id} ${edge.relation_type} ${edge.evidence ?? ""} ${edge.source ?? ""} ${JSON.stringify(edge.properties)}`.toLowerCase();
    return matchesRelation && (!keyword || text.includes(keyword));
  });
});

function categoryForStage(stageId: string): string {
  if (stageId === "segmentation") {
    return "segmentation";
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

function stageModuleCards(stageId: string): ModuleCard[] {
  return (
    activePipeline.value?.stages
      .filter((stage) => stage.stage_id === stageId)
      .flatMap((stage) =>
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
      ) ?? []
  );
}

const graphSegmentationModules = computed(() =>
  stageModuleCards("segmentation"),
);

const graphEmbeddingModules = computed(() =>
  stageModuleCards("embedding"),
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
    ? `${selectedConfigModule.value.name} 运行配置（runtime config）`
    : "运行配置（runtime config）",
);

function categoryLabel(category: string): string {
  return categoryLabels[category] ?? category;
}

function statusLabel(status: ModuleStatus): string {
  return statusLabels[status];
}

function graphEmbeddingStatusLabel(status?: string): string {
  if (status === "embedded") {
    return "已嵌入";
  }
  if (status === "stale") {
    return "过期";
  }
  if (status === "missing_current_model") {
    return "当前模型缺失";
  }
  if (status === "missing") {
    return "未嵌入";
  }
  return status || "未知";
}

function graphEmbeddingStatusClass(status?: string): string {
  if (status === "embedded") {
    return "status-embedded";
  }
  if (status === "stale") {
    return "status-stale";
  }
  if (status === "missing_current_model" || status === "missing") {
    return "status-missing";
  }
  return "status-unknown";
}

function graphEmbeddingStatusSummary(
  item: GraphNode | GraphEdge | null | undefined,
): string {
  const status = item?.embedding_status;
  if (!status) {
    return "embedding 状态未知";
  }
  const model = status.current_model_id ? ` / 当前模型 ${status.current_model_id}` : "";
  return `${graphEmbeddingStatusLabel(status.status)}：已嵌入 ${status.embedded_count} / 过期 ${status.stale_count} / 总计 ${status.embedding_count}${model}`;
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
    "配置已保存。请重启桌面后端以应用变更。";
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
  void graphEmbeddingJobsQuery.refetch();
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
  graphCsvImportMessage.value = "示例 CSV 已填入。";
  graphCsvImportErrors.value = [];
}

function fillWordbookJsonExample(): void {
  wordbookJsonDraft.value = sampleWordbookJson;
  wordbookJsonImportMessage.value = "Wordbook JSON example loaded.";
}

function parseJsonObjectDraft(text: string, label: string): Record<string, unknown> {
  const parsed = JSON.parse(text || "{}") as unknown;
  if (!parsed || Array.isArray(parsed) || typeof parsed !== "object") {
    throw new Error(`${label} 必须是 JSON object。`);
  }
  return parsed as Record<string, unknown>;
}

async function refreshGraphViews(): Promise<void> {
  await graphHealthQuery.refetch();
  await graphNodesQuery.refetch();
  await graphEdgesQuery.refetch();
  await graphEmbeddingJobsQuery.refetch();
  if (selectedGraphNode.value) {
    await selectGraphNode(selectedGraphNode.value.node_id);
  }
}

async function reindexGraph(): Promise<void> {
  graphReindexMessage.value = "";
  const result = await reindexGraphEmbeddings(
    runtimeConfig.apiBaseUrl,
    graphReindexScope.value,
  );
  if (!result.ok) {
    graphReindexMessage.value = result.message ?? result.code ?? "图嵌入（Graph embedding）失败。";
    return;
  }
  graphReindexMessage.value = `图嵌入后台任务已创建：${result.job?.job_id ?? "unknown job"}。`;
  await graphEmbeddingJobsQuery.refetch();
  await graphHealthQuery.refetch();
}

async function reindexGraphFromIngest(): Promise<void> {
  graphReindexScope.value = "all";
  await reindexGraph();
  wordbookJsonImportMessage.value =
    graphReindexMessage.value || "已请求生成 Graph 节点/边嵌入。";
}

async function searchGraph(): Promise<void> {
  graphSearchMessage.value = "";
  const query = graphSearchQuery.value.trim();
  if (!query) {
    graphSearchMessage.value = "请输入图检索问题。";
    return;
  }
  const result = await searchGraphRag(
    runtimeConfig.apiBaseUrl,
    query,
    graphSearchTopK.value,
    true,
  );
  if (!result.ok) {
    graphSearchResult.value = null;
    graphSearchMessage.value =
      result.message ?? result.code ?? "图检索失败，请先生成节点/边 embedding。";
    return;
  }
  graphSearchResult.value = result;
  selectedGraphNode.value = result.nodes[0] ?? selectedGraphNode.value;
  selectedGraphEdge.value = null;
  graphSearchMessage.value =
    `图检索完成：命中 ${result.hits.length} 条，子图节点 ${result.subgraph.count.nodes}，边 ${result.subgraph.count.edges}。`;
}

async function selectGraphSearchHit(hit: GraphSearchResponse["hits"][number]): Promise<void> {
  if (hit.hit_type === "node" && hit.node_id) {
    await selectGraphNode(hit.node_id);
    return;
  }
  if (hit.edge_id) {
    await selectGraphEdge(hit.edge_id);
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
    graphCsvImportMessage.value = `CSV 导入失败，没有写入图数据。错误数：${graphCsvImportErrors.value.length}`;
    return;
  }
  graphCsvImportMessage.value =
    `CSV 已导入：节点新增 ${result.report?.nodes.inserted ?? 0} / 更新 ${result.report?.nodes.updated ?? 0}，` +
    `边新增 ${result.report?.edges.inserted ?? 0} / 更新 ${result.report?.edges.updated ?? 0}。`;
  await refreshGraphViews();
}

async function submitWordbookJsonImport(): Promise<void> {
  wordbookJsonImportMessage.value = "";
  try {
    const payload = JSON.parse(wordbookJsonDraft.value) as Record<string, unknown>;
    const result = await importWordbookJsonGraph(runtimeConfig.apiBaseUrl, {
      source: "webui-wordbook-json-import",
      payload,
    });
    if (!result.ok) {
      wordbookJsonImportMessage.value =
        result.message ?? result.code ?? "Wordbook JSON import failed.";
      return;
    }
    wordbookJsonImportMessage.value =
      `Wordbook JSON imported: ${result.report?.nodes.total ?? result.job?.node_count ?? 0} nodes, ` +
      `${result.report?.edges.total ?? result.job?.edge_count ?? 0} edges.`;
    await refreshGraphViews();
  } catch (error) {
    wordbookJsonImportMessage.value =
      error instanceof Error ? error.message : "Wordbook JSON import failed.";
  }
}

async function selectGraphNode(
  nodeId: string,
  openDetailDialog = false,
): Promise<void> {
  graphBrowseMessage.value = "";
  selectedGraphEdge.value = null;
  if (openDetailDialog) {
    graphEdgeDetailDialogOpen.value = false;
  }
  try {
    const [nodeResult, neighborsResult] = await Promise.all([
      fetchGraphNode(runtimeConfig.apiBaseUrl, nodeId),
      fetchGraphNodeNeighbors(runtimeConfig.apiBaseUrl, nodeId),
    ]);
    selectedGraphNode.value = nodeResult.node;
    selectedGraphNeighbors.value = neighborsResult;
    graphNodeEditDraft.value = {
      name: nodeResult.node.name,
      type: nodeResult.node.type,
      propertiesJson: JSON.stringify(nodeResult.node.properties ?? {}, null, 2),
    };
    if (openDetailDialog) {
      graphNodeDetailDialogOpen.value = true;
    }
  } catch (error) {
    selectedGraphNode.value = null;
    selectedGraphNeighbors.value = null;
    graphNodeDetailDialogOpen.value = false;
    graphBrowseMessage.value =
      error instanceof Error ? error.message : "加载图节点失败。";
  }
}

async function selectGraphEdge(
  edgeId: string,
  openDetailDialog = false,
): Promise<void> {
  graphBrowseMessage.value = "";
  if (openDetailDialog) {
    graphNodeDetailDialogOpen.value = false;
  }
  try {
    selectedGraphEdge.value = await fetchGraphEdge(runtimeConfig.apiBaseUrl, edgeId);
    graphEdgeEditDraft.value = {
      sourceNodeId: selectedGraphEdge.value.edge.source_node_id,
      targetNodeId: selectedGraphEdge.value.edge.target_node_id,
      relationType: selectedGraphEdge.value.edge.relation_type,
      evidence: selectedGraphEdge.value.edge.evidence ?? "",
      confidence:
        selectedGraphEdge.value.edge.confidence === null ||
        selectedGraphEdge.value.edge.confidence === undefined
          ? ""
          : String(selectedGraphEdge.value.edge.confidence),
      propertiesJson: JSON.stringify(selectedGraphEdge.value.edge.properties ?? {}, null, 2),
    };
    if (openDetailDialog) {
      graphEdgeDetailDialogOpen.value = true;
    }
  } catch (error) {
    selectedGraphEdge.value = null;
    graphEdgeDetailDialogOpen.value = false;
    graphBrowseMessage.value =
      error instanceof Error ? error.message : "加载图边详情失败。";
  }
}

async function saveSelectedGraphNode(): Promise<void> {
  if (!selectedGraphNode.value) {
    return;
  }
  graphManageMessage.value = "";
  try {
    const result = await updateGraphNode(
      runtimeConfig.apiBaseUrl,
      selectedGraphNode.value.node_id,
      {
        name: graphNodeEditDraft.value.name,
        type: graphNodeEditDraft.value.type,
        properties: parseJsonObjectDraft(
          graphNodeEditDraft.value.propertiesJson,
          "节点 properties",
        ),
      },
    );
    selectedGraphNode.value = result.node;
    graphManageMessage.value = "图节点已保存，相关节点/边嵌入已标记为 stale。";
    await refreshGraphViews();
  } catch (error) {
    graphManageMessage.value =
      error instanceof Error ? error.message : "保存图节点失败。";
  }
}

async function deleteSelectedGraphNode(): Promise<void> {
  if (!selectedGraphNode.value) {
    return;
  }
  const nodeId = selectedGraphNode.value.node_id;
  const confirmed = window.confirm(
    `确定彻底删除图节点 ${nodeId} 吗？相关入边、出边和对应嵌入也会一起删除。`,
  );
  if (!confirmed) {
    return;
  }
  try {
    const result = await deleteGraphNode(runtimeConfig.apiBaseUrl, nodeId);
    selectedGraphNode.value = null;
    selectedGraphNeighbors.value = null;
    selectedGraphEdge.value = null;
    graphManageMessage.value =
      `已删除节点 ${result.deleted_node_id}，同时删除相关边 ${result.deleted_edge_count} 条。`;
    await refreshGraphViews();
  } catch (error) {
    graphManageMessage.value =
      error instanceof Error ? error.message : "删除图节点失败。";
  }
}

async function saveSelectedGraphEdge(): Promise<void> {
  if (!selectedGraphEdge.value) {
    return;
  }
  graphManageMessage.value = "";
  try {
    const confidenceText = graphEdgeEditDraft.value.confidence.trim();
    const result = await updateGraphEdge(
      runtimeConfig.apiBaseUrl,
      selectedGraphEdge.value.edge.edge_id,
      {
        source_node_id: graphEdgeEditDraft.value.sourceNodeId,
        target_node_id: graphEdgeEditDraft.value.targetNodeId,
        relation_type: graphEdgeEditDraft.value.relationType,
        evidence: graphEdgeEditDraft.value.evidence,
        confidence: confidenceText ? Number(confidenceText) : null,
        properties: parseJsonObjectDraft(
          graphEdgeEditDraft.value.propertiesJson,
          "边 properties",
        ),
      },
    );
    selectedGraphEdge.value = await fetchGraphEdge(
      runtimeConfig.apiBaseUrl,
      result.edge.edge_id,
    );
    graphManageMessage.value = "图边已保存，边嵌入已标记为 stale。";
    await refreshGraphViews();
  } catch (error) {
    graphManageMessage.value =
      error instanceof Error ? error.message : "保存图边失败。";
  }
}

async function deleteSelectedGraphEdge(): Promise<void> {
  if (!selectedGraphEdge.value) {
    return;
  }
  const edgeId = selectedGraphEdge.value.edge.edge_id;
  const confirmed = window.confirm(`确定彻底删除图边 ${edgeId} 吗？对应边嵌入也会一起删除。`);
  if (!confirmed) {
    return;
  }
  try {
    const result = await deleteGraphEdge(runtimeConfig.apiBaseUrl, edgeId);
    selectedGraphEdge.value = null;
    graphManageMessage.value = `已删除图边 ${result.deleted_edge_id}。`;
    await refreshGraphViews();
  } catch (error) {
    graphManageMessage.value =
      error instanceof Error ? error.message : "删除图边失败。";
  }
}

function graphNodeById(nodeId: string): GraphCanvasNode | undefined {
  return graphCanvasNodeMap.value.get(nodeId);
}

function graphCanvasTransform(): string {
  return `translate(${graphCanvasOffset.value.x} ${graphCanvasOffset.value.y}) scale(${graphCanvasScale.value})`;
}

function zoomGraphCanvas(delta: number): void {
  graphCanvasScale.value = Math.max(0.55, Math.min(2.4, graphCanvasScale.value + delta));
}

function resetGraphCanvas(): void {
  graphCanvasScale.value = 1;
  graphCanvasOffset.value = { x: 0, y: 0 };
}

function startGraphDrag(event: MouseEvent): void {
  graphDragStart.value = {
    x: event.clientX,
    y: event.clientY,
    offsetX: graphCanvasOffset.value.x,
    offsetY: graphCanvasOffset.value.y,
  };
}

function moveGraphDrag(event: MouseEvent): void {
  if (!graphDragStart.value) {
    return;
  }
  graphCanvasOffset.value = {
    x: graphDragStart.value.offsetX + event.clientX - graphDragStart.value.x,
    y: graphDragStart.value.offsetY + event.clientY - graphDragStart.value.y,
  };
}

function stopGraphDrag(): void {
  graphDragStart.value = null;
}

async function submitStructuredGraphImport(): Promise<void> {
  graphImportMessage.value = "";
  try {
    const payload = JSON.parse(graphImportDraft.value) as StructuredGraphImportPayload;
    const result = await importStructuredGraph(runtimeConfig.apiBaseUrl, payload);
    graphImportMessage.value = `已导入 ${result.job?.node_count ?? 0} 个节点和 ${result.job?.edge_count ?? 0} 条边。`;
    await refreshGraphViews();
  } catch (error) {
    graphImportMessage.value =
      error instanceof Error ? error.message : "图数据导入失败。";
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
          <span>本地工具（Local Tool）</span>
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
        <strong>{{ runtimeConfig.runtime === "electron" ? "桌面端（Desktop）" : "浏览器（Browser）" }}</strong>
        <span v-if="runtimeConfig.runtime === 'electron'">
          后端（backend）：{{ runtimeConfig.backendMode }}
        </span>
        <code>{{ endpointLabel }}</code>
      </div>
    </aside>

    <main class="workspace">
      <header class="topbar">
        <div>
          <span class="eyebrow">UNIRAG 本地控制台（Local Console）</span>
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
          <span class="eyebrow">连接中断（Connection Lost）</span>
          <h2>Console API 无法连接</h2>
          <p>请确认 FastAPI 服务已启动。当前目标：<code>{{ endpointLabel }}</code></p>
        </div>
        <ElButton type="primary" @click="retryAll">重新连接</ElButton>
      </section>

      <section v-else-if="isConnecting" class="offline-panel connecting-panel" aria-live="polite">
        <div class="offline-icon">...</div>
        <div>
          <span class="eyebrow">正在连接（Connecting）</span>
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
              <span class="eyebrow">流程配置（Pipeline Profile）</span>
              <h2>当前 RAG 流程：{{ activePipeline?.name ?? activePipelineId }}</h2>
              <p>
                后端定义流程（profile）、阶段模块（stage modules）和兼容规则。
                切换流程会同步改变入库、管理、检索、评估和记忆图谱（Memory Map）。
              </p>
            </div>
            <span class="module-summary">
              {{ activePipeline?.stages.length ?? 0 }} 个阶段（stages）
            </span>
          </div>

          <div class="category-tabs" role="tablist" aria-label="流程配置（pipeline profiles）">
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
              <p>{{ stage.description || "阶段模块由当前流程配置选择。" }}</p>
              <div class="capability-list">
                <span
                  v-for="module in stage.modules"
                  :key="module.module_id"
                  :class="{ disabled: !module.compatible }"
                  :title="module.disabled_reason ?? module.implementation_path"
                >
                  {{ module.compatible ? "" : "不兼容：" }}{{ module.module_id }}
                </span>
              </div>
            </article>
          </div>
        </section>

        <section v-if="activeSection === 'overview'" class="module-section">
          <div class="section-heading">
            <div>
              <span class="eyebrow">模块目录（Module Registry）</span>
              <h2>模块目录</h2>
            </div>
            <span class="module-summary">
              显示 {{ filteredModules.length }} / {{ visiblePipelineModules.length }}
            </span>
          </div>

          <div class="category-tabs" role="tablist" aria-label="模块分类（module categories）">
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
                <span>阶段（stage）：{{ module.stage_name }}</span>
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
                <span class="eyebrow">运行配置（Runtime Config）</span>
                <h2>{{ selectedConfigTitle }}</h2>
                <p>
                  来源文件（source file）：
                  <code>{{ runtimeConfigQuery.data.value?.runtime_config_path ?? "read only process env" }}</code>
                </p>
              </div>
              <button
                class="modal-close-button"
                type="button"
                aria-label="关闭运行配置"
                @click="isConfigDialogOpen = false"
              >
                x
              </button>
            </div>

            <p v-if="selectedConfigFields.length === 0" class="empty-state">
              该模块目前没有可编辑的运行配置。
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
                保存运行配置
              </ElButton>
              <ElButton @click="isConfigDialogOpen = false">关闭</ElButton>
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
              <span class="eyebrow">Graph RAG 流程</span>
              <h2>{{ activePipeline?.surfaces[ragSection]?.mode ?? "图谱流程界面（graph surface）" }}</h2>
              <p>
                Graph RAG 复用同一套控制台分区。图数据写入 graph-rag.db，
                与普通 RAG 的 chunk 和 embedding 分开存储。
              </p>
            </div>
            <span class="module-summary">
              {{ graphHealthQuery.data.value?.store?.counts?.nodes ?? 0 }} 个节点 /
              {{ graphHealthQuery.data.value?.store?.counts?.edges ?? 0 }} 条边
            </span>
          </div>

          <div
            v-if="ragSection === 'ingest'"
            class="rag-admin-grid"
          >
            <article class="rag-admin-card">
              <span class="eyebrow">解析/分块模块（Segmentation）</span>
              <h3>结构化图解析，不做文本 fixed chunk</h3>
              <p class="empty-state">
                Graph RAG 当前入库链路使用结构化表直通或词书 JSON 解析模块。
                暂不接入大模型抽取，解析完成后再手动选择图嵌入。
              </p>
              <div class="capability-list">
                <button
                  v-for="module in graphSegmentationModules"
                  :key="module.id"
                  type="button"
                  class="module-pill-button"
                  :class="{ active: module.selected }"
                  :disabled="!isModuleActivatable(module)"
                  @click="activatePipelineModule(module)"
                >
                  {{ module.name }} / {{ module.status }}
                </button>
              </div>
            </article>

            <article class="rag-admin-card">
              <span class="eyebrow">嵌入模块（Embedding）</span>
              <h3>节点/边 embedding 手动入库</h3>
              <p class="empty-state">
                使用 VECCORE_EMBEDDING_* 配置。入库只生成 nodes/edges；
                点击下方按钮后才会生成 graph_node_embeddings 和 graph_edge_embeddings。
              </p>
              <div class="capability-list">
                <button
                  v-for="module in graphEmbeddingModules"
                  :key="module.id"
                  type="button"
                  class="module-pill-button"
                  :class="{ active: module.selected }"
                  :disabled="!isModuleActivatable(module)"
                  @click="activatePipelineModule(module)"
                >
                  {{ module.name }} / {{ module.status }}
                </button>
              </div>
              <div class="panel-actions">
                <ElButton
                  v-if="graphEmbeddingModules[0]"
                  @click="openModuleConfig(graphEmbeddingModules[0])"
                >
                  查看/修改嵌入配置
                </ElButton>
                <ElButton type="primary" @click="reindexGraphFromIngest">
                  手动生成图嵌入
                </ElButton>
              </div>
              <small>{{ graphReindexMessage }}</small>
            </article>

            <article class="rag-admin-card wide-card">
              <span class="eyebrow">Wordbook JSON</span>
              <h3>Parse wordbook JSON into Graph RAG nodes and edges</h3>
              <p class="empty-state">
                Internal Graph RAG parser module. It writes into graph-rag.db with
                domain=wordbook and virtual_path metadata, then reuses graph embedding,
                retrieval, and Memory Map.
              </p>
              <label class="graph-csv-field">
                <span>wordbook_json</span>
                <textarea
                  v-model="wordbookJsonDraft"
                  class="rag-textarea"
                  rows="14"
                  spellcheck="false"
                />
              </label>
              <div class="panel-actions">
                <ElButton type="primary" @click="submitWordbookJsonImport">
                  Import Wordbook JSON
                </ElButton>
                <ElButton @click="fillWordbookJsonExample">
                  Load example
                </ElButton>
                <span>{{ wordbookJsonImportMessage }}</span>
              </div>
            </article>
            <article class="rag-admin-card wide-card">
              <span class="eyebrow">CSV 表格导入</span>
              <h3>导入图节点和边（CSV）</h3>
              <p class="empty-state">
                节点 CSV 字段：node_id,name,type,properties_json。
                边 CSV 字段：edge_id,source_node_id,target_node_id,relation_type,evidence,confidence,properties_json。
                导入采用全量校验：有错误则不写入。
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
                  导入 CSV 图数据
                </ElButton>
                <ElButton @click="fillGraphCsvExample">
                  填入示例 CSV
                </ElButton>
                <span>{{ graphCsvImportMessage }}</span>
              </div>
              <ul v-if="graphCsvImportErrors.length > 0" class="graph-error-list">
                <li v-for="error in graphCsvImportErrors" :key="`${error.line}-${error.field}-${error.message}`">
                  第 {{ error.line }} 行 / 字段 {{ error.field }}：{{ error.message }}
                </li>
              </ul>
            </article>

            <article class="rag-admin-card wide-card">
              <span class="eyebrow">结构化导入</span>
              <h3>导入节点和边（JSON）</h3>
              <textarea
                v-model="graphImportDraft"
                class="rag-textarea"
                rows="14"
                spellcheck="false"
              />
              <div class="panel-actions">
                <ElButton type="primary" @click="submitStructuredGraphImport">
                  导入结构化图数据
                </ElButton>
                <span>{{ graphImportMessage }}</span>
              </div>
            </article>
          </div>

          <div
            v-else-if="ragSection === 'search'"
            class="memory-map-grid"
          >
            <article class="memory-map-card">
              <span>图检索（Graph retrieval）</span>
              <strong>query -> embedding -> node/edge vector search -> one-hop subgraph</strong>
              <label class="graph-csv-field">
                <span>检索问题</span>
                <input v-model="graphSearchQuery" aria-label="Graph RAG 检索问题" />
              </label>
              <label class="graph-csv-field">
                <span>Top K</span>
                <input v-model.number="graphSearchTopK" type="number" min="1" max="20" />
              </label>
              <div class="panel-actions">
                <ElButton type="primary" @click="searchGraph">
                  执行图检索
                </ElButton>
                <span>{{ graphSearchMessage }}</span>
              </div>
              <p class="empty-state">
                如果提示未配置 embedding，请先在系统总览配置 VECCORE_EMBEDDING_*，并在“重建索引”页生成图嵌入。
              </p>
            </article>

            <article class="memory-map-card">
              <span>命中结果（Hits）</span>
              <strong>{{ graphSearchResult?.hits.length ?? 0 }} 条命中</strong>
              <div class="chunk-list">
                <button
                  v-for="hit in graphSearchResult?.hits ?? []"
                  :key="hit.embedding_id"
                  type="button"
                  :class="{
                    active:
                      (hit.hit_type === 'node' && hit.node_id === selectedGraphNode?.node_id) ||
                      (hit.hit_type === 'edge' && hit.edge_id === selectedGraphEdge?.edge.edge_id),
                  }"
                  @click="selectGraphSearchHit(hit)"
                >
                  <span>{{ hit.hit_type }} / score {{ hit.score.toFixed(3) }}</span>
                  <strong>
                    {{ hit.node?.name ?? hit.edge?.relation_type ?? hit.embedding_id }}
                  </strong>
                  <small>
                    {{ hit.node_id ?? hit.edge_id }} / {{ hit.model_id }} / {{ hit.dimension }}d
                  </small>
                  <small v-if="hit.edge?.evidence">
                    evidence：{{ hit.edge.evidence }}
                  </small>
                </button>
              </div>
            </article>
          </div>

          <div
            v-else-if="ragSection === 'reindex'"
            class="memory-map-grid"
          >
            <article class="memory-map-card">
              <span>图嵌入（Graph embedding）</span>
              <strong>节点/边 embedding 入库</strong>
              <p>
                Graph RAG 会把节点和边分别写入 graph_node_embeddings 与 graph_edge_embeddings，
                不会混用普通 RAG 的 chunk embeddings。点击后会立即创建后台任务。
              </p>
              <label class="graph-csv-field">
                <span>范围（scope）</span>
                <select v-model="graphReindexScope" aria-label="Graph RAG 图嵌入范围">
                  <option value="stale">仅 stale / missing</option>
                  <option value="model_mismatch">当前模型缺失</option>
                  <option value="all">全部节点和边</option>
                </select>
              </label>
              <div class="panel-actions">
                <ElButton type="primary" @click="reindexGraph">
                  生成图嵌入后台任务
                </ElButton>
                <ElButton @click="graphEmbeddingJobsQuery.refetch()">
                  刷新任务
                </ElButton>
                <span>{{ graphReindexMessage }}</span>
              </div>
            </article>

            <article class="memory-map-card">
              <span>索引状态（Index status）</span>
              <strong>
                {{ graphHealthQuery.data.value?.store?.counts?.node_embeddings ?? 0 }} 节点向量 /
                {{ graphHealthQuery.data.value?.store?.counts?.edge_embeddings ?? 0 }} 边向量
              </strong>
              <div class="connector-meta">
                <span>stale nodes：{{ graphHealthQuery.data.value?.store?.counts?.stale_node_embeddings ?? 0 }}</span>
                <span>stale edges：{{ graphHealthQuery.data.value?.store?.counts?.stale_edge_embeddings ?? 0 }}</span>
                <span>pending jobs：{{ graphHealthQuery.data.value?.store?.counts?.pending_embedding_jobs ?? 0 }}</span>
                <span>embedding：{{ graphHealthQuery.data.value?.modules?.embedding?.status ?? "unconfigured" }}</span>
              </div>
            </article>

            <article class="memory-map-card">
              <span>最新任务（Latest job）</span>
              <strong>{{ latestGraphEmbeddingJob?.status ?? "暂无任务" }}</strong>
              <div v-if="latestGraphEmbeddingJob" class="connector-meta">
                <span>job_id：{{ latestGraphEmbeddingJob.job_id }}</span>
                <span>scope：{{ latestGraphEmbeddingJob.scope }}</span>
                <span>model：{{ latestGraphEmbeddingJob.target_model_id ?? "unknown" }}</span>
                <span>nodes：{{ latestGraphEmbeddingJob.processed_nodes }} / {{ latestGraphEmbeddingJob.total_nodes }}</span>
                <span>edges：{{ latestGraphEmbeddingJob.processed_edges }} / {{ latestGraphEmbeddingJob.total_edges }}</span>
                <span v-if="latestGraphEmbeddingJob.error_message">error：{{ latestGraphEmbeddingJob.error_message }}</span>
              </div>
            </article>

            <article class="memory-map-card">
              <span>任务列表（Jobs）</span>
              <strong>{{ graphEmbeddingJobsQuery.data.value?.count ?? 0 }} 条</strong>
              <div class="chunk-list">
                <button
                  v-for="job in graphEmbeddingJobsQuery.data.value?.jobs ?? []"
                  :key="job.job_id"
                  type="button"
                >
                  <span>{{ job.status }} / {{ job.scope }}</span>
                  <strong>{{ job.processed_nodes + job.processed_edges }} / {{ job.total_nodes + job.total_edges }}</strong>
                  <small>{{ job.target_model_id ?? "unknown model" }} / {{ job.updated_at }}</small>
                </button>
              </div>
            </article>
          </div>

          <div
            v-else-if="ragSection === 'chunks'"
            class="memory-map-grid"
          >
            <article class="memory-map-card wide-card">
              <span>图数据筛选（Graph filters）</span>
              <strong>筛选当前页节点和边</strong>
              <div class="graph-filter-grid">
                <label class="graph-csv-field">
                  <span>节点类型（node type）</span>
                  <input v-model="graphNodeTypeFilter" placeholder="person / project / concept" />
                </label>
                <label class="graph-csv-field">
                  <span>关系类型（relation_type）</span>
                  <input v-model="graphRelationFilter" placeholder="builds / implements" />
                </label>
                <label class="graph-csv-field">
                  <span>关键词</span>
                  <input v-model="graphKeywordFilter" placeholder="名称、ID、证据、属性" />
                </label>
              </div>
            </article>

            <article class="memory-map-card">
              <span>节点编辑（Node edit）</span>
              <strong>{{ selectedGraphNode?.name ?? "请先选择节点" }}</strong>
              <template v-if="selectedGraphNode">
                <label class="graph-csv-field">
                  <span>name</span>
                  <input v-model="graphNodeEditDraft.name" />
                </label>
                <label class="graph-csv-field">
                  <span>type</span>
                  <input v-model="graphNodeEditDraft.type" />
                </label>
                <label class="graph-csv-field">
                  <span>properties JSON</span>
                  <textarea
                    v-model="graphNodeEditDraft.propertiesJson"
                    class="rag-textarea"
                    rows="7"
                    spellcheck="false"
                  />
                </label>
                <div class="panel-actions">
                  <ElButton type="primary" @click="saveSelectedGraphNode">
                    保存节点
                  </ElButton>
                  <ElButton type="danger" @click="deleteSelectedGraphNode">
                    删除节点和相关边
                  </ElButton>
                </div>
              </template>
              <p v-else class="empty-state">
                点击下方节点列表后，可编辑名称、类型和属性。保存后节点嵌入和相关边嵌入会标记为 stale。
              </p>
            </article>

            <article class="memory-map-card">
              <span>边编辑（Edge edit）</span>
              <strong>{{ selectedGraphEdge?.edge.relation_type ?? "请先选择边" }}</strong>
              <template v-if="selectedGraphEdge">
                <label class="graph-csv-field">
                  <span>source_node_id</span>
                  <input v-model="graphEdgeEditDraft.sourceNodeId" />
                </label>
                <label class="graph-csv-field">
                  <span>target_node_id</span>
                  <input v-model="graphEdgeEditDraft.targetNodeId" />
                </label>
                <label class="graph-csv-field">
                  <span>relation_type</span>
                  <input v-model="graphEdgeEditDraft.relationType" />
                </label>
                <label class="graph-csv-field">
                  <span>confidence</span>
                  <input
                    v-model="graphEdgeEditDraft.confidence"
                    type="number"
                    min="0"
                    max="1"
                    step="0.01"
                  />
                </label>
                <label class="graph-csv-field">
                  <span>evidence</span>
                  <textarea
                    v-model="graphEdgeEditDraft.evidence"
                    class="rag-textarea"
                    rows="3"
                    spellcheck="false"
                  />
                </label>
                <label class="graph-csv-field">
                  <span>properties JSON</span>
                  <textarea
                    v-model="graphEdgeEditDraft.propertiesJson"
                    class="rag-textarea"
                    rows="5"
                    spellcheck="false"
                  />
                </label>
                <div class="panel-actions">
                  <ElButton type="primary" @click="saveSelectedGraphEdge">
                    保存边
                  </ElButton>
                  <ElButton type="danger" @click="deleteSelectedGraphEdge">
                    删除边
                  </ElButton>
                </div>
              </template>
              <p v-else class="empty-state">
                点击下方边列表后，可编辑关系、证据、置信度和属性。保存后边嵌入会标记为 stale。
              </p>
            </article>

            <p v-if="graphManageMessage" class="rag-message">
              {{ graphManageMessage }}
            </p>

            <article class="memory-map-card">
              <span>节点列表：点击查看邻居</span>
              <strong>{{ filteredGraphNodes.length }} / {{ graphNodesQuery.data.value?.count ?? 0 }}</strong>
              <div class="chunk-list graph-node-list">
                <button
                  v-for="node in filteredGraphNodes"
                  :key="node.node_id"
                  type="button"
                  :class="{ active: selectedGraphNode?.node_id === node.node_id, searchHit: graphSearchHitNodeIds.has(node.node_id) }"
                  @click="selectGraphNode(node.node_id)"
                >
                  <span>{{ node.node_id }} / {{ node.type }}</span>
                  <strong>{{ node.name }}</strong>
                  <small>
                    <span
                      class="graph-embedding-badge"
                      :class="graphEmbeddingStatusClass(node.embedding_status?.status)"
                    >
                      {{ graphEmbeddingStatusLabel(node.embedding_status?.status) }}
                    </span>
                    {{ graphEmbeddingStatusSummary(node) }} / {{ node.source ?? "unknown_source" }}
                  </small>
                </button>
              </div>
              <p v-if="filteredGraphNodes.length === 0" class="empty-state">
                当前筛选条件下暂无图节点。
              </p>
            </article>

            <article class="memory-map-card">
              <span>边列表（Edges）</span>
              <strong>{{ filteredGraphEdges.length }} / {{ graphEdgesQuery.data.value?.count ?? 0 }}</strong>
              <div class="chunk-list">
                <button
                  v-for="edge in filteredGraphEdges"
                  :key="edge.edge_id"
                  type="button"
                  :class="{ active: selectedGraphEdge?.edge.edge_id === edge.edge_id, searchHit: graphSearchHitEdgeIds.has(edge.edge_id) }"
                  @click="selectGraphEdge(edge.edge_id)"
                >
                  <span>{{ edge.source_node_id }} -[{{ edge.relation_type }}]-> {{ edge.target_node_id }}</span>
                  <strong>{{ edge.edge_id }}</strong>
                  <small>
                    <span
                      class="graph-embedding-badge"
                      :class="graphEmbeddingStatusClass(edge.embedding_status?.status)"
                    >
                      {{ graphEmbeddingStatusLabel(edge.embedding_status?.status) }}
                    </span>
                    {{ graphEmbeddingStatusSummary(edge) }} / {{ edge.evidence ?? "无 evidence" }}
                  </small>
                </button>
              </div>
              <p v-if="filteredGraphEdges.length === 0" class="empty-state">
                当前筛选条件下暂无图边。
              </p>
            </article>
          </div>

          <div v-else class="memory-map-grid">
            <article class="memory-map-card">
              <span>{{ ragSection }}</span>
              <strong>Graph RAG 暂未实现该阶段</strong>
              <p>
                后端已经把该阶段注册为 Graph RAG 模块，但当前仍是占位实现（placeholder）。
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
              <span class="eyebrow">接口网关（Interface Gateway）</span>
              <h2>Agent 连接器（connectors）</h2>
            </div>
            <span class="module-summary">
              当前：{{ interfaceConnectorsQuery.data.value?.active_connector ?? "加载中" }}
            </span>
          </div>

          <div class="interface-summary-grid">
            <article class="interface-summary-card">
              <span>stdio MCP</span>
              <strong>可用</strong>
              <p>保留现有 stdio MCP：scripts/run-mcp-server.ps1 / veccore.interface_gateway.mcp_stdio_server</p>
            </article>
            <article class="interface-summary-card">
              <span>HTTP MCP</span>
              <strong>{{ interfaceConnectorsQuery.data.value?.http_mcp.enabled ? "可用" : "未启用" }}</strong>
              <p>
                endpoint:
                <code>{{ interfaceConnectorsQuery.data.value?.http_mcp.endpoint_url ?? "http://127.0.0.1:8765/mcp" }}</code>
              </p>
            </article>
            <article class="interface-summary-card">
              <span>面向 Agent 的 MCP 工具</span>
              <div class="capability-list">
                <span
                  v-for="tool in interfaceConnectorsQuery.data.value?.http_mcp.tools ?? interfaceConnectorsQuery.data.value?.agent_exposed_tools ?? []"
                  :key="tool"
                >
                  {{ tool }}
                </span>
              </div>
            </article>
            <article class="interface-summary-card">
              <span>仅 WebUI / 管理端可用</span>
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

          <article class="interface-warning-card">
            <strong>无认证风险提示</strong>
            <p>
              {{ interfaceConnectorsQuery.data.value?.http_mcp.unauthenticated_warning }}
            </p>
            <p v-if="interfaceConnectorsQuery.data.value?.http_mcp.host_is_wildcard || interfaceConnectorsQuery.data.value?.http_mcp.host_is_lan_like">
              当前 host 不是 127.0.0.1；同一局域网设备可访问该端点，但请注意当前无认证。
            </p>
          </article>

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
                <span>传输（transport）：{{ connector.transport_id }}</span>
                <span>管理权限：admin {{ connector.permissions.admin ? "已启用" : "已阻止" }}</span>
                <span>调试检索：{{ connector.permissions.debug_search ? "已启用" : "已阻止" }}</span>
              </div>
              <div class="capability-list">
                <span v-for="tool in connector.exposed_tools" :key="tool">
                  {{ tool }}
                </span>
                <span v-if="connector.exposed_tools.length === 0">
                  未暴露 Agent 工具
                </span>
              </div>
            </article>
          </div>
        </section>

        <section v-if="activeSection === 'memory'" class="memory-map-section">
          <div class="section-heading">
            <div>
              <span class="eyebrow">可视化引擎（Visualization）</span>
              <h2>记忆图谱（Memory Map）</h2>
              <p>
                普通 RAG 显示 raw_message -> document -> chunk -> embedding 血缘链路；
                Graph RAG 显示节点、边和一跳邻居。这里不是 raw-md 文件浏览器。
              </p>
            </div>
            <span v-if="!isGraphPipeline" class="module-summary">
              第 {{ memoryPage }} 页 /
              {{ visualizationChunksQuery.data.value?.count ?? 0 }} 个 chunk /
              {{ visualizationGraphQuery.data.value?.count?.nodes ?? 0 }} 个节点
            </span>
            <span v-else class="module-summary">
              {{ graphNodesQuery.data.value?.count ?? 0 }} 个图节点 /
              {{ graphEdgesQuery.data.value?.count ?? 0 }} 条图边
            </span>
          </div>

          <template v-if="!isGraphPipeline">
          <div class="memory-pagination">
            <button type="button" :disabled="memoryPage <= 1" @click="previousMemoryPage">
              上一页
            </button>
            <span>
              第 {{ memoryPage }} 页 / 偏移（offset）{{ visualizationChunksQuery.data.value?.offset ?? memoryOffset }}
            </span>
            <button
              type="button"
              :disabled="!visualizationChunksQuery.data.value?.has_more"
              @click="nextMemoryPage"
            >
              下一页
            </button>
          </div>

          <div class="memory-map-grid">
            <article class="memory-map-card">
              <span>Chunk 状态</span>
              <strong>{{ visualizationChunksQuery.data.value?.view_id ?? "list_chunk_view" }}</strong>
              <p>{{ visualizationChunksQuery.data.value?.message ?? "正在加载记忆列表视图" }}</p>
              <div class="capability-list">
                <span
                  v-for="item in visualizationChunksQuery.data.value?.items ?? []"
                  :key="item.chunk_id"
                >
                  {{ item.status }} / {{ item.chunker_id ?? "fixed_length_chunker" }} /
                  已嵌入 {{ item.embedding_status.embedded_count }} /
                  待更新 {{ item.embedding_status.stale_count }}
                </span>
              </div>
            </article>

            <article class="memory-map-card">
              <span>血缘图（Lineage graph）</span>
              <strong>{{ visualizationGraphQuery.data.value?.view_id ?? "graph_knowledge_view" }}</strong>
              <p>{{ visualizationGraphQuery.data.value?.message ?? "正在加载最小图视图" }}</p>
              <div class="connector-meta">
                <span>节点：{{ visualizationGraphQuery.data.value?.count.nodes ?? 0 }}</span>
                <span>边：{{ visualizationGraphQuery.data.value?.count.edges ?? 0 }}</span>
                <span>状态：{{ visualizationGraphQuery.data.value?.status ?? "加载中" }}</span>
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
                <span>原始消息（raw）：{{ item.raw_message_id ?? "无" }}</span>
                <span>文档（doc）：{{ item.document_id }}</span>
                <span>chunk: {{ item.chunk_id }}</span>
                <span>嵌入记录（embeddings）：{{ item.embedding_status.embedding_count }}</span>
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
              <span>图存储（Graph store）</span>
              <strong>{{ graphHealthQuery.data.value?.store?.store_id ?? "graph_rag_store_sqlite" }}</strong>
              <p>
                Graph RAG 的记忆图谱从 graph-rag.db 读取 graph_nodes 和 graph_edges。
                它不是 raw-md 文件浏览器，也不是普通 chunk 血缘视图。
              </p>
              <div class="connector-meta">
                <span>数据库（db）：{{ graphHealthQuery.data.value?.store?.db_path ?? "data/sqlite/graph-rag.db" }}</span>
                <span>节点：{{ graphHealthQuery.data.value?.store?.counts?.nodes ?? 0 }}</span>
                <span>边：{{ graphHealthQuery.data.value?.store?.counts?.edges ?? 0 }}</span>
              </div>
            </article>

            <p v-if="graphBrowseMessage" class="rag-message error">
              {{ graphBrowseMessage }}
            </p>
          </div>

          <div class="memory-map-grid">
            <article class="memory-map-card">
              <span>节点列表：点击查看邻居</span>
              <strong>{{ graphNodesQuery.data.value?.count ?? 0 }}</strong>
              <div class="chunk-list graph-node-list">
                <button
                  v-for="node in graphNodesQuery.data.value?.nodes ?? []"
                  :key="node.node_id"
                  type="button"
                  :class="{ active: selectedGraphNode?.node_id === node.node_id }"
                  @click="selectGraphNode(node.node_id, true)"
                >
                  <span>{{ node.node_id }} / {{ node.type }}</span>
                  <strong>{{ node.name }}</strong>
                  <small>{{ graphEmbeddingStatusSummary(node) }} / {{ node.source ?? "unknown_source" }}</small>
                </button>
              </div>
            </article>

            <article class="memory-map-card">
              <span>一跳图视图（One-hop graph）</span>
              <strong>{{ selectedGraphNeighbors?.count.neighbor_nodes ?? 0 }} 个邻居</strong>
              <p>
                轻量 SVG 图视图。它不是 Canvas 图编辑器，也不是图向量检索。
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

          <div class="memory-map-grid">
            <article class="memory-map-card graph-canvas-card">
              <span>图谱画布（Graph canvas）</span>
              <strong>{{ graphCanvasNodes.length }} 个节点 / {{ graphCanvasEdges.length }} 条边</strong>
              <p>
                当前显示：{{ graphMemorySourceLabel }}。支持缩放、拖拽、节点点击和边点击；当前使用轻量 SVG，没有新增 G6 依赖。
              </p>
              <div class="graph-canvas-toolbar">
                <button type="button" @click="zoomGraphCanvas(0.15)">放大</button>
                <button type="button" @click="zoomGraphCanvas(-0.15)">缩小</button>
                <button type="button" @click="resetGraphCanvas">重置</button>
              </div>
              <svg
                class="graph-neighbor-svg graph-canvas-svg"
                viewBox="0 0 720 440"
                role="img"
                aria-label="Graph RAG graph canvas"
                @mousedown="startGraphDrag"
                @mousemove="moveGraphDrag"
                @mouseup="stopGraphDrag"
                @mouseleave="stopGraphDrag"
              >
                <defs>
                  <marker
                    id="graph-arrow"
                    viewBox="0 0 10 10"
                    refX="9"
                    refY="5"
                    markerWidth="7"
                    markerHeight="7"
                    orient="auto-start-reverse"
                  >
                    <path d="M 0 0 L 10 5 L 0 10 z" />
                  </marker>
                </defs>
                <g :transform="graphCanvasTransform()">
                  <g
                    v-for="edge in graphCanvasEdges"
                    :key="edge.edge_id"
                    class="graph-edge-group"
                    :class="{ active: selectedGraphEdge?.edge.edge_id === edge.edge_id, searchHit: graphSearchHitEdgeIds.has(edge.edge_id) }"
                    @click.stop="selectGraphEdge(edge.edge_id, true)"
                  >
                    <line
                      v-if="graphNodeById(edge.source_node_id) && graphNodeById(edge.target_node_id)"
                      :x1="graphNodeById(edge.source_node_id)?.x"
                      :y1="graphNodeById(edge.source_node_id)?.y"
                      :x2="graphNodeById(edge.target_node_id)?.x"
                      :y2="graphNodeById(edge.target_node_id)?.y"
                      marker-end="url(#graph-arrow)"
                    />
                    <text
                      v-if="graphNodeById(edge.source_node_id) && graphNodeById(edge.target_node_id)"
                      :x="((graphNodeById(edge.source_node_id)?.x ?? 0) + (graphNodeById(edge.target_node_id)?.x ?? 0)) / 2"
                      :y="((graphNodeById(edge.source_node_id)?.y ?? 0) + (graphNodeById(edge.target_node_id)?.y ?? 0)) / 2"
                      text-anchor="middle"
                    >
                      {{ edge.relation_type }}
                    </text>
                  </g>
                  <g
                    v-for="node in graphCanvasNodes"
                    :key="node.node_id"
                    class="graph-node-group"
                    :class="{ active: selectedGraphNode?.node_id === node.node_id, searchHit: graphSearchHitNodeIds.has(node.node_id) }"
                    @click.stop="selectGraphNode(node.node_id, true)"
                  >
                    <circle :cx="node.x" :cy="node.y" r="30" />
                    <text :x="node.x" :y="node.y + 4" text-anchor="middle">
                      {{ node.name }}
                    </text>
                  </g>
                </g>
              </svg>
              <p v-if="graphCanvasNodes.length === 0" class="empty-state">
                暂无图数据。请先导入结构化表，并生成图嵌入。
              </p>
            </article>

          </div>

          <div v-if="selectedGraphNeighbors" class="memory-map-grid">
            <article class="memory-map-card">
              <span>入边（Incoming edges）</span>
              <strong>{{ selectedGraphNeighbors.count.incoming_edges }}</strong>
              <div class="capability-list">
                <span
                  v-for="edge in selectedGraphNeighbors.incoming_edges"
                  :key="edge.edge_id"
                >
                  {{ edge.source_node_id }} -[{{ edge.relation_type }}]-> {{ edge.target_node_id }}
                </span>
                <span v-if="selectedGraphNeighbors.incoming_edges.length === 0">
                  暂无入边
                </span>
              </div>
            </article>

            <article class="memory-map-card">
              <span>出边（Outgoing edges）</span>
              <strong>{{ selectedGraphNeighbors.count.outgoing_edges }}</strong>
              <div class="capability-list">
                <span
                  v-for="edge in selectedGraphNeighbors.outgoing_edges"
                  :key="edge.edge_id"
                >
                  {{ edge.source_node_id }} -[{{ edge.relation_type }}]-> {{ edge.target_node_id }}
                </span>
                <span v-if="selectedGraphNeighbors.outgoing_edges.length === 0">
                  暂无出边
                </span>
              </div>
            </article>
          </div>
          </template>
        </section>

        <section v-if="activeSection === 'audit'" class="rag-admin-section">
          <div class="section-heading">
            <div>
              <span class="eyebrow">审计日志（Audit Log）</span>
              <h2>操作日志</h2>
            </div>
            <span class="module-summary">{{ auditLogsQuery.data.value?.count ?? 0 }} 条日志</span>
          </div>
          <div class="chunk-list">
            <button
              v-for="log in auditLogsQuery.data.value?.logs ?? []"
              :key="log.audit_id"
              type="button"
            >
              <span>{{ log.surface }} / {{ log.status }}</span>
              <strong>{{ log.action }} -> {{ log.target_type }}</strong>
              <small>{{ log.target_id ?? "无" }} / {{ log.created_at }}</small>
            </button>
          </div>
          <p v-if="(auditLogsQuery.data.value?.logs ?? []).length === 0" class="empty-state">
            暂无操作日志。执行入库、编辑、删除、reindex 或 eval 后会出现记录。
          </p>
        </section>

      </template>

      <ElDialog
        v-model="graphNodeDetailDialogOpen"
        :title="selectedGraphNode ? `节点详情（Node detail）：${selectedGraphNode.name}` : '节点详情（Node detail）'"
        width="720px"
        destroy-on-close
      >
        <template v-if="selectedGraphNode">
          <p>
            {{ selectedGraphNode.node_id }} / {{ selectedGraphNode.type }} /
            来源（source）：{{ selectedGraphNode.source ?? "unknown_source" }}
          </p>
          <div class="connector-meta">
            <span>创建时间：{{ selectedGraphNode.created_at }}</span>
            <span>更新时间：{{ selectedGraphNode.updated_at }}</span>
            <span>embedding：{{ graphEmbeddingStatusSummary(selectedGraphNode) }}</span>
            <span>
              相关边：入边 {{ selectedGraphNeighbors?.count.incoming_edges ?? 0 }} /
              出边 {{ selectedGraphNeighbors?.count.outgoing_edges ?? 0 }}
            </span>
            <span>属性（properties）：{{ JSON.stringify(selectedGraphNode.properties) }}</span>
          </div>
          <div
            v-if="selectedGraphNode.embeddings?.length"
            class="capability-list graph-embedding-list"
          >
            <span
              v-for="embedding in selectedGraphNode.embeddings"
              :key="embedding.embedding_id"
            >
              {{ embedding.status }} / {{ embedding.model_id }} / {{ embedding.dimension }}d
            </span>
          </div>
        </template>
      </ElDialog>

      <ElDialog
        v-model="graphEdgeDetailDialogOpen"
        :title="selectedGraphEdge ? `边详情（Edge detail）：${selectedGraphEdge.edge.relation_type}` : '边详情（Edge detail）'"
        width="720px"
        destroy-on-close
      >
        <template v-if="selectedGraphEdge">
          <p>
            {{ selectedGraphEdge.edge.source_node_id }} -> {{ selectedGraphEdge.edge.target_node_id }}
          </p>
          <div class="connector-meta">
            <span>edge_id：{{ selectedGraphEdge.edge.edge_id }}</span>
            <span>evidence：{{ selectedGraphEdge.edge.evidence ?? "无" }}</span>
            <span>confidence：{{ selectedGraphEdge.edge.confidence ?? "未设置" }}</span>
            <span>source：{{ selectedGraphEdge.edge.source ?? "unknown_source" }}</span>
            <span>properties：{{ JSON.stringify(selectedGraphEdge.edge.properties) }}</span>
            <span>embedding：{{ graphEmbeddingStatusSummary(selectedGraphEdge.edge) }}</span>
          </div>
          <div
            v-if="selectedGraphEdge.embeddings.length"
            class="capability-list graph-embedding-list"
          >
            <span
              v-for="embedding in selectedGraphEdge.embeddings"
              :key="embedding.embedding_id"
            >
              {{ embedding.status }} / {{ embedding.model_id }} / {{ embedding.dimension }}d
            </span>
          </div>
        </template>
      </ElDialog>
    </main>
  </div>
</template>
