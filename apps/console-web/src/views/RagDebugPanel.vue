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
    setError("Ingest text is required.");
    return;
  }
  isWorking.value = true;
  try {
    const result = await ingestMessage(runtimeConfig.apiBaseUrl, text);
    if (!result.ok) {
      throw new Error(result.message ?? "Ingest failed.");
    }
    setMessage(
      result.duplicate
        ? "Duplicate content recorded without creating a new chunk."
        : `Ingested ${result.ingested} chunk(s).`,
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
    setError("Search query is required.");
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
      throw new Error(result.message ?? "Search failed.");
    }
    lastSearch.value = result;
    setMessage(`Search completed with ${result.mode}.`);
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
    setError("Search query is required before seeding eval.");
    return;
  }
  if (!selectedChunkId.value) {
    setError("Select the expected chunk before seeding eval.");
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
      throw new Error(result.message ?? "Eval seed failed.");
    }
    selectedEvalQueryId.value = result.eval_query.eval_query_id;
    setMessage("Eval seed created.");
    await refreshEval();
  } catch (error) {
    setError(error);
  } finally {
    isWorking.value = false;
  }
}

async function runSelectedEval(): Promise<void> {
  if (!selectedEvalQueryId.value) {
    setError("Select or create an eval query first.");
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
      throw new Error(result.message ?? "Eval run failed.");
    }
    lastEval.value = result;
    setMessage(
      `Eval completed: Recall@K ${result.run.recall_at_k.toFixed(2)}, MRR ${result.run.mrr.toFixed(2)}.`,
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
    setError("Select a chunk first.");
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
      throw new Error(result.message ?? "Update failed.");
    }
    setMessage("Chunk updated; embedding is now stale.");
    await refreshChunks();
  } catch (error) {
    setError(error);
  } finally {
    isWorking.value = false;
  }
}

async function reembedSelectedChunk(): Promise<void> {
  if (!selectedChunkId.value) {
    setError("Select a chunk first.");
    return;
  }
  isWorking.value = true;
  try {
    const result = await reembedChunk(runtimeConfig.apiBaseUrl, selectedChunkId.value);
    if (!result.ok) {
      throw new Error(result.message ?? "Re-embedding failed.");
    }
    setMessage("Chunk re-embedded.");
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
      throw new Error(result.message ?? result.job?.error_message ?? "Reindex failed.");
    }
    const job = result.job;
    setMessage(
      job
        ? `Reindex ${job.status}: ${job.succeeded_chunks}/${job.total_chunks} chunks embedded.`
        : "Reindex completed.",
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
    setError("Select a chunk first.");
    return;
  }
  isWorking.value = true;
  try {
    const result = await deleteChunk(runtimeConfig.apiBaseUrl, selectedChunkId.value);
    if (!result.ok) {
      throw new Error(result.message ?? "Delete failed.");
    }
    setMessage("Chunk soft-deleted.");
    await refreshAdminState();
  } catch (error) {
    setError(error);
  } finally {
    isWorking.value = false;
  }
}

async function restoreSelectedChunk(): Promise<void> {
  if (!selectedChunkId.value) {
    setError("Select a chunk first.");
    return;
  }
  isWorking.value = true;
  try {
    const result = await restoreChunk(runtimeConfig.apiBaseUrl, selectedChunkId.value);
    if (!result.ok) {
      throw new Error(result.message ?? "Restore failed.");
    }
    setMessage("Chunk restored; re-embedding is required before semantic retrieval.");
    await refreshAdminState();
  } catch (error) {
    setError(error);
  } finally {
    isWorking.value = false;
  }
}

