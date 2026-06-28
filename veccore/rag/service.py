"""Minimal ingest, retrieve, rerank RAG service."""

from __future__ import annotations

import json
import math
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol

from veccore.chunking import ChunkDraft, FixedLengthChunker
from veccore.embedding.openai_compatible import (
    EmbeddingConfigurationError,
    EmbeddingVector,
    OpenAICompatibleEmbedder,
)
from veccore.retrieval.rerank import PassthroughReranker
from veccore.vectorstores.sqlite_blob import SQLiteBlobVectorStore, content_hash

from .config import RagRuntimeConfig

RETRIEVER_IDS = {"semantic_search", "fallback_keyword_only", "hybrid_search"}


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
        chunker: FixedLengthChunker | None = None,
    ) -> None:
        self.store = store
        self.embedder = embedder
        self.reranker = reranker or PassthroughReranker()
        self.embedding_config_error = embedding_config_error
        self.raw_md_dir = Path(raw_md_dir)
        self.chunker = chunker or FixedLengthChunker()
        self._reindex_lock = threading.Lock()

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
                "steps": [
                    "ingest",
                    "chunk",
                    "embed",
                    "retrieve",
                    "rerank",
                    "response",
                ],
                "retrieval": [
                    "semantic_search",
                    "keyword_search",
                    "fallback_keyword_only",
                    "hybrid_search",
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
                "chunking": {
                    "id": self.chunker.chunker_id,
                    "status": "experimental",
                    "chunk_size": self.chunker.chunk_size,
                    "overlap": self.chunker.overlap,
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
                        "hybrid_search",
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
            result_chunk_ids = result.get("chunk_ids")
            if isinstance(result_chunk_ids, list):
                chunk_ids.extend(
                    chunk_id
                    for chunk_id in result_chunk_ids
                    if isinstance(chunk_id, str)
                )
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
        existing_document = self.store.find_active_document_by_content_hash(
            source=clean_source,
            content_hash_value=digest,
        )
        existing = existing_document or self.store.find_active_chunk_by_content_hash(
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
            chunk_ids = existing.get("chunk_ids")
            if not isinstance(chunk_ids, list):
                chunk_id = existing.get("chunk_id")
                chunk_ids = [chunk_id] if isinstance(chunk_id, str) else []
            primary_chunk_id = str(chunk_ids[0]) if chunk_ids else ""
            self._audit(
                action="ingest",
                target_type="document",
                target_id=str(existing["document_id"]),
                surface=self._surface_from_metadata(safe_metadata, clean_source),
                status="duplicate",
                metadata={
                    "source": clean_source,
                    "raw_message_id": raw_message_id,
                    "chunk_count": len(chunk_ids),
                },
            )
            return {
                "ok": True,
                "duplicate": True,
                "ingested": 0,
                "raw_message_id": raw_message_id,
                "chunk_id": primary_chunk_id,
                "chunk_ids": chunk_ids,
                "document_id": existing["document_id"],
                "raw_md_path": raw_md_path,
                "content_hash": digest,
                "chunking": self._chunking_payload(chunk_count=len(chunk_ids)),
                "embedding": {"ok": True, "error": None, "records": []},
            }

        chunk_drafts = self.chunker.chunk_text(clean_content)
        ids = self.store.add_document_with_chunks(
            content=clean_content,
            chunks=[self._chunk_draft_payload(draft) for draft in chunk_drafts],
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
            chunker_id=self.chunker.chunker_id,
            chunk_size=self.chunker.chunk_size,
            chunk_overlap=self.chunker.overlap,
        )
        embedding_records: list[dict[str, object]] = []
        embedding_error: str | None = None
        if self.embedder is None:
            embedding_error = self.embedding_config_error or "embedding is not configured"
        else:
            try:
                vectors = self.embedder.embed(
                    [str(chunk["content"]) for chunk in ids["chunks"]]
                )
                for chunk, vector in zip(ids["chunks"], vectors):
                    embedding_records.append(
                        self.store.upsert_embedding(
                            chunk_id=str(chunk["chunk_id"]),
                            embedding_id=vector.embedding_id,
                            model_id=vector.model_id,
                            vector=vector.vector,
                        )
                    )
            except Exception as exc:  # pragma: no cover - exact upstream errors vary
                embedding_error = str(exc)

        chunk_ids = [str(chunk_id) for chunk_id in ids["chunk_ids"]]
        self._audit(
            action="ingest",
            target_type="document",
            target_id=str(ids["document_id"]),
            surface=self._surface_from_metadata(safe_metadata, clean_source),
            status="success" if embedding_error is None else "degraded",
            metadata={
                "source": clean_source,
                "raw_message_id": raw_message_id,
                "chunk_count": len(chunk_ids),
                "embedding_error": embedding_error,
            },
        )

        return {
            "ok": True,
            "duplicate": False,
            "ingested": len(chunk_ids),
            "raw_message_id": raw_message_id,
            "document_id": ids["document_id"],
            "chunk_id": chunk_ids[0],
            "chunk_ids": chunk_ids,
            "chunks": ids["chunks"],
            "raw_md_path": raw_md_path,
            "content_hash": digest,
            "chunking": self._chunking_payload(chunk_count=len(chunk_ids)),
            "embedding": {
                "ok": embedding_error is None,
                "error": embedding_error,
                "records": embedding_records,
            },
        }

    def _chunk_draft_payload(self, draft: ChunkDraft) -> dict[str, object]:
        return {
            "content": draft.content,
            "chunk_index": draft.chunk_index,
            "start_char": draft.start_char,
            "end_char": draft.end_char,
            "metadata": draft.metadata,
        }

    def _chunking_payload(self, *, chunk_count: int) -> dict[str, object]:
        return {
            "chunker_id": self.chunker.chunker_id,
            "chunk_size": self.chunker.chunk_size,
            "overlap": self.chunker.overlap,
            "chunk_count": chunk_count,
        }

    def _surface_from_metadata(
        self,
        metadata: dict[str, Any],
        source: str,
    ) -> str:
        surface = metadata.get("surface")
        if isinstance(surface, str) and surface.strip():
            return surface.strip()
        if source == "console-web":
            return "webui_admin"
        if source in {"mcp", "mcp_agent"}:
            return "mcp_agent"
        return source or "rag_service"

    def _audit(
        self,
        *,
        action: str,
        target_type: str,
        target_id: str | None,
        surface: str = "webui_admin",
        status: str = "success",
        metadata: dict[str, Any] | None = None,
    ) -> None:
        clean_metadata = {
            key: value
            for key, value in (metadata or {}).items()
            if key.lower() not in {"key", "api_key", "token", "secret", "password"}
        }
        self.store.log_audit(
            action=action,
            target_type=target_type,
            target_id=target_id,
            surface=surface,
            status=status,
            metadata=clean_metadata,
        )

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

    def list_chunks(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        status: str = "active",
    ) -> dict[str, object]:
        clean_status = status.strip() or "active"
        if clean_status not in {
            "active",
            "all",
            "embedded",
            "needs_embedding",
            "stale",
            "deleted",
        }:
            return {
                "ok": False,
                "code": "INVALID_CHUNK_STATUS",
                "message": "status must be one of: active, all, embedded, needs_embedding, stale, deleted",
            }
        bounded_limit = max(1, min(int(limit), 200))
        bounded_offset = max(0, int(offset))
        fetched = self.store.list_chunks(
            limit=bounded_limit + 1,
            offset=bounded_offset,
            status=clean_status,
        )
        chunks = fetched[:bounded_limit]
        return {
            "ok": True,
            "chunks": chunks,
            "count": len(chunks),
            "limit": bounded_limit,
            "offset": bounded_offset,
            "status": clean_status,
            "has_more": len(fetched) > bounded_limit,
        }

    def get_chunk(
        self,
        *,
        chunk_id: str,
        include_deleted: bool = False,
    ) -> dict[str, object]:
        chunk = self.store.get_chunk(chunk_id, include_deleted=include_deleted)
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
        self._audit(
            action="chunk_edit",
            target_type="chunk",
            target_id=chunk_id,
            metadata={"char_count": len(content.strip())},
        )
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
        self._audit(
            action="chunk_delete",
            target_type="chunk",
            target_id=chunk_id,
        )
        return {
            "ok": True,
            "chunk": chunk,
        }

    def restore_chunk(self, *, chunk_id: str) -> dict[str, object]:
        chunk = self.store.restore_chunk(chunk_id)
        if chunk is None:
            return {
                "ok": False,
                "code": "CHUNK_NOT_FOUND_OR_NOT_DELETED",
                "message": f"deleted chunk not found: {chunk_id}",
            }
        self._audit(
            action="chunk_restore",
            target_type="chunk",
            target_id=chunk_id,
        )
        return {
            "ok": True,
            "chunk": chunk,
            "embedding": {
                "status": "stale",
                "message": "restored chunk requires re-embedding before semantic retrieval",
            },
        }

    def hard_delete_chunk(self, *, chunk_id: str) -> dict[str, object]:
        chunk = self.store.hard_delete_chunk(chunk_id)
        if chunk is None:
            return {
                "ok": False,
                "code": "CHUNK_NOT_FOUND",
                "message": f"chunk not found: {chunk_id}",
            }
        self._audit(
            action="chunk_hard_delete",
            target_type="chunk",
            target_id=chunk_id,
            metadata={
                "deleted_embedding_count": chunk.get("deleted_embedding_count", 0),
            },
        )
        return {
            "ok": True,
            "chunk": chunk,
            "hard_deleted": True,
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
            self._audit(
                action="chunk_reembedding",
                target_type="chunk",
                target_id=chunk_id,
                status="failed",
                metadata={"error": str(exc)},
            )
            return {
                "ok": False,
                "code": "EMBEDDING_FAILED",
                "message": str(exc),
            }
        self._audit(
            action="chunk_reembedding",
            target_type="chunk",
            target_id=chunk_id,
            metadata={
                "model_id": record["model_id"],
                "dimension": record["dimension"],
            },
        )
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
            job = self.store.create_embedding_job(
                scope=clean_scope,
                target_model_id=None,
                total_chunks=0,
            )
            failed = self.store.finish_embedding_job(
                job_id=str(job["job_id"]),
                status="failed",
                error_message=self.embedding_config_error or "embedding is not configured",
            )
            self._audit(
                action="reindex_start",
                target_type="embedding_job",
                target_id=str(job["job_id"]),
                status="failed",
                metadata={"scope": clean_scope, "reason": "embedding_unconfigured"},
            )
            return {
                "ok": False,
                "code": "EMBEDDING_UNCONFIGURED",
                "message": self.embedding_config_error or "embedding is not configured",
                "job": failed,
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
            self._audit(
                action="reindex_start",
                target_type="embedding_job",
                target_id=job_id,
                metadata={
                    "scope": clean_scope,
                    "total_chunks": 0,
                    "target_model_id": self.embedder.model,
                },
            )
            return {
                "ok": True,
                "job": completed,
                "processed_chunk_ids": [],
                "failed_chunks": [],
            }

        self._audit(
            action="reindex_start",
            target_type="embedding_job",
            target_id=job_id,
            metadata={
                "scope": clean_scope,
                "total_chunks": len(chunks),
                "target_model_id": self.embedder.model,
            },
        )
        worker = threading.Thread(
            target=self._run_embedding_job,
            args=(job_id, chunks),
            name=f"unirag-reindex-{job_id[:12]}",
            daemon=True,
        )
        worker.start()
        return {
            "ok": True,
            "queued": True,
            "job": self.store.get_embedding_job(job_id),
            "processed_chunk_ids": [],
            "failed_chunks": [],
        }

    def _run_embedding_job(self, job_id: str, chunks: list[dict[str, Any]]) -> None:
        if self.embedder is None:
            self.store.finish_embedding_job(
                job_id=job_id,
                status="failed",
                error_message="embedding is not configured",
            )
            return
        with self._reindex_lock:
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
            self.store.finish_embedding_job(
                job_id=job_id,
                status=status,
                error_message=failed_chunks[0]["message"] if failed_chunks else None,
            )
            self._audit(
                action="reindex_finish",
                target_type="embedding_job",
                target_id=job_id,
                status=status,
                metadata={
                    "processed_chunks": len(processed_chunk_ids),
                    "failed_chunks": len(failed_chunks),
                },
            )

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
        retriever_id: str = "semantic_search",
        debug: bool = False,
    ) -> dict[str, object]:
        clean_query = query.strip()
        if not clean_query:
            return {
                "ok": False,
                "code": "EMPTY_QUERY",
                "message": "query must be non-empty",
            }
        bounded_top_k = max(1, min(int(top_k), 20))
        clean_retriever_id = retriever_id.strip() or "semantic_search"
        if clean_retriever_id not in RETRIEVER_IDS:
            return {
                "ok": False,
                "code": "INVALID_RETRIEVER",
                "message": (
                    "retriever_id must be one of: "
                    "semantic_search, fallback_keyword_only, hybrid_search"
                ),
            }
        fallback_reason: str | None = None
        mode = clean_retriever_id.replace("_search", "")
        hits: list[dict[str, Any]] = []

        if clean_retriever_id == "fallback_keyword_only":
            mode = "keyword"
            hits = self.store.keyword_search(query=clean_query, top_k=bounded_top_k)
        else:
            semantic_hits: list[dict[str, Any]] = []
            if self.embedder is None:
                fallback_reason = (
                    self.embedding_config_error or "embedding is not configured"
                )
            else:
                try:
                    query_vector = self.embedder.embed([clean_query])[0]
                    semantic_hits = self.store.vector_search(
                        query_vector=query_vector.vector,
                        model_id=query_vector.model_id,
                        top_k=max(bounded_top_k, 20),
                    )
                    if not semantic_hits:
                        fallback_reason = "semantic search returned no hits"
                except Exception as exc:
                    fallback_reason = str(exc)

            if fallback_reason is not None:
                mode = "keyword_fallback"
                hits = self.store.keyword_search(query=clean_query, top_k=bounded_top_k)
            elif clean_retriever_id == "hybrid_search":
                mode = "hybrid"
                hits = self.store.hybrid_search(
                    semantic_hits=semantic_hits,
                    query=clean_query,
                    top_k=bounded_top_k,
                )
            else:
                mode = "semantic"
                hits = semantic_hits[:bounded_top_k]

        reranked = self.reranker.rerank(query=clean_query, hits=hits)
        log_debug = self._retrieval_debug(reranked) if debug else {}
        self.store.log_retrieval(
            query=clean_query,
            mode=mode,
            retriever_id=clean_retriever_id,
            top_k=bounded_top_k,
            reranker_id=self.reranker.reranker_id,
            fallback_reason=fallback_reason,
            caller=caller,
            debug=log_debug,
        )
        response_results = reranked if debug else self._strip_debug_scores(reranked)
        response: dict[str, object] = {
            "ok": True,
            "query": clean_query,
            "caller": caller,
            "mode": mode,
            "retriever_id": clean_retriever_id,
            "fallback_reason": fallback_reason,
            "top_k": bounded_top_k,
            "reranker": {
                "id": self.reranker.reranker_id,
                "called": True,
            },
            "results": response_results,
        }
        if debug:
            response["debug"] = log_debug
        return response

    def _retrieval_debug(self, hits: list[dict[str, Any]]) -> dict[str, object]:
        return {
            "scores": [
                {
                    "chunk_id": hit.get("chunk_id"),
                    "score": hit.get("score"),
                    "semantic_score": hit.get("semantic_score"),
                    "keyword_score": hit.get("keyword_score"),
                }
                for hit in hits[:10]
            ],
        }

    def _strip_debug_scores(self, hits: list[dict[str, Any]]) -> list[dict[str, Any]]:
        stripped: list[dict[str, Any]] = []
        for hit in hits:
            clean_hit = dict(hit)
            clean_hit.pop("semantic_score", None)
            clean_hit.pop("keyword_score", None)
            clean_hit.pop("keyword_raw_score", None)
            stripped.append(clean_hit)
        return stripped

    def seed_eval_query(
        self,
        *,
        query: str,
        expected_chunk_ids: list[str],
        tags: list[str] | None = None,
    ) -> dict[str, object]:
        clean_query = query.strip()
        clean_expected = [chunk_id.strip() for chunk_id in expected_chunk_ids if chunk_id.strip()]
        clean_tags = [tag.strip() for tag in tags or [] if tag.strip()]
        if not clean_query:
            return {
                "ok": False,
                "code": "EMPTY_EVAL_QUERY",
                "message": "query must be non-empty",
            }
        if not clean_expected:
            return {
                "ok": False,
                "code": "EMPTY_EXPECTED_CHUNKS",
                "message": "expected_chunk_ids must contain at least one chunk id",
            }
        eval_query = self.store.create_eval_query(
            query=clean_query,
            expected_chunk_ids=clean_expected,
            tags=clean_tags,
        )
        self._audit(
            action="eval_seed",
            target_type="eval_query",
            target_id=str(eval_query["eval_query_id"]),
            metadata={"expected_chunk_count": len(clean_expected), "tags": clean_tags},
        )
        return {
            "ok": True,
            "eval_query": eval_query,
        }

    def list_eval_queries(self, *, limit: int = 50) -> dict[str, object]:
        queries = self.store.list_eval_queries(limit=limit)
        return {
            "ok": True,
            "queries": queries,
            "count": len(queries),
        }

    def run_eval(
        self,
        *,
        eval_query_id: str,
        retriever_id: str = "semantic_search",
        top_k: int = 5,
    ) -> dict[str, object]:
        eval_query = self.store.get_eval_query(eval_query_id)
        if eval_query is None:
            return {
                "ok": False,
                "code": "EVAL_QUERY_NOT_FOUND",
                "message": f"eval query not found: {eval_query_id}",
            }
        search = self.search(
            query=str(eval_query["query"]),
            top_k=top_k,
            caller="webui_eval",
            retriever_id=retriever_id,
            debug=True,
        )
        if not search.get("ok"):
            return search
        results = search.get("results")
        retrieved_chunk_ids = [
            str(result["chunk_id"])
            for result in results
            if isinstance(result, dict) and result.get("chunk_id")
        ]
        expected_chunk_ids = [
            str(chunk_id) for chunk_id in eval_query.get("expected_chunk_ids", [])
        ]
        metrics = self._ranking_metrics(
            expected_chunk_ids=expected_chunk_ids,
            retrieved_chunk_ids=retrieved_chunk_ids,
        )
        embedding_model = getattr(self.embedder, "model", None)
        run = self.store.create_eval_run(
            eval_query_id=str(eval_query["eval_query_id"]),
            top_k=int(search["top_k"]),
            retrieved_chunk_ids=retrieved_chunk_ids,
            recall_at_k=metrics["recall_at_k"],
            mrr=metrics["mrr"],
            ndcg=metrics["ndcg"],
            vector_store=self.store.vector_store_id,
            embedding_model=embedding_model,
            retriever=str(search["retriever_id"]),
        )
        self._audit(
            action="eval_run",
            target_type="eval_run",
            target_id=str(run["eval_run_id"]),
            metadata={
                "eval_query_id": str(eval_query["eval_query_id"]),
                "retriever_id": str(search["retriever_id"]),
                "top_k": int(search["top_k"]),
                "recall_at_k": metrics["recall_at_k"],
            },
        )
        return {
            "ok": True,
            "eval_query": eval_query,
            "run": run,
            "search": search,
        }

    def get_eval_run(self, *, run_id: str) -> dict[str, object]:
        run = self.store.get_eval_run(run_id)
        if run is None:
            return {
                "ok": False,
                "code": "EVAL_RUN_NOT_FOUND",
                "message": f"eval run not found: {run_id}",
            }
        return {
            "ok": True,
            "run": run,
        }

    def list_eval_runs(self, *, limit: int = 50) -> dict[str, object]:
        runs = self.store.list_eval_runs(limit=limit)
        return {
            "ok": True,
            "runs": runs,
            "count": len(runs),
        }

    def _ranking_metrics(
        self,
        *,
        expected_chunk_ids: list[str],
        retrieved_chunk_ids: list[str],
    ) -> dict[str, float]:
        expected = set(expected_chunk_ids)
        if not expected:
            return {"recall_at_k": 0.0, "mrr": 0.0, "ndcg": 0.0}
        hits = [chunk_id for chunk_id in retrieved_chunk_ids if chunk_id in expected]
        recall_at_k = len(set(hits)) / len(expected)
        mrr = 0.0
        for index, chunk_id in enumerate(retrieved_chunk_ids, start=1):
            if chunk_id in expected:
                mrr = 1.0 / index
                break
        dcg = 0.0
        for index, chunk_id in enumerate(retrieved_chunk_ids, start=1):
            if chunk_id in expected:
                dcg += 1.0 / math.log2(index + 1)
        ideal_hits = min(len(expected), len(retrieved_chunk_ids))
        idcg = sum(1.0 / math.log2(index + 1) for index in range(1, ideal_hits + 1))
        ndcg = dcg / idcg if idcg else 0.0
        return {
            "recall_at_k": recall_at_k,
            "mrr": mrr,
            "ndcg": ndcg,
        }

    def list_retrieval_logs(self, *, limit: int = 50) -> dict[str, object]:
        logs = self.store.list_retrieval_logs(limit=limit)
        return {
            "ok": True,
            "logs": logs,
            "count": len(logs),
        }

    def list_audit_logs(self, *, limit: int = 50) -> dict[str, object]:
        logs = self.store.list_audit_logs(limit=limit)
        return {
            "ok": True,
            "logs": logs,
            "count": len(logs),
        }

    def visualization_chunks(self, *, limit: int = 50, offset: int = 0) -> dict[str, object]:
        bounded_limit = max(1, min(int(limit), 200))
        bounded_offset = max(0, int(offset))
        fetched = self.store.list_visualization_chunks(
            limit=bounded_limit + 1,
            offset=bounded_offset,
        )
        items = fetched[:bounded_limit]
        return {
            "ok": True,
            "type": "list",
            "view_id": "list_chunk_view",
            "items": items,
            "count": len(items),
            "limit": bounded_limit,
            "offset": bounded_offset,
            "has_more": len(fetched) > bounded_limit,
            "message": "read-only chunk, document, raw message, and embedding status view",
        }

    def visualization_graph(self, *, limit: int = 50, offset: int = 0) -> dict[str, object]:
        page = self.visualization_chunks(limit=limit, offset=offset)
        items = page["items"]
        nodes: dict[str, dict[str, object]] = {}
        edges: list[dict[str, object]] = []

        def add_node(node_id: str | None, node_type: str, label: str, data: dict[str, object]) -> None:
            if not node_id:
                return
            nodes.setdefault(
                node_id,
                {
                    "id": node_id,
                    "type": node_type,
                    "label": label,
                    "data": data,
                },
            )

        def add_edge(source: str | None, target: str | None, edge_type: str) -> None:
            if not source or not target:
                return
            edge_id = f"{source}->{target}:{edge_type}"
            if any(edge["id"] == edge_id for edge in edges):
                return
            edges.append(
                {
                    "id": edge_id,
                    "source": source,
                    "target": target,
                    "type": edge_type,
                }
            )

        for item in items:
            raw_message = item.get("raw_message") if isinstance(item, dict) else None
            document = item.get("document") if isinstance(item, dict) else None
            embeddings = item.get("embeddings") if isinstance(item, dict) else []
            raw_message_id = (
                raw_message.get("raw_message_id")
                if isinstance(raw_message, dict)
                else None
            )
            document_id = item.get("document_id") if isinstance(item, dict) else None
            chunk_id = item.get("chunk_id") if isinstance(item, dict) else None

            add_node(
                str(raw_message_id) if raw_message_id else None,
                "raw_message",
                str(raw_message_id or "raw message"),
                raw_message if isinstance(raw_message, dict) else {},
            )
            add_node(
                str(document_id) if document_id else None,
                "document",
                str(document_id or "document"),
                document if isinstance(document, dict) else {},
            )
            add_node(
                str(chunk_id) if chunk_id else None,
                "chunk",
                str(chunk_id or "chunk"),
                {
                    "status": item.get("status") if isinstance(item, dict) else None,
                    "content_preview": item.get("content_preview")
                    if isinstance(item, dict)
                    else None,
                    "embedding_status": item.get("embedding_status")
                    if isinstance(item, dict)
                    else None,
                },
            )
            add_edge(
                str(raw_message_id) if raw_message_id else None,
                str(document_id) if document_id else None,
                "creates_document",
            )
            add_edge(
                str(document_id) if document_id else None,
                str(chunk_id) if chunk_id else None,
                "has_chunk",
            )
            if isinstance(embeddings, list):
                for embedding in embeddings:
                    if not isinstance(embedding, dict):
                        continue
                    embedding_id = embedding.get("embedding_id")
                    add_node(
                        str(embedding_id) if embedding_id else None,
                        "embedding",
                        str(embedding.get("model_id") or embedding_id),
                        embedding,
                    )
                    add_edge(
                        str(chunk_id) if chunk_id else None,
                        str(embedding_id) if embedding_id else None,
                        "has_embedding",
                    )

        return {
            "ok": True,
            "type": "graph",
            "view_id": "graph_knowledge_view",
            "status": "minimal",
            "nodes": list(nodes.values()),
            "edges": edges,
            "count": {
                "nodes": len(nodes),
                "edges": len(edges),
                "chunks": len(items),
            },
            "limit": page["limit"],
            "offset": page["offset"],
            "has_more": page["has_more"],
            "message": "minimal lineage graph; full knowledge graph remains coming_soon",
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
            "VECCORE_EMBEDDING_API_BASE, VECCORE_EMBEDDING_API_KEY, "
            "and VECCORE_EMBEDDING_MODEL are required for semantic search"
        )
    return RagService(
        store=store,
        embedder=embedder,
        embedding_config_error=embedding_config_error,
        raw_md_dir=runtime_config.raw_md_dir,
        chunker=FixedLengthChunker(
            chunk_size=runtime_config.chunk_size,
            overlap=runtime_config.chunk_overlap,
        ),
    )
