<script setup lang="ts">
import { useQuery } from "@tanstack/vue-query";
import { computed, ref, watch } from "vue";

import {
  deleteChunk,
  fetchChunk,
  fetchChunks,
  fetchEvalQueries,
  fetchEvalRuns,
  fetchRagHealth,
  fetchReindexJobs,
  fetchRetrievalLogs,
  hardDeleteChunk,
  ingestMessage,
  reembedChunk,
  reindexEmbeddings,
  restoreChunk,
  runEval,
  searchRag,
  seedEvalQuery,
  updateChunk,
} from "../api/console";
import type {
  EvalRunResponse,
  ChunkStatusFilter,
  RagSearchResponse,
  ReindexScope,
  RetrieverId,
} from "../api/types";
import { runtimeConfig } from "../config/runtime";

const props = defineProps<{
  section?: "ingest" | "search" | "chunks" | "reindex" | "eval";
}>();

const emit = defineEmits<{
  (event: "rag-data-changed"): void;
}>();

const ingestText = ref("UniRAG local RAG admin test memory");
const searchQuery = ref("UniRAG admin");
const topK = ref(5);
const selectedRetriever = ref<RetrieverId>("hybrid_search");
const selectedChunkId = ref("");
const editContent = ref("");
const chunkStatusFilter = ref<ChunkStatusFilter>("all");
const chunkPage = ref(1);
const chunkPageSize = 50;
const reindexScope = ref<ReindexScope>("stale");
const selectedEvalQueryId = ref("");
const actionMessage = ref("");
const actionError = ref("");
const isWorking = ref(false);
const lastSearch = ref<RagSearchResponse | null>(null);
const lastEval = ref<EvalRunResponse | null>(null);

const ragHealthQuery = useQuery({
  queryKey: ["rag-health", runtimeConfig.apiBaseUrl],
  queryFn: () => fetchRagHealth(runtimeConfig.apiBaseUrl),
  refetchInterval: 15_000,
});

const chunksQuery = useQuery({
  queryKey: computed(() => [
    "rag-chunks",
    runtimeConfig.apiBaseUrl,
    chunkStatusFilter.value,
    chunkPage.value,
  ]),
  queryFn: () =>
    fetchChunks(
      runtimeConfig.apiBaseUrl,
      chunkPageSize,
      (chunkPage.value - 1) * chunkPageSize,
      chunkStatusFilter.value,
    ),
});

const retrievalLogsQuery = useQuery({
  queryKey: ["retrieval-logs", runtimeConfig.apiBaseUrl],
  queryFn: () => fetchRetrievalLogs(runtimeConfig.apiBaseUrl),
  refetchInterval: 15_000,
});

const reindexJobsQuery = useQuery({
  queryKey: ["reindex-jobs", runtimeConfig.apiBaseUrl],
  queryFn: () => fetchReindexJobs(runtimeConfig.apiBaseUrl),
  refetchInterval: 15_000,
});

const evalQueriesQuery = useQuery({
  queryKey: ["eval-queries", runtimeConfig.apiBaseUrl],
  queryFn: () => fetchEvalQueries(runtimeConfig.apiBaseUrl),
});

const evalRunsQuery = useQuery({
  queryKey: ["eval-runs", runtimeConfig.apiBaseUrl],
  queryFn: () => fetchEvalRuns(runtimeConfig.apiBaseUrl),
});

const selectedChunkQuery = useQuery({
  queryKey: computed(() => [
    "rag-chunk",
    runtimeConfig.apiBaseUrl,
    selectedChunkId.value,
  ]),
  queryFn: () => fetchChunk(runtimeConfig.apiBaseUrl, selectedChunkId.value, true),
  enabled: computed(() => selectedChunkId.value.length > 0),
});

