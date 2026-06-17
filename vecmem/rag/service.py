"""Minimal ingest, retrieve, rerank RAG service."""

from __future__ import annotations

from typing import Any, Protocol

from vecmem.embedding.openai_compatible import (
    EmbeddingConfigurationError,
    EmbeddingVector,
    OpenAICompatibleEmbedder,
)
from vecmem.retrieval.rerank import PassthroughReranker
from vecmem.vectorstores.sqlite_blob import SQLiteBlobVectorStore

from .config import RagRuntimeConfig


class Embedder(Protocol):
    model: str

    def health(self) -> dict[str, object]:
        ...

    def embed(self, texts: list[str]) -> list[EmbeddingVector]:
        ...


class RagService:
    def __init__(
        self,
        *,
        store: SQLiteBlobVectorStore,
        embedder: Embedder | None,
        reranker: PassthroughReranker | None = None,
        embedding_config_error: str | None = None,
    ) -> None:
        self.store = store
        self.embedder = embedder
        self.reranker = reranker or PassthroughReranker()
        self.embedding_config_error = embedding_config_error

    def close(self) -> None:
        self.store.close()

    def health(self) -> dict[str, object]:
        store_health = self.store.health()
        embedding_health: dict[str, object]
        if self.embedder is None:
            embedding_health = {
                "ok": False,
                "status": "unconfigured",
                "reason": self.embedding_config_error
                or "embedding env vars are not fully configured",
            }
        else:
            embedding_health = self.embedder.health()
        return {
            "status": "ok" if store_health.get("ok") else "degraded",
            "pipeline": {
                "steps": ["retrieve", "rerank", "response"],
                "retrieval": ["semantic", "keyword_fallback"],
                "reranker_id": self.reranker.reranker_id,
            },
            "embedding": embedding_health,
            "vector_store": store_health,
        }

    def ingest_demo(
        self,
        *,
        texts: list[str],
        source: str = "demo",
    ) -> dict[str, object]:
        clean_texts = [text.strip() for text in texts if text and text.strip()]
        if not clean_texts:
            return {
                "ok": False,
                "code": "EMPTY_INGEST",
                "message": "texts must contain at least one non-empty item",
            }

        chunk_ids: list[str] = []
        for text in clean_texts:
            raw_message_id = self.store.add_raw_message(content=text, source=source)
            ids = self.store.add_document_with_chunk(
                content=text,
                source=source,
                metadata={"raw_message_id": raw_message_id},
            )
            chunk_ids.append(ids["chunk_id"])

        embedding_records: list[dict[str, object]] = []
        embedding_error: str | None = None
        if self.embedder is None:
            embedding_error = self.embedding_config_error or "embedding is not configured"
        else:
            try:
                vectors = self.embedder.embed(clean_texts)
                for chunk_id, vector in zip(chunk_ids, vectors):
                    embedding_records.append(
                        self.store.upsert_embedding(
                            chunk_id=chunk_id,
                            embedding_id=vector.embedding_id,
                            model_id=vector.model_id,
                            vector=vector.vector,
                        )
                    )
            except Exception as exc:  # pragma: no cover - exact upstream errors vary
                embedding_error = str(exc)

        return {
            "ok": True,
            "ingested": len(chunk_ids),
            "chunk_ids": chunk_ids,
            "embedding": {
                "ok": embedding_error is None,
                "error": embedding_error,
                "records": embedding_records,
            },
        }

    def search(
        self,
        *,
        query: str,
        top_k: int = 5,
    ) -> dict[str, object]:
        clean_query = query.strip()
        if not clean_query:
            return {
                "ok": False,
                "code": "EMPTY_QUERY",
                "message": "query must be non-empty",
            }
        bounded_top_k = max(1, min(int(top_k), 20))
        fallback_reason: str | None = None
        mode = "semantic"
        hits: list[dict[str, Any]] = []

        if self.embedder is None:
            fallback_reason = self.embedding_config_error or "embedding is not configured"
        else:
            try:
                query_vector = self.embedder.embed([clean_query])[0]
                hits = self.store.vector_search(
                    query_vector=query_vector.vector,
                    model_id=query_vector.model_id,
                    top_k=bounded_top_k,
                )
                if not hits:
                    fallback_reason = "semantic search returned no hits"
            except Exception as exc:
                fallback_reason = str(exc)

        if fallback_reason is not None:
            mode = "keyword_fallback"
            hits = self.store.keyword_search(query=clean_query, top_k=bounded_top_k)

        reranked = self.reranker.rerank(query=clean_query, hits=hits)
        self.store.log_retrieval(
            query=clean_query,
            mode=mode,
            top_k=bounded_top_k,
            reranker_id=self.reranker.reranker_id,
            fallback_reason=fallback_reason,
        )
        return {
            "ok": True,
            "query": clean_query,
            "mode": mode,
            "fallback_reason": fallback_reason,
            "top_k": bounded_top_k,
            "reranker": {
                "id": self.reranker.reranker_id,
                "called": True,
            },
            "results": reranked,
        }


def build_default_rag_service(config: RagRuntimeConfig | None = None) -> RagService:
    runtime_config = config or RagRuntimeConfig.from_env()
    store = SQLiteBlobVectorStore(runtime_config.db_path)
    embedder: OpenAICompatibleEmbedder | None = None
    embedding_config_error: str | None = None
    if runtime_config.has_embedding_config:
        try:
            embedder = OpenAICompatibleEmbedder(
                api_base=runtime_config.embedding_api_base or "",
                api_key=runtime_config.embedding_api_key or "",
                model=runtime_config.embedding_model or "",
                timeout_seconds=runtime_config.embedding_timeout_seconds,
            )
        except EmbeddingConfigurationError as exc:
            embedding_config_error = str(exc)
    else:
        embedding_config_error = (
            "VECMEM_EMBEDDING_API_BASE, VECMEM_EMBEDDING_API_KEY, "
            "and VECMEM_EMBEDDING_MODEL are required for semantic search"
        )
    return RagService(
        store=store,
        embedder=embedder,
        embedding_config_error=embedding_config_error,
    )