async function hardDeleteSelectedChunk(): Promise<void> {
  if (!selectedChunkId.value) {
    setError("Select a chunk first.");
    return;
  }
  const confirmed = window.confirm(
    `Permanently delete chunk ${selectedChunkId.value}? This removes the chunk and its embeddings and cannot be undone.`,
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
      throw new Error(result.message ?? "Permanent delete failed.");
    }
    selectedChunkId.value = "";
    editContent.value = "";
    setMessage("Chunk permanently deleted.");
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
        <span class="eyebrow">RAG DEBUG LOOP</span>
        <h2>RAG admin panel</h2>
      </div>
      <span class="module-summary">
        {{ chunksQuery.data.value?.count ?? 0 }} {{ chunksQuery.data.value?.status ?? chunkStatusFilter }} chunks
      </span>
    </div>

    <div class="rag-status-row">
      <article class="rag-status-card">
        <span>Pipeline</span>
        <strong>{{ ragHealthQuery.data.value?.status ?? "loading" }}</strong>
        <code>{{ ragHealthQuery.data.value?.pipeline?.reranker_id ?? "passthrough_reranker" }}</code>
      </article>
      <article class="rag-status-card">
        <span>Vector store</span>
        <strong>{{ ragHealthQuery.data.value?.vector_store?.vector_store_id ?? "sqlite_blob_vectorstore" }}</strong>
        <code>{{ ragHealthQuery.data.value?.vector_store?.db_path ?? "not loaded" }}</code>
      </article>
      <article class="rag-status-card">
        <span>Embedding</span>
        <strong>{{ ragHealthQuery.data.value?.embedding?.ok === true ? "ready" : "fallback" }}</strong>
        <code>{{ String(ragHealthQuery.data.value?.embedding?.model ?? ragHealthQuery.data.value?.embedding?.reason ?? "unconfigured") }}</code>
      </article>
      <article class="rag-status-card">
        <span>Runtime modules</span>
        <strong>{{ moduleString(runtimeModules.embedding, "id", "openai_compatible_embedding") }}</strong>
        <code>{{ moduleString(runtimeModules.retrieval, "active", "semantic_search") }}</code>
      </article>
      <article class="rag-status-card">
        <span>Chunking</span>
        <strong>{{ moduleString(runtimeModules.chunking, "id", "fixed_length_chunker") }}</strong>
        <code>
          size {{ runtimeModules.chunking?.chunk_size ?? "1200" }} /
          overlap {{ runtimeModules.chunking?.overlap ?? "120" }}
        </code>
      </article>
      <article class="rag-status-card">
        <span>Dimension check</span>
        <strong>{{ embeddingIndex?.status ?? "uninitialized" }}</strong>
        <code>
          {{ embeddingIndex?.requires_reembedding ? "re-embedding required" : `dims ${embeddingIndex?.current_model_dimensions?.join(",") || "pending"}` }}
        </code>
      </article>
      <article class="rag-status-card">
        <span>Reindex queue</span>
        <strong>{{ ragHealthQuery.data.value?.pending_reembedding_count ?? 0 }} pending</strong>
        <code>
          latest: {{ ragHealthQuery.data.value?.latest_reindex_job?.status ?? "none" }}
        </code>
      </article>
    </div>

    <div v-if="actionMessage" class="rag-message">{{ actionMessage }}</div>
    <div v-if="actionError" class="rag-message error">{{ actionError }}</div>

    <div class="rag-admin-grid">
      <article v-if="isSection('ingest')" class="rag-tool-card">
        <h3>Ingest text</h3>
        <textarea v-model="ingestText" rows="6" aria-label="Ingest text" />
        <button type="button" :disabled="isWorking" @click="ingest">
          Ingest into RAG
        </button>
        <div v-if="chunksQuery.data.value?.chunks?.length" class="search-result-box">
          <strong>Chunking preview</strong>
          <span>
            {{ moduleString(runtimeModules.chunking, "id", "fixed_length_chunker") }}
            / size {{ runtimeModules.chunking?.chunk_size ?? "1200" }}
            / overlap {{ runtimeModules.chunking?.overlap ?? "120" }}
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
                / chars {{ chunk.char_count }}
                / range {{ chunk.start_char ?? 0 }}-{{ chunk.end_char ?? chunk.char_count }}
              </small>
            </li>
          </ol>
        </div>
      </article>

      <article v-if="isSection('search')" class="rag-tool-card">
        <h3>Search test</h3>
        <input v-model="searchQuery" aria-label="Search query" />
        <label>
          Retriever
          <select v-model="selectedRetriever" aria-label="Retriever strategy">
            <option value="hybrid_search">Hybrid search</option>
            <option value="semantic_search">Semantic search</option>
            <option value="fallback_keyword_only">Keyword fallback only</option>
          </select>
        </label>
        <label>
          Top K
          <input v-model.number="topK" type="number" min="1" max="20" />
        </label>
        <button type="button" :disabled="isWorking" @click="search">
          Run retrieval
        </button>
        <div v-if="lastSearch" class="search-result-box">
          <strong>{{ lastSearch.retriever_id }} / {{ lastSearch.mode }}</strong>
          <span>reranker: {{ lastSearch.reranker.id }}</span>
          <span v-if="lastSearch.fallback_reason">fallback: {{ lastSearch.fallback_reason }}</span>
          <ol>
            <li v-for="result in lastSearch.results" :key="result.chunk_id">
              <button type="button" @click="selectChunk(result.chunk_id)">
                {{ result.content }}
              </button>
              <small>
                score {{ result.score.toFixed(3) }}
                <template v-if="result.semantic_score !== undefined">
                  / semantic {{ result.semantic_score.toFixed(3) }}
                </template>
                <template v-if="result.keyword_score !== undefined">
                  / keyword {{ result.keyword_score.toFixed(3) }}
                </template>
              </small>
            </li>
          </ol>
        </div>
      </article>

      <article v-if="isSection('eval')" class="rag-tool-card">
        <h3>Eval seed</h3>
        <p class="chunk-meta">
          Seed uses the current search query and selected chunk as expected result.
        </p>
        <label>
          Eval query
          <select v-model="selectedEvalQueryId" aria-label="Eval query">
            <option value="">Select eval query</option>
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
          Seed from selected chunk
        </button>
        <button type="button" :disabled="isWorking || !selectedEvalQueryId" @click="runSelectedEval">
          Run Recall@K
        </button>
        <button type="button" :disabled="evalRunsQuery.isFetching.value" @click="refreshEval">
          Refresh eval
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
        <h3>Rebuild embedding index</h3>
        <label>
          Scope
          <select v-model="reindexScope" aria-label="Reindex scope">
            <option value="stale">Stale chunks only</option>
            <option value="model_mismatch">Model mismatch</option>
            <option value="all">All active chunks</option>
          </select>
        </label>
        <button type="button" :disabled="isWorking" @click="startReindex">
          Start rebuild
        </button>
        <button type="button" :disabled="reindexJobsQuery.isFetching.value" @click="refreshReindexJobs">
          Refresh jobs
        </button>
        <div class="chunk-list">
          <button
            v-for="job in reindexJobsQuery.data.value?.jobs ?? []"
            :key="job.job_id"
            type="button"
          >
            <span>{{ job.scope }} / {{ job.status }}</span>
            <strong>{{ job.succeeded_chunks }} / {{ job.total_chunks }} embedded</strong>
            <small>
              failed {{ job.failed_chunks }} 路 {{ job.target_model_id ?? "unconfigured" }}
            </small>
          </button>
        </div>
      </article>

      <article v-if="isSection('search')" class="rag-tool-card retrieval-log-card">
        <h3>Retrieval logs</h3>
        <button type="button" :disabled="retrievalLogsQuery.isFetching.value" @click="refreshRetrievalLogs">
          Refresh logs
        </button>
        <div class="chunk-list">
          <button
            v-for="log in retrievalLogsQuery.data.value?.logs ?? []"
            :key="log.retrieval_id"
            type="button"
          >
            <span>{{ log.caller }} / {{ log.mode }}</span>
            <strong>{{ log.query }}</strong>
            <small>{{ log.reranker_id }} 路 top {{ log.top_k }}</small>
          </button>
        </div>
      </article>

      <article v-if="isSection('chunks')" class="rag-tool-card chunk-list-card">
        <h3>Chunks</h3>
        <div class="chunk-filter-row">
          <label>
            Status
            <select v-model="chunkStatusFilter" aria-label="Chunk status filter">
              <option value="all">All chunks</option>
              <option value="active">Active chunks</option>
              <option value="embedded">Embedded</option>
              <option value="needs_embedding">Needs embedding</option>
              <option value="stale">Stale embeddings</option>
              <option value="deleted">Soft-deleted</option>
            </select>
          </label>
          <button type="button" :disabled="chunksQuery.isFetching.value" @click="refreshChunks">
            Refresh chunks
          </button>
        </div>
        <div class="chunk-filter-row">
          <button type="button" :disabled="chunkPage <= 1" @click="previousChunkPage">
            Previous page
          </button>
          <span>
            Page {{ chunkPage }} / offset {{ chunksQuery.data.value?.offset ?? (chunkPage - 1) * chunkPageSize }}
          </span>
          <button
            type="button"
            :disabled="!chunksQuery.data.value?.has_more"
            @click="nextChunkPage"
          >
            Next page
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
              embedded {{ chunk.embedded_count }} / stale {{ chunk.stale_count }}
            </small>
          </button>
        </div>
      </article>

      <article v-if="isSection('chunks')" class="rag-tool-card chunk-editor-card">
        <h3>Chunk detail</h3>
        <p v-if="!selectedChunkId" class="empty-state">Select a chunk to edit.</p>
        <template v-else>
          <code>{{ selectedChunkId }}</code>
          <p class="chunk-meta">
            status: {{ selectedChunk?.status ?? "loading" }}
            / chunker: {{ selectedChunk?.chunker_id ?? "fixed_length_chunker" }}
            / range {{ selectedChunk?.start_char ?? 0 }}-{{ selectedChunk?.end_char ?? selectedChunk?.char_count ?? 0 }}
          </p>
          <textarea v-model="editContent" rows="10" aria-label="Chunk content" />
          <div class="chunk-actions">
            <button type="button" :disabled="isWorking || isSelectedDeleted" @click="saveChunk">
              Save edit
            </button>
            <button type="button" :disabled="isWorking || isSelectedDeleted" @click="reembedSelectedChunk">
              Re-embed
            </button>
            <button type="button" class="danger" :disabled="isWorking || isSelectedDeleted" @click="deleteSelectedChunk">
              Soft delete
            </button>
            <button type="button" :disabled="isWorking || !isSelectedDeleted" @click="restoreSelectedChunk">
              Restore
            </button>
            <button type="button" class="danger" :disabled="isWorking" @click="hardDeleteSelectedChunk">
              Delete permanently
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