const selectedChunk = computed(() => selectedChunkQuery.data.value?.chunk);
const isSelectedDeleted = computed(() => Boolean(selectedChunk.value?.deleted_at));
const runtimeModules = computed(() => ragHealthQuery.data.value?.modules ?? {});
const embeddingIndex = computed(() => ragHealthQuery.data.value?.embedding_index);

function isSection(section: NonNullable<typeof props.section>): boolean {
  return props.section === undefined || props.section === section;
}

watch(
  () => selectedChunk.value?.content,
  (content) => {
    editContent.value = content ?? "";
  },
);

watch(chunkStatusFilter, () => {
  chunkPage.value = 1;
});

function setMessage(message: string): void {
  actionMessage.value = message;
  actionError.value = "";
}

function setError(error: unknown): void {
  actionMessage.value = "";
  actionError.value = error instanceof Error ? error.message : String(error);
}

async function refreshChunks(): Promise<void> {
  await chunksQuery.refetch();
  if (selectedChunkId.value) {
    await selectedChunkQuery.refetch();
  }
}

function previousChunkPage(): void {
  chunkPage.value = Math.max(1, chunkPage.value - 1);
}

function nextChunkPage(): void {
  if (chunksQuery.data.value?.has_more) {
    chunkPage.value += 1;
  }
}

async function refreshAdminState(): Promise<void> {
  await Promise.all([
    chunksQuery.refetch(),
    ragHealthQuery.refetch(),
    reindexJobsQuery.refetch(),
    retrievalLogsQuery.refetch(),
    evalQueriesQuery.refetch(),
    evalRunsQuery.refetch(),
  ]);
  if (selectedChunkId.value) {
    await selectedChunkQuery.refetch();
  }
  emit("rag-data-changed");
}

async function refreshRetrievalLogs(): Promise<void> {
  await retrievalLogsQuery.refetch();
}

async function refreshReindexJobs(): Promise<void> {
  await reindexJobsQuery.refetch();
  await ragHealthQuery.refetch();
}

async function refreshEval(): Promise<void> {
  await evalQueriesQuery.refetch();
  await evalRunsQuery.refetch();
}

async function ingest(): Promise<void> {
  const text = ingestText.value.trim();
  if (!text) {
    setError("请输入要入库的文本。");
    return;
  }
  isWorking.value = true;
  try {
    const result = await ingestMessage(runtimeConfig.apiBaseUrl, text);
    if (!result.ok) {
      throw new Error(result.message ?? "入库失败。");
    }
    setMessage(
      result.duplicate
        ? "重复内容已记录，但未创建新的 chunk。"
        : `已入库 ${result.ingested} 个 chunk。`,
    );
    selectedChunkId.value = result.chunk_id ?? result.chunk_ids[0] ?? selectedChunkId.value;
    await refreshChunks();
  } catch (error) {
    setError(error);
  } finally {
    isWorking.value = false;
  }
}

async function search(): Promise<void> {
  const query = searchQuery.value.trim();
  if (!query) {
    setError("请输入检索问题。");
    return;
  }
  isWorking.value = true;
  try {
    const result = await searchRag(
      runtimeConfig.apiBaseUrl,
      query,
      topK.value,
      selectedRetriever.value,
      true,
    );
    if (!result.ok) {
      throw new Error(result.message ?? "检索失败。");
    }
    lastSearch.value = result;
    setMessage(`检索完成，模式：${result.mode}。`);
    await retrievalLogsQuery.refetch();
  } catch (error) {
    setError(error);
  } finally {
    isWorking.value = false;
  }
}

async function seedEval(): Promise<void> {
  const query = searchQuery.value.trim();
  if (!query) {
    setError("创建评估样本前需要先输入检索问题。");
    return;
  }
  if (!selectedChunkId.value) {
    setError("创建评估样本前需要先选择期望命中的 chunk。");
    return;
  }
  isWorking.value = true;
  try {
    const result = await seedEvalQuery(
      runtimeConfig.apiBaseUrl,
      query,
      [selectedChunkId.value],
      [selectedRetriever.value],
    );
    if (!result.ok || !result.eval_query) {
      throw new Error(result.message ?? "创建评估样本失败。");
    }
    selectedEvalQueryId.value = result.eval_query.eval_query_id;
    setMessage("评估样本已创建。");
    await refreshEval();
  } catch (error) {
    setError(error);
  } finally {
    isWorking.value = false;
  }
}

