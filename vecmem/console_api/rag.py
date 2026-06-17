"""RAG debug endpoints for the console API."""

from __future__ import annotations

from functools import lru_cache
from typing import Callable

from fastapi import APIRouter
from pydantic import BaseModel, Field

from vecmem.rag.service import RagService, build_default_rag_service


class DemoIngestBody(BaseModel):
    texts: list[str] = Field(default_factory=list)
    source: str = "demo"


class SearchTestBody(BaseModel):
    query: str
    top_k: int = 5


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

    @router.post("/search/test")
    async def search_test(body: SearchTestBody) -> dict[str, object]:
        return service_factory().search(query=body.query, top_k=body.top_k)

    return router
