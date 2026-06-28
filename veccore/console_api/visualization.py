"""Read-only visualization endpoints for the local console."""

from __future__ import annotations

from typing import Callable

from fastapi import APIRouter

from veccore.rag.service import RagService

from .rag import get_default_rag_service


def create_visualization_router(
    service_factory: Callable[[], RagService] = get_default_rag_service,
    *,
    prefix: str = "/api",
) -> APIRouter:
    router = APIRouter(prefix=prefix, tags=["visualization"])

    @router.get("/visualization/chunks")
    async def visualization_chunks(limit: int = 50, offset: int = 0) -> dict[str, object]:
        return service_factory().visualization_chunks(limit=limit, offset=offset)

    @router.get("/visualization/graph")
    async def visualization_graph(limit: int = 50, offset: int = 0) -> dict[str, object]:
        return service_factory().visualization_graph(limit=limit, offset=offset)

    return router