async function runSelectedEval(): Promise<void> {
  if (!selectedEvalQueryId.value) {
    setError("请先选择或创建一个评估问题。");
    return;
  }
  isWorking.value = true;
  try {
    const result = await runEval(
      runtimeConfig.apiBaseUrl,
      selectedEvalQueryId.value,
      selectedRetriever.value,
      topK.value,
    );
    if (!result.ok || !result.run) {
      throw new Error(result.message ?? "评估运行失败。");
    }
    lastEval.value = result;
    setMessage(
      `评估完成：Recall@K ${result.run.recall_at_k.toFixed(2)}，MRR ${result.run.mrr.toFixed(2)}。`,
    );
    await refreshEval();
    await retrievalLogsQuery.refetch();
  } catch (error) {
    setError(error);
  } finally {
    isWorking.value = false;
  }
}

function selectChunk(chunkId: string): void {
  selectedChunkId.value = chunkId;
}

function moduleString(
  module: Record<string, unknown> | undefined,
  key: string,
  fallback: string,
): string {
  const value = module?.[key];
  return typeof value === "string" && value.length > 0 ? value : fallback;
}

async function saveChunk(): Promise<void> {
  if (!selectedChunkId.value) {
    setError("请先选择一个 chunk。");
    return;
  }
  isWorking.value = true;
  try {
    const result = await updateChunk(
      runtimeConfig.apiBaseUrl,
      selectedChunkId.value,
      editContent.value,
    );
    if (!result.ok) {
      throw new Error(result.message ?? "更新失败。");
    }
    setMessage("Chunk 已更新；当前 embedding 已标记为过期。");
    await refreshChunks();
  } catch (error) {
    setError(error);
  } finally {
    isWorking.value = false;
  }
}

async function reembedSelectedChunk(): Promise<void> {
  if (!selectedChunkId.value) {
    setError("请先选择一个 chunk。");
    return;
  }
  isWorking.value = true;
  try {
    const result = await reembedChunk(runtimeConfig.apiBaseUrl, selectedChunkId.value);
    if (!result.ok) {
      throw new Error(result.message ?? "重新嵌入失败。");
    }
    setMessage("Chunk 已重新嵌入。");
    await refreshChunks();
  } catch (error) {
    setError(error);
  } finally {
    isWorking.value = false;
  }
}

async function startReindex(): Promise<void> {
  isWorking.value = true;
  try {
    const result = await reindexEmbeddings(
      runtimeConfig.apiBaseUrl,
      reindexScope.value,
    );
    if (!result.ok && result.job?.status !== "partial_failed") {
      throw new Error(result.message ?? result.job?.error_message ?? "重建索引失败。");
    }
    const job = result.job;
    setMessage(
      job
        ? `重建索引 ${job.status}：${job.succeeded_chunks}/${job.total_chunks} 个 chunk 已嵌入。`
        : "重建索引已完成。",
    );
    await refreshChunks();
    await refreshReindexJobs();
  } catch (error) {
    setError(error);
  } finally {
    isWorking.value = false;
  }
}

async function deleteSelectedChunk(): Promise<void> {
  if (!selectedChunkId.value) {
    setError("请先选择一个 chunk。");
    return;
  }
  isWorking.value = true;
  try {
    const result = await deleteChunk(runtimeConfig.apiBaseUrl, selectedChunkId.value);
    if (!result.ok) {
      throw new Error(result.message ?? "删除失败。");
    }
    setMessage("Chunk 已软删除。");
    await refreshAdminState();
  } catch (error) {
    setError(error);
  } finally {
    isWorking.value = false;
  }
}

