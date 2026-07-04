"""Graph RAG endpoints for the console API."""

from __future__ import annotations

from typing import Any, Callable

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from veccore.graph_rag.service import (
    GraphRagService,
    build_default_graph_rag_service,
)


class GraphNodeBody(BaseModel):
    node_id: str | None = None
    name: str
    type: str = "entity"
    properties: dict[str, Any] = Field(default_factory=dict)


class GraphNodePatchBody(BaseModel):
    name: str | None = None
    type: str | None = None
    properties: dict[str, Any] | None = None


class GraphEdgeBody(BaseModel):
    edge_id: str | None = None
    source_node_id: str
    target_node_id: str
    relation_type: str
    evidence: str | None = None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    properties: dict[str, Any] = Field(default_factory=dict)


class GraphEdgePatchBody(BaseModel):
    source_node_id: str | None = None
    target_node_id: str | None = None
    relation_type: str | None = None
    evidence: str | None = None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    properties: dict[str, Any] | None = None


class StructuredGraphImportBody(BaseModel):
    source: str = "structured_import"
    nodes: list[GraphNodeBody] = Field(default_factory=list)
    edges: list[GraphEdgeBody] = Field(default_factory=list)


class CsvGraphImportBody(BaseModel):
    source: str = "csv_import"
    nodes_csv: str = ""
    edges_csv: str = ""


class WordbookJsonGraphImportBody(BaseModel):
    source: str = "wordbook_json_import"
    payload: dict[str, Any] = Field(default_factory=dict)


class GraphSearchBody(BaseModel):
    query: str
    top_k: int = Field(default=5, ge=1, le=20)
    retriever_id: str = "graph_vector_retriever"
    debug: bool = True


class GraphEmbeddingReindexBody(BaseModel):
    scope: str = "stale"
    limit: int | None = Field(default=None, ge=1, le=1000)


