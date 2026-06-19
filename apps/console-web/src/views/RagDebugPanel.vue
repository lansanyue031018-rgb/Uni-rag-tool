<script setup lang="ts">
import { useQuery } from "@tanstack/vue-query";
import { computed, ref, watch } from "vue";

import {
  deleteChunk,
  fetchChunk,
  fetchChunks,
  fetchRagHealth,
  fetchReindexJobs,
  fetchRetrievalLogs,
  ingestMessage,
  reembedChunk,
  reindexEmbeddings,
  searchRag,
  updateChunk,
} from "../api/console";
import type { RagSearchResponse, ReindexScope } from "../api/types";
import { runtimeConfig } from "../config/runtime";

const ingestText = ref("UniRAG local RAG admin test memory");
const searchQuery = ref("UniRAG admin");
const topK = ref(5);
const selectedChunkId = ref("");
const editContent = ref("");
const reindexScope = ref<ReindexScope>("stale");
const actionMessage = ref("");
const actionError = ref("");
const isWorking = ref(false);
const lastSearch = ref<RagSearchResponse | null>(null);

const ragHealthQuery = useQuery({
  queryKey: ["rag-health", runtimeConfig.apiBaseUrl],
  queryFn: () => fetchRagHealth(runtimeConfig.apiBaseUrl),
  refetchInterval: 15_000,
});

const chunksQuery = useQuery({
  queryKey: ["rag-chunks", runtimeConfig.apiBaseUrl],
  queryFn: () => fetchChunks(runtimeConfig.apiBaseUrl),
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

const selectedChunkQuery = useQuery({
  queryKey: computed(() => [
    "rag-chunk",
    runtimeConfig.apiBaseUrl,
    selectedChunkId.value,
  ]),
  queryFn: () => fetchChunk(runtimeConfig.apiBaseUrl, selectedChunkId.value),
  enabled: computed(() => selectedChunkId.value.length > 0),
});

const selectedChunk = computed(() => selectedChunkQuery.data.value?.chunk);
const runtimeModules = computed(() => ragHealthQuery.data.value?.modules ?? {});
const embeddingIndex = computed(() => ragHealthQuery.data.value?.embedding_index);

watch(
  () => selectedChunk.value?.content,
  (content) => {
    editContent.value = content ?? "";
  },
);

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

async function refreshRetrievalLogs(): Promise<void> {
  await retrievalLogsQuery.refetch();
}

async function refreshReindexJobs(): Promise<void> {
  await reindexJobsQuery.refetch();
  await ragHealthQuery.refetch();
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
    const result = await searchRag(runtimeConfig.apiBaseUrl, query, topK.value);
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
    selectedChunkId.value = "";
    editContent.value = "";
    setMessage("Chunk soft-deleted.");
    await refreshChunks();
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
        {{ chunksQuery.data.value?.count ?? 0 }} active chunks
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
      <article class="rag-tool-card">
        <h3>Ingest text</h3>
        <textarea v-model="ingestText" rows="6" aria-label="Ingest text" />
        <button type="button" :disabled="isWorking" @click="ingest">
          Ingest into RAG
        </button>
      </article>

      <article class="rag-tool-card">
        <h3>Search test</h3>
        <input v-model="searchQuery" aria-label="Search query" />
        <label>
          Top K
          <input v-model.number="topK" type="number" min="1" max="20" />
        </label>
        <button type="button" :disabled="isWorking" @click="search">
          Run retrieval
        </button>
        <div v-if="lastSearch" class="search-result-box">
          <strong>{{ lastSearch.mode }}</strong>
          <span>reranker: {{ lastSearch.reranker.id }}</span>
          <span v-if="lastSearch.fallback_reason">fallback: {{ lastSearch.fallback_reason }}</span>
          <ol>
            <li v-for="result in lastSearch.results" :key="result.chunk_id">
              <button type="button" @click="selectChunk(result.chunk_id)">
                {{ result.content }}
              </button>
            </li>
          </ol>
        </div>
      </article>

      <article class="rag-tool-card">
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

      <article class="rag-tool-card retrieval-log-card">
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

      <article class="rag-tool-card chunk-list-card">
        <h3>Chunks</h3>
        <button type="button" :disabled="chunksQuery.isFetching.value" @click="refreshChunks">
          Refresh chunks
        </button>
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
              embedded {{ chunk.embedded_count }} / stale {{ chunk.stale_count }}
            </small>
          </button>
        </div>
      </article>

      <article class="rag-tool-card chunk-editor-card">
        <h3>Chunk detail</h3>
        <p v-if="!selectedChunkId" class="empty-state">Select a chunk to edit.</p>
        <template v-else>
          <code>{{ selectedChunkId }}</code>
          <p class="chunk-meta">
            status: {{ selectedChunk?.status ?? "loading" }}
          </p>
          <textarea v-model="editContent" rows="10" aria-label="Chunk content" />
          <div class="chunk-actions">
            <button type="button" :disabled="isWorking" @click="saveChunk">
              Save edit
            </button>
            <button type="button" :disabled="isWorking" @click="reembedSelectedChunk">
              Re-embed
            </button>
            <button type="button" class="danger" :disabled="isWorking" @click="deleteSelectedChunk">
              Soft delete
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