async function restoreSelectedChunk(): Promise<void> {
  if (!selectedChunkId.value) {
    setError("请先选择一个 chunk。");
    return;
  }
  isWorking.value = true;
  try {
    const result = await restoreChunk(runtimeConfig.apiBaseUrl, selectedChunkId.value);
    if (!result.ok) {
      throw new Error(result.message ?? "恢复失败。");
    }
    setMessage("Chunk 已恢复；语义检索前需要重新嵌入。");
    await refreshAdminState();
  } catch (error) {
    setError(error);
  } finally {
    isWorking.value = false;
  }
}

async function hardDeleteSelectedChunk(): Promise<void> {
  if (!selectedChunkId.value) {
    setError("请先选择一个 chunk。");
    return;
  }
  const confirmed = window.confirm(
    `确定彻底删除 chunk ${selectedChunkId.value} 吗？这会删除 chunk 及其 embeddings，且不可撤销。`,
  );
  if (!confirmed) {
    return;
  }
  isWorking.value = true;
  try {
    const result = await hardDeleteChunk(
      runtimeConfig.apiBaseUrl,
      selectedChunkId.value,
    );
    if (!result.ok) {
      throw new Error(result.message ?? "彻底删除失败。");
    }
    selectedChunkId.value = "";
    editContent.value = "";
    setMessage("Chunk 已彻底删除。");
    await refreshAdminState();
  } catch (error) {
    setError(error);
  } finally {
    isWorking.value = false;
  }
}
</script>

