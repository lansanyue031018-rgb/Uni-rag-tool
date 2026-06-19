"""Minimal ingest, retrieve, rerank RAG service."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol

from vecmem.embedding.openai_compatible import (
    EmbeddingConfigurationError,
    EmbeddingVector,
    OpenAICompatibleEmbedder,
)
from vecmem.retrieval.rerank import PassthroughReranker
from vecmem.vectorstores.sqlite_blob import SQLiteBlobVectorStore, content_hash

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
        raw_md_dir: str = "data/raw-md",
    ) -> None:
        self.store = store
        self.embedder = embedder
        self.reranker = reranker or PassthroughReranker()
        self.embedding_config_error = embedding_config_error
        self.raw_md_dir = Path(raw_md_dir)

    def close(self) -> None:
        self.store.close()

    def health(self) -> dict[str, object]:
        store_health = self.store.health()
        embedding_health: dict[str, object]
        current_model_id: str | None = None
        if self.embedder is None:
            embedding_health = {
                "ok": False,
                "status": "unconfigured",
                "reason": self.embedding_config_error
                or "embedding env vars are not fully configured",
            }
        else:
            current_model_id = self.embedder.model
            embedding_health = self.embedder.health()
        embedding_index = self.store.embedding_index_summary(
            current_model_id=current_model_id,
        )
        pending_reembedding_count = self.store.pending_reembedding_count(
            current_model_id=current_model_id,
        )
        latest_reindex_job = self.store.latest_embedding_job()
        pending_embedding_jobs = self.store.embedding_job_count(
            statuses={"pending", "running"},
        )
        embedding_module_id = (
            getattr(self.embedder, "module_id", "openai_compatible_embedding")
            if self.embedder is not None
            else "openai_compatible_embedding"
        )
        return {
            "status": "ok" if store_health.get("ok") else "degraded",
            "pipeline": {
                "steps": ["retrieve", "rerank", "response"],
                "retrieval": [
                    "semantic_search",
                    "keyword_search",
                    "fallback_keyword_only",
                ],
                "reranker_id": self.reranker.reranker_id,
            },
            "embedding": embedding_health,
            "embedding_index": embedding_index,
            "pending_embedding_jobs": pending_embedding_jobs,
            "pending_reembedding_count": pending_reembedding_count,
            "latest_reindex_job": latest_reindex_job,
            "vector_store": store_health,
            "modules": {
                "embedding": {
                    "id": embedding_module_id,
                    "status": "ready" if embedding_health.get("ok") else "unconfigured",
                    "model_id": current_model_id,
                    "health": embedding_health,
                    "dimension_check": embedding_index,
                },
                "vectorstore": {
                    "id": self.store.vector_store_id,
                    "status": "ready" if store_health.get("ok") else "degraded",
                    "health": store_health,
                },
                "retrieval": {
                    "active": "semantic_search",
                    "fallback": "fallback_keyword_only",
                    "available": [
                        "semantic_search",
                        "keyword_search",
                        "fallback_keyword_only",
                    ],
                    "status": "ready",
                },
                "rerank": {
                    "id": self.reranker.reranker_id,
                    "status": "passthrough",
                },
            },
        }

    def ingest_demo(
        self,
        *,
        texts: list[str],
        source: str = "demo",
    ) -> dict[str, object]:
        return self.ingest_messages(texts=texts, source=source, role="user")

    def ingest_messages(
        self,
        *,
        texts: list[str],
        source: str = "demo",
        role: str = "user",
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, object]:
        clean_texts = [text.strip() for text in texts if text and text.strip()]
        if not clean_texts:
            return {
                "ok": False,
                "code": "EMPTY_INGEST",
                "message": "texts must contain at least one non-empty item",
            }

        chunk_ids: list[str] = []
        raw_message_ids: list[str] = []
        duplicate_count = 0
        message_results: list[dict[str, object]] = []
        embedding_records: list[dict[str, object]] = []
        embedding_errors: list[str] = []
        for text in clean_texts:
            result = self.ingest_message(
                content=text,
                source=source,
                role=role,
                metadata=metadata,
            )
            message_results.append(result)
            raw_message_id = result.get("raw_message_id")
            if isinstance(raw_message_id, str):
                raw_message_ids.append(raw_message_id)
            chunk_id = result.get("chunk_id")
            if isinstance(chunk_id, str):
                chunk_ids.append(chunk_id)
            if result.get("duplicate"):
                duplicate_count += 1
            embedding = result.get("embedding")
            if isinstance(embedding, dict):
                records = embedding.get("records")
                if isinstance(records, list):
                    embedding_records.extend(
                        record for record in records if isinstance(record, dict)
                    )
                error = embedding.get("error")
                if isinstance(error, str) and error:
                    embedding_errors.append(error)

        embedding_error = "; ".join(dict.fromkeys(embedding_errors)) or None

        return {
            "ok": True,
            "ingested": sum(int(result.get("ingested") or 0) for result in message_results),
            "duplicate_count": duplicate_count,
            "chunk_ids": chunk_ids,
            "raw_message_ids": raw_message_ids,
            "messages": message_results,
            "embedding": {
                "ok": embedding_error is None,
                "error": embedding_error,
                "records": embedding_records,
            },
        }

    def ingest_message(
        self,
        *,
        content: str,
        source: str = "demo",
        role: str = "user",
        metadata: dict[str, Any] | None = None,
        created_at: str | None = None,
    ) -> dict[str, object]:
        clean_content = content.strip()
        if not clean_content:
            return {
                "ok": False,
                "code": "EMPTY_INGEST",
                "message": "content must be non-empty",
            }
        clean_source = source.strip() or "demo"
        clean_role = role.strip() or "user"
        safe_metadata = metadata if isinstance(metadata, dict) else {}
        created = self._normalize_created_at(created_at)
        created_iso = created.isoformat()
        digest = content_hash(clean_content)
        existing = self.store.find_active_chunk_by_content_hash(
            source=clean_source,
            content_hash_value=digest,
        )

        raw_message_id = f"raw_{uuid.uuid4().hex}"
        raw_md_path = self._append_daily_markdown(
            message_id=raw_message_id,
            content=clean_content,
            source=clean_source,
            role=clean_role,
            metadata=safe_metadata,
            content_hash_value=digest,
            created_at=created,
        )
        self.store.add_raw_message(
            content=clean_content,
            source=clean_source,
            role=clean_role,
            metadata=safe_metadata,
            created_at=created_iso,
            message_id=raw_message_id,
            raw_md_path=raw_md_path,
        )

        if existing is not None:
            return {
                "ok": True,
                "duplicate": True,
                "ingested": 0,
                "raw_message_id": raw_message_id,
                "chunk_id": existing["chunk_id"],
                "chunk_ids": [existing["chunk_id"]],
                "document_id": existing["document_id"],
                "raw_md_path": raw_md_path,
                "content_hash": digest,
                "embedding": {"ok": True, "error": None, "records": []},
            }

        ids = self.store.add_document_with_chunk(
            content=clean_content,
            source=clean_source,
            raw_message_id=raw_message_id,
            created_at=created_iso,
            md_path=raw_md_path,
            metadata={
                **safe_metadata,
                "raw_message_id": raw_message_id,
                "source": clean_source,
                "role": clean_role,
                "raw_md_path": raw_md_path,
            },
        )
        embedding_records: list[dict[str, object]] = []
        embedding_error: str | None = None
        if self.embedder is None:
            embedding_error = self.embedding_config_error or "embedding is not configured"
        else:
            try:
                vector = self.embedder.embed([clean_content])[0]
                embedding_records.append(
                    self.store.upsert_embedding(
                        chunk_id=ids["chunk_id"],
                        embedding_id=vector.embedding_id,
                        model_id=vector.model_id,
                        vector=vector.vector,
                    )
                )
            except Exception as exc:  # pragma: no cover - exact upstream errors vary
                embedding_error = str(exc)

        return {
            "ok": True,
            "duplicate": False,
            "ingested": 1,
            "raw_message_id": raw_message_id,
            "document_id": ids["document_id"],
            "chunk_id": ids["chunk_id"],
            "chunk_ids": [ids["chunk_id"]],
            "raw_md_path": raw_md_path,
            "content_hash": digest,
            "embedding": {
                "ok": embedding_error is None,
                "error": embedding_error,
                "records": embedding_records,
            },
        }

    def _normalize_created_at(self, value: str | None) -> datetime:
        if not value:
            return datetime.now(timezone.utc)
        clean_value = value.strip()
        if clean_value.endswith("Z"):
            clean_value = f"{clean_value[:-1]}+00:00"
        parsed = datetime.fromisoformat(clean_value)
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)

    def _append_daily_markdown(
        self,
        *,
        message_id: str,
        content: str,
        source: str,
        role: str,
        metadata: dict[str, Any],
        content_hash_value: str,
        created_at: datetime,
    ) -> str:
        day = created_at.date().isoformat()
        archive_path = self.raw_md_dir / f"{day}.md"
        archive_path.parent.mkdir(parents=True, exist_ok=True)
        is_new_file = not archive_path.exists()
        with archive_path.open("a", encoding="utf-8", newline="\n") as handle:
            if is_new_file:
                handle.write(f"# {day}\n\n")
            handle.write(f"## {message_id}\n")
            handle.write(f"- time: {created_at.isoformat()}\n")
            handle.write(f"- source: {source}\n")
            handle.write(f"- role: {role}\n")
            handle.write(f"- content_hash: {content_hash_value}\n")
            if metadata:
                handle.write(
                    f"- metadata: {json.dumps(metadata, ensure_ascii=True, sort_keys=True)}\n"
                )
            handle.write("\n```text\n")
            handle.write(content)
            handle.write("\n```\n\n")
        return str(archive_path)

    def list_chunks(self, *, limit: int = 50) -> dict[str, object]:
        chunks = self.store.list_chunks(limit=limit)
        return {
            "ok": True,
            "chunks": chunks,
            "count": len(chunks),
        }

    def get_chunk(self, *, chunk_id: str) -> dict[str, object]:
        chunk = self.store.get_chunk(chunk_id)
        if chunk is None:
            return {
                "ok": False,
                "code": "CHUNK_NOT_FOUND",
                "message": f"chunk not found: {chunk_id}",
            }
        return {
            "ok": True,
            "chunk": chunk,
        }

    def update_chunk(self, *, chunk_id: str, content: str) -> dict[str, object]:
        try:
            chunk = self.store.update_chunk_content(
                chunk_id=chunk_id,
                content=content,
            )
        except ValueError as exc:
            return {
                "ok": False,
                "code": "EMPTY_CHUNK_CONTENT",
                "message": str(exc),
            }
        if chunk is None:
            return {
                "ok": False,
                "code": "CHUNK_NOT_FOUND",
                "message": f"chunk not found: {chunk_id}",
            }
        return {
            "ok": True,
            "chunk": chunk,
            "embedding": {
                "status": "stale",
                "message": "existing embeddings were marked stale; run re-embedding",
            },
        }

    def delete_chunk(self, *, chunk_id: str) -> dict[str, object]:
        chunk = self.store.soft_delete_chunk(chunk_id)
        if chunk is None:
            return {
                "ok": False,
                "code": "CHUNK_NOT_FOUND",
                "message": f"chunk not found: {chunk_id}",
            }
        return {
            "ok": True,
            "chunk": chunk,
        }

    def reembed_chunk(self, *, chunk_id: str) -> dict[str, object]:
        chunk_result = self.get_chunk(chunk_id=chunk_id)
        if not chunk_result.get("ok"):
            return chunk_result
        chunk = chunk_result["chunk"]
        if not isinstance(chunk, dict):
            return {
                "ok": False,
                "code": "CHUNK_NOT_FOUND",
                "message": f"chunk not found: {chunk_id}",
            }
        if self.embedder is None:
            return {
                "ok": False,
                "code": "EMBEDDING_UNCONFIGURED",
                "message": self.embedding_config_error or "embedding is not configured",
            }
        try:
            vector = self.embedder.embed([str(chunk["content"])])[0]
            record = self.store.upsert_embedding(
                chunk_id=chunk_id,
                embedding_id=vector.embedding_id,
                model_id=vector.model_id,
                vector=vector.vector,
            )
        except Exception as exc:  # pragma: no cover - exact upstream errors vary
            return {
                "ok": False,
                "code": "EMBEDDING_FAILED",
                "message": str(exc),
            }
        return {
            "ok": True,
            "chunk": self.store.get_chunk(chunk_id),
            "embedding": record,
        }

    def reindex_embeddings(
        self,
        *,
        scope: str = "stale",
        limit: int | None = None,
    ) -> dict[str, object]:
        clean_scope = scope.strip()
        if clean_scope not in {"model_mismatch", "stale", "all"}:
            return {
                "ok": False,
                "code": "INVALID_REINDEX_SCOPE",
                "message": "scope must be one of: model_mismatch, stale, all",
            }
        if self.embedder is None:
            return {
                "ok": False,
                "code": "EMBEDDING_UNCONFIGURED",
                "message": self.embedding_config_error or "embedding is not configured",
            }

        chunks = self.store.select_chunks_for_reembedding(
            scope=clean_scope,
            current_model_id=self.embedder.model,
            limit=limit,
        )
        job = self.store.create_embedding_job(
            scope=clean_scope,
            target_model_id=self.embedder.model,
            total_chunks=len(chunks),
        )
        job_id = str(job["job_id"])
        if not chunks:
            completed = self.store.finish_embedding_job(
                job_id=job_id,
                status="completed",
            )
            return {
                "ok": True,
                "job": completed,
                "processed_chunk_ids": [],
                "failed_chunks": [],
            }

        self.store.start_embedding_job(job_id)
        processed_chunk_ids: list[str] = []
        failed_chunks: list[dict[str, str]] = []
        for chunk in chunks:
            chunk_id = str(chunk["chunk_id"])
            try:
                vector = self.embedder.embed([str(chunk["content"])])[0]
                self.store.upsert_embedding(
                    chunk_id=chunk_id,
                    embedding_id=vector.embedding_id,
                    model_id=vector.model_id,
                    vector=vector.vector,
                )
                self.store.record_embedding_job_progress(
                    job_id=job_id,
                    succeeded=True,
                )
                processed_chunk_ids.append(chunk_id)
            except Exception as exc:  # pragma: no cover - upstream errors vary
                message = str(exc)
                self.store.record_embedding_job_progress(
                    job_id=job_id,
                    succeeded=False,
                    error_message=message,
                )
                failed_chunks.append({"chunk_id": chunk_id, "message": message})

        if not failed_chunks:
            status = "completed"
        elif processed_chunk_ids:
            status = "partial_failed"
        else:
            status = "failed"
        finished = self.store.finish_embedding_job(
            job_id=job_id,
            status=status,
            error_message=failed_chunks[0]["message"] if failed_chunks else None,
        )
        return {
            "ok": status in {"completed", "partial_failed"},
            "job": finished,
            "processed_chunk_ids": processed_chunk_ids,
            "failed_chunks": failed_chunks,
        }

    def list_reindex_jobs(self, *, limit: int = 20) -> dict[str, object]:
        jobs = self.store.list_embedding_jobs(limit=limit)
        return {
            "ok": True,
            "jobs": jobs,
            "count": len(jobs),
        }

    def search(
        self,
        *,
        query: str,
        top_k: int = 5,
        caller: str = "mcp_agent",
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
            caller=caller,
        )
        return {
            "ok": True,
            "query": clean_query,
            "caller": caller,
            "mode": mode,
            "fallback_reason": fallback_reason,
            "top_k": bounded_top_k,
            "reranker": {
                "id": self.reranker.reranker_id,
                "called": True,
            },
            "results": reranked,
        }

    def list_retrieval_logs(self, *, limit: int = 50) -> dict[str, object]:
        logs = self.store.list_retrieval_logs(limit=limit)
        return {
            "ok": True,
            "logs": logs,
            "count": len(logs),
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
        raw_md_dir=runtime_config.raw_md_dir,
    )
