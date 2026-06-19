"""RAG debug endpoints for the console API."""

from __future__ import annotations

from functools import lru_cache
from typing import Callable, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from vecmem.rag.service import RagService, build_default_rag_service


class DemoIngestBody(BaseModel):
    texts: list[str] = Field(default_factory=list)
    source: str = "demo"


class MessageIngestBody(BaseModel):
    content: str
    source: str = "console-web"
    role: str = "user"
    metadata: dict[str, object] = Field(default_factory=dict)
    created_at: str | None = None


class SearchTestBody(BaseModel):
    query: str
    top_k: int = 5


class ChunkUpdateBody(BaseModel):
    content: str


class ReindexEmbeddingBody(BaseModel):
    scope: Literal["model_mismatch", "stale", "all"] = "stale"
    limit: int | None = Field(default=None, ge=1, le=500)


@lru_cache(maxsize=1)
def get_default_rag_service() -> RagService:
    return build_default_rag_service()


def create_rag_router(
    service_factory: Callable[[], RagService] = get_default_rag_service,
    *,
    prefix: str = "/api",
) -> APIRouter:
    router = APIRouter(prefix=prefix, tags=["rag"])

    @router.get("/rag/health")
    async def rag_health() -> dict[str, object]:
        return service_factory().health()

    @router.post("/ingest/demo")
    async def ingest_demo(body: DemoIngestBody) -> dict[str, object]:
        return service_factory().ingest_demo(texts=body.texts, source=body.source)

    @router.post("/ingest/message")
    async def ingest_message(body: MessageIngestBody) -> dict[str, object]:
        try:
            return service_factory().ingest_message(
                content=body.content,
                source=body.source,
                role=body.role,
                metadata=body.metadata,
                created_at=body.created_at,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "INVALID_CREATED_AT",
                    "message": "created_at must be an ISO 8601 datetime",
                },
            ) from exc

    @router.post("/search/test")
    async def search_test(body: SearchTestBody) -> dict[str, object]:
        return service_factory().search(
            query=body.query,
            top_k=body.top_k,
            caller="webui_debug",
        )

    @router.get("/retrieval-logs")
    async def retrieval_logs(limit: int = 50) -> dict[str, object]:
        return service_factory().list_retrieval_logs(limit=limit)

    @router.get("/chunks")
    async def list_chunks(limit: int = 50) -> dict[str, object]:
        return service_factory().list_chunks(limit=limit)

    @router.get("/chunks/{chunk_id}")
    async def get_chunk(chunk_id: str) -> dict[str, object]:
        return service_factory().get_chunk(chunk_id=chunk_id)

    @router.patch("/chunks/{chunk_id}")
    async def update_chunk(chunk_id: str, body: ChunkUpdateBody) -> dict[str, object]:
        return service_factory().update_chunk(chunk_id=chunk_id, content=body.content)

    @router.delete("/chunks/{chunk_id}")
    async def delete_chunk(chunk_id: str) -> dict[str, object]:
        return service_factory().delete_chunk(chunk_id=chunk_id)

    @router.post("/chunks/{chunk_id}/re-embedding")
    async def reembed_chunk(chunk_id: str) -> dict[str, object]:
        return service_factory().reembed_chunk(chunk_id=chunk_id)

    @router.post("/reindex/embedding")
    async def reindex_embedding(body: ReindexEmbeddingBody) -> dict[str, object]:
        return service_factory().reindex_embeddings(
            scope=body.scope,
            limit=body.limit,
        )

    @router.get("/reindex/jobs")
    async def reindex_jobs(limit: int = 20) -> dict[str, object]:
        return service_factory().list_reindex_jobs(limit=limit)

    return router