<template>
  <section class="rag-admin-section">
    <div class="section-heading">
      <div>
        <span class="eyebrow">RAG 调试闭环（Debug Loop）</span>
        <h2>RAG 管理面板（Admin Panel）</h2>
      </div>
      <span class="module-summary">
        {{ chunksQuery.data.value?.count ?? 0 }} 个 {{ chunksQuery.data.value?.status ?? chunkStatusFilter }} chunk
      </span>
    </div>

    <div class="rag-status-row">
      <article class="rag-status-card">
        <span>流程（Pipeline）</span>
        <strong>{{ ragHealthQuery.data.value?.status ?? "加载中" }}</strong>
        <code>{{ ragHealthQuery.data.value?.pipeline?.reranker_id ?? "passthrough_reranker" }}</code>
      </article>
      <article class="rag-status-card">
        <span>向量存储（Vector store）</span>
        <strong>{{ ragHealthQuery.data.value?.vector_store?.vector_store_id ?? "sqlite_blob_vectorstore" }}</strong>
        <code>{{ ragHealthQuery.data.value?.vector_store?.db_path ?? "未加载" }}</code>
      </article>
      <article class="rag-status-card">
        <span>嵌入（Embedding）</span>
        <strong>{{ ragHealthQuery.data.value?.embedding?.ok === true ? "就绪" : "回退" }}</strong>
        <code>{{ String(ragHealthQuery.data.value?.embedding?.model ?? ragHealthQuery.data.value?.embedding?.reason ?? "未配置") }}</code>
      </article>
      <article class="rag-status-card">
        <span>运行模块（Runtime modules）</span>
        <strong>{{ moduleString(runtimeModules.embedding, "id", "openai_compatible_embedding") }}</strong>
        <code>{{ moduleString(runtimeModules.retrieval, "active", "semantic_search") }}</code>
      </article>
      <article class="rag-status-card">
        <span>分块（Chunking）</span>
        <strong>{{ moduleString(runtimeModules.chunking, "id", "fixed_length_chunker") }}</strong>
        <code>
          长度 {{ runtimeModules.chunking?.chunk_size ?? "1200" }} /
          重叠 {{ runtimeModules.chunking?.overlap ?? "120" }}
        </code>
      </article>
      <article class="rag-status-card">
        <span>维度检查（Dimension check）</span>
        <strong>{{ embeddingIndex?.status ?? "未初始化" }}</strong>
        <code>
          {{ embeddingIndex?.requires_reembedding ? "需要重新嵌入" : `维度 ${embeddingIndex?.current_model_dimensions?.join(",") || "等待中"}` }}
        </code>
      </article>
      <article class="rag-status-card">
        <span>重建队列（Reindex queue）</span>
        <strong>{{ ragHealthQuery.data.value?.pending_reembedding_count ?? 0 }} 个待处理</strong>
        <code>
          最近任务：{{ ragHealthQuery.data.value?.latest_reindex_job?.status ?? "无" }}
        </code>
      </article>
    </div>

    <div v-if="actionMessage" class="rag-message">{{ actionMessage }}</div>
    <div v-if="actionError" class="rag-message error">{{ actionError }}</div>

    <div class="rag-admin-grid">
      <article v-if="isSection('ingest')" class="rag-tool-card">
        <h3>文本入库（Ingest text）</h3>
        <textarea v-model="ingestText" rows="6" aria-label="文本入库内容" />
        <button type="button" :disabled="isWorking" @click="ingest">
          写入 RAG
        </button>
        <div v-if="chunksQuery.data.value?.chunks?.length" class="search-result-box">
          <strong>分块预览（Chunking preview）</strong>
          <span>
            {{ moduleString(runtimeModules.chunking, "id", "fixed_length_chunker") }}
            / 长度 {{ runtimeModules.chunking?.chunk_size ?? "1200" }}
            / 重叠 {{ runtimeModules.chunking?.overlap ?? "120" }}
          </span>
          <ol>
            <li
              v-for="chunk in (chunksQuery.data.value?.chunks ?? []).slice(0, 5)"
              :key="chunk.chunk_id"
            >
              <button type="button" @click="selectChunk(chunk.chunk_id)">
                #{{ chunk.chunk_index }} {{ chunk.content_preview }}
              </button>
              <small>
                {{ chunk.chunker_id ?? "fixed_length_chunker" }}
                / 字符 {{ chunk.char_count }}
                / 范围 {{ chunk.start_char ?? 0 }}-{{ chunk.end_char ?? chunk.char_count }}
              </small>
            </li>
          </ol>
        </div>
      </article>

      <article v-if="isSection('search')" class="rag-tool-card">
        <h3>检索测试（Search test）</h3>
        <input v-model="searchQuery" aria-label="检索问题" />
        <label>
          召回策略（Retriever）
          <select v-model="selectedRetriever" aria-label="召回策略">
            <option value="hybrid_search">混合检索（Hybrid search）</option>
            <option value="semantic_search">语义检索（Semantic search）</option>
            <option value="fallback_keyword_only">仅关键词回退（Keyword fallback only）</option>
          </select>
        </label>
        <label>
          Top K
          <input v-model.number="topK" type="number" min="1" max="20" />
        </label>
        <button type="button" :disabled="isWorking" @click="search">
          执行检索
        </button>
        <div v-if="lastSearch" class="search-result-box">
          <strong>{{ lastSearch.retriever_id }} / {{ lastSearch.mode }}</strong>
          <span>重排器（reranker）：{{ lastSearch.reranker.id }}</span>
          <span v-if="lastSearch.fallback_reason">回退原因（fallback）：{{ lastSearch.fallback_reason }}</span>
          <ol>
            <li v-for="result in lastSearch.results" :key="result.chunk_id">
              <button type="button" @click="selectChunk(result.chunk_id)">
                {{ result.content }}
              </button>
              <small>
                得分（score）{{ result.score.toFixed(3) }}
                <template v-if="result.semantic_score !== undefined">
                  / 语义 {{ result.semantic_score.toFixed(3) }}
                </template>
                <template v-if="result.keyword_score !== undefined">
                  / 关键词 {{ result.keyword_score.toFixed(3) }}
                </template>
              </small>
            </li>
          </ol>
        </div>
      </article>

      <article v-if="isSection('eval')" class="rag-tool-card">
        <h3>评估样本（Eval seed）</h3>
        <p class="chunk-meta">
          样本会使用当前检索问题，并把选中的 chunk 作为期望命中结果。
        </p>
        <label>
          评估问题（Eval query）
          <select v-model="selectedEvalQueryId" aria-label="评估问题">
            <option value="">选择评估问题</option>
            <option
              v-for="query in evalQueriesQuery.data.value?.queries ?? []"
              :key="query.eval_query_id"
              :value="query.eval_query_id"
            >
              {{ query.query }}
            </option>
          </select>
        </label>
        <button type="button" :disabled="isWorking || !selectedChunkId" @click="seedEval">
          用选中 chunk 创建样本
        </button>
        <button type="button" :disabled="isWorking || !selectedEvalQueryId" @click="runSelectedEval">
          运行 Recall@K
        </button>
        <button type="button" :disabled="evalRunsQuery.isFetching.value" @click="refreshEval">
          刷新评估
        </button>
        <div v-if="lastEval?.run" class="search-result-box">
          <strong>{{ lastEval.run.retriever }}</strong>
          <span>Recall@K {{ lastEval.run.recall_at_k.toFixed(2) }}</span>
          <span>MRR {{ lastEval.run.mrr.toFixed(2) }}</span>
          <span>nDCG {{ lastEval.run.ndcg.toFixed(2) }}</span>
        </div>
        <div class="chunk-list">
          <button
            v-for="run in evalRunsQuery.data.value?.runs ?? []"
            :key="run.eval_run_id"
            type="button"
          >
            <span>{{ run.retriever }}</span>
            <strong>Recall@K {{ run.recall_at_k.toFixed(2) }}</strong>
            <small>MRR {{ run.mrr.toFixed(2) }} / nDCG {{ run.ndcg.toFixed(2) }}</small>
          </button>
        </div>
      </article>

      <article v-if="isSection('reindex')" class="rag-tool-card">
        <h3>重建嵌入索引（Rebuild embedding index）</h3>
        <label>
          范围（Scope）
          <select v-model="reindexScope" aria-label="重建索引范围">
            <option value="stale">仅过期 chunk</option>
            <option value="model_mismatch">模型不匹配</option>
            <option value="all">全部 active chunk</option>
          </select>
        </label>
        <button type="button" :disabled="isWorking" @click="startReindex">
          开始重建
        </button>
        <button type="button" :disabled="reindexJobsQuery.isFetching.value" @click="refreshReindexJobs">
          刷新任务
        </button>
        <div class="chunk-list">
          <button
            v-for="job in reindexJobsQuery.data.value?.jobs ?? []"
            :key="job.job_id"
            type="button"
          >
            <span>{{ job.scope }} / {{ job.status }}</span>
            <strong>{{ job.succeeded_chunks }} / {{ job.total_chunks }} 已嵌入</strong>
            <small>
              失败 {{ job.failed_chunks }} / {{ job.target_model_id ?? "未配置" }}
            </small>
          </button>
        </div>
      </article>

      <article v-if="isSection('search')" class="rag-tool-card retrieval-log-card">
        <h3>检索日志（Retrieval logs）</h3>
        <button type="button" :disabled="retrievalLogsQuery.isFetching.value" @click="refreshRetrievalLogs">
          刷新日志
        </button>
        <div class="chunk-list">
          <button
            v-for="log in retrievalLogsQuery.data.value?.logs ?? []"
            :key="log.retrieval_id"
            type="button"
          >
            <span>{{ log.caller }} / {{ log.mode }}</span>
            <strong>{{ log.query }}</strong>
            <small>{{ log.reranker_id }} / top {{ log.top_k }}</small>
          </button>
        </div>
      </article>

      <article v-if="isSection('chunks')" class="rag-tool-card chunk-list-card">
        <h3>Chunk 管理（Chunks）</h3>
        <div class="chunk-filter-row">
          <label>
            状态（Status）
            <select v-model="chunkStatusFilter" aria-label="Chunk 状态筛选">
              <option value="all">全部 chunk</option>
              <option value="active">Active chunk</option>
              <option value="embedded">已嵌入（Embedded）</option>
              <option value="needs_embedding">需要嵌入（Needs embedding）</option>
              <option value="stale">过期嵌入（Stale embeddings）</option>
              <option value="deleted">已软删除（Soft-deleted）</option>
            </select>
          </label>
          <button type="button" :disabled="chunksQuery.isFetching.value" @click="refreshChunks">
            刷新 chunk
          </button>
        </div>
        <div class="chunk-filter-row">
          <button type="button" :disabled="chunkPage <= 1" @click="previousChunkPage">
            上一页
          </button>
          <span>
            第 {{ chunkPage }} 页 / 偏移 {{ chunksQuery.data.value?.offset ?? (chunkPage - 1) * chunkPageSize }}
          </span>
          <button
            type="button"
            :disabled="!chunksQuery.data.value?.has_more"
            @click="nextChunkPage"
          >
            下一页
          </button>
        </div>
        <div class="chunk-list">
          <button
            v-for="chunk in chunksQuery.data.value?.chunks ?? []"
            :key="chunk.chunk_id"
            type="button"
            :class="{ active: selectedChunkId === chunk.chunk_id }"
            @click="selectChunk(chunk.chunk_id)"
          >
            <span>{{ chunk.status }}</span>
            <strong>{{ chunk.content_preview }}</strong>
            <small>
              {{ chunk.chunker_id ?? "fixed_length_chunker" }} /
              已嵌入 {{ chunk.embedded_count }} / 过期 {{ chunk.stale_count }}
            </small>
          </button>
        </div>
      </article>

      <article v-if="isSection('chunks')" class="rag-tool-card chunk-editor-card">
        <h3>Chunk 详情（Chunk detail）</h3>
        <p v-if="!selectedChunkId" class="empty-state">请选择一个 chunk 进行编辑。</p>
        <template v-else>
          <code>{{ selectedChunkId }}</code>
          <p class="chunk-meta">
            状态：{{ selectedChunk?.status ?? "加载中" }}
            / 分块器：{{ selectedChunk?.chunker_id ?? "fixed_length_chunker" }}
            / 范围 {{ selectedChunk?.start_char ?? 0 }}-{{ selectedChunk?.end_char ?? selectedChunk?.char_count ?? 0 }}
          </p>
          <textarea v-model="editContent" rows="10" aria-label="Chunk 内容" />
          <div class="chunk-actions">
            <button type="button" :disabled="isWorking || isSelectedDeleted" @click="saveChunk">
              保存编辑
            </button>
            <button type="button" :disabled="isWorking || isSelectedDeleted" @click="reembedSelectedChunk">
              重新嵌入
            </button>
            <button type="button" class="danger" :disabled="isWorking || isSelectedDeleted" @click="deleteSelectedChunk">
              软删除
            </button>
            <button type="button" :disabled="isWorking || !isSelectedDeleted" @click="restoreSelectedChunk">
              恢复
            </button>
            <button type="button" class="danger" :disabled="isWorking" @click="hardDeleteSelectedChunk">
              彻底删除
            </button>
          </div>
          <ul class="embedding-list">
            <li
              v-for="embedding in selectedChunk?.embeddings ?? []"
              :key="embedding.embedding_id"
            >
              {{ embedding.status }} · {{ embedding.model_id }} · {{ embedding.dimension }}d
            </li>
          </ul>
        </template>
      </article>
    </div>
  </section>
</template>