def create_graph_rag_router(
    service_factory: Callable[[], GraphRagService] = build_default_graph_rag_service,
    *,
    prefix: str = "/api",
) -> APIRouter:
    router = APIRouter(prefix=prefix, tags=["graph-rag"])

    @router.get("/graph-rag/health")
    async def graph_rag_health() -> dict[str, object]:
        return service_factory().health()

    @router.get("/graph-rag/nodes")
    async def graph_rag_nodes(limit: int = 50, offset: int = 0) -> dict[str, object]:
        return service_factory().list_nodes(limit=limit, offset=offset)

    @router.get("/graph-rag/nodes/{node_id}")
    async def graph_rag_node(node_id: str) -> dict[str, object]:
        node = service_factory().get_node(node_id)
        if node is None:
            raise HTTPException(
                status_code=404,
                detail={
                    "code": "GRAPH_NODE_NOT_FOUND",
                    "message": f"Graph node '{node_id}' was not found.",
                },
            )
        return {"ok": True, "node": node}

    @router.patch("/graph-rag/nodes/{node_id}")
    async def graph_rag_update_node(
        node_id: str,
        body: GraphNodePatchBody,
    ) -> dict[str, object]:
        try:
            node = service_factory().update_node(
                node_id,
                name=body.name,
                type=body.type,
                properties=body.properties,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail={"code": "INVALID_GRAPH_NODE_UPDATE", "message": str(exc)},
            ) from exc
        if node is None:
            raise HTTPException(
                status_code=404,
                detail={
                    "code": "GRAPH_NODE_NOT_FOUND",
                    "message": f"Graph node '{node_id}' was not found.",
                },
            )
        return {"ok": True, "node": node}

    @router.delete("/graph-rag/nodes/{node_id}")
    async def graph_rag_delete_node(node_id: str) -> dict[str, object]:
        result = service_factory().delete_node(node_id)
        if result is None:
            raise HTTPException(
                status_code=404,
                detail={
                    "code": "GRAPH_NODE_NOT_FOUND",
                    "message": f"Graph node '{node_id}' was not found.",
                },
            )
        return result

    @router.get("/graph-rag/nodes/{node_id}/neighbors")
    async def graph_rag_node_neighbors(
        node_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, object]:
        neighbors = service_factory().get_node_neighbors(
            node_id,
            limit=limit,
            offset=offset,
        )
        if neighbors is None:
            raise HTTPException(
                status_code=404,
                detail={
                    "code": "GRAPH_NODE_NOT_FOUND",
                    "message": f"Graph node '{node_id}' was not found.",
                },
            )
        return neighbors

    @router.get("/graph-rag/edges")
    async def graph_rag_edges(limit: int = 50, offset: int = 0) -> dict[str, object]:
        return service_factory().list_edges(limit=limit, offset=offset)

    @router.get("/graph-rag/edges/{edge_id}")
    async def graph_rag_edge(edge_id: str) -> dict[str, object]:
        detail = service_factory().get_edge_detail(edge_id)
        if detail is None:
            raise HTTPException(
                status_code=404,
                detail={
                    "code": "GRAPH_EDGE_NOT_FOUND",
                    "message": f"Graph edge '{edge_id}' was not found.",
                },
            )
        return detail

    @router.patch("/graph-rag/edges/{edge_id}")
    async def graph_rag_update_edge(
        edge_id: str,
        body: GraphEdgePatchBody,
    ) -> dict[str, object]:
        try:
            edge = service_factory().update_edge(
                edge_id,
                source_node_id=body.source_node_id,
                target_node_id=body.target_node_id,
                relation_type=body.relation_type,
                evidence=body.evidence,
                confidence=body.confidence,
                properties=body.properties,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail={"code": "INVALID_GRAPH_EDGE_UPDATE", "message": str(exc)},
            ) from exc
        if edge is None:
            raise HTTPException(
                status_code=404,
                detail={
                    "code": "GRAPH_EDGE_NOT_FOUND",
                    "message": f"Graph edge '{edge_id}' was not found.",
                },
            )
        return {"ok": True, "edge": edge}

    @router.delete("/graph-rag/edges/{edge_id}")
    async def graph_rag_delete_edge(edge_id: str) -> dict[str, object]:
        result = service_factory().delete_edge(edge_id)
        if result is None:
            raise HTTPException(
                status_code=404,
                detail={
                    "code": "GRAPH_EDGE_NOT_FOUND",
                    "message": f"Graph edge '{edge_id}' was not found.",
                },
            )
        return result

    @router.post("/graph-rag/embeddings/reindex")
    async def graph_rag_reindex_embeddings(
        body: GraphEmbeddingReindexBody,
    ) -> dict[str, object]:
        result = service_factory().reindex_embeddings(
            scope=body.scope,
            limit=body.limit,
        )
        if not result.get("ok") and result.get("code") == "INVALID_GRAPH_REINDEX_SCOPE":
            raise HTTPException(status_code=400, detail=result)
        return result

    @router.get("/graph-rag/embeddings/jobs")
    async def graph_rag_embedding_jobs(limit: int = 20) -> dict[str, object]:
        return service_factory().list_embedding_jobs(limit=limit)

    @router.post("/graph-rag/search")
    async def graph_rag_search(body: GraphSearchBody) -> dict[str, object]:
        result = service_factory().search(
            query=body.query,
            top_k=body.top_k,
            retriever_id=body.retriever_id,
            debug=body.debug,
        )
        if not result.get("ok") and result.get("code") in {
            "EMPTY_GRAPH_QUERY",
            "INVALID_GRAPH_RETRIEVER",
        }:
            raise HTTPException(status_code=400, detail=result)
        return result

    @router.post("/graph-rag/import/structured")
    async def graph_rag_import_structured(
        body: StructuredGraphImportBody,
    ) -> dict[str, object]:
        try:
            return service_factory().import_structured(
                nodes=[node.model_dump() for node in body.nodes],
                edges=[edge.model_dump() for edge in body.edges],
                source=body.source,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "INVALID_GRAPH_IMPORT",
                    "message": str(exc),
                },
            ) from exc

    @router.post("/graph-rag/import/csv")
    async def graph_rag_import_csv(body: CsvGraphImportBody) -> dict[str, object]:
        return service_factory().import_csv(
            nodes_csv=body.nodes_csv,
            edges_csv=body.edges_csv,
            source=body.source,
        )

    @router.post("/graph-rag/import/wordbook-json")
    async def graph_rag_import_wordbook_json(
        body: WordbookJsonGraphImportBody,
    ) -> dict[str, object]:
        try:
            return service_factory().import_wordbook_json(
                payload=body.payload,
                source=body.source,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "INVALID_WORDBOOK_GRAPH_IMPORT",
                    "message": str(exc),
                },
            ) from exc

    return router
