"""Unified executable pipeline endpoints."""

from __future__ import annotations

from typing import Any, Callable, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from veccore.graph_rag.service import GraphRagService, build_default_graph_rag_service
from veccore.pipelines.context import PipelineExecutionContext
from veccore.pipelines.contracts import PipelineExecutionError
from veccore.pipelines.executor import PipelineExecutor
from veccore.pipelines.registry import PipelineConfiguration, PipelineRegistry
from veccore.rag.service import RagService

from .pipelines import default_pipeline_configuration, default_pipeline_registry
from .rag import get_default_rag_service


class PipelineIngestBody(BaseModel):
    import_type: Literal["message", "csv", "structured", "wordbook_json"] = "message"
    content: str | None = None
    source: str = "console-web"
    role: str = "user"
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: str | None = None
    nodes_csv: str = ""
    edges_csv: str = ""
    nodes: list[dict[str, Any]] = Field(default_factory=list)
    edges: list[dict[str, Any]] = Field(default_factory=list)
    payload: dict[str, Any] = Field(default_factory=dict)


class PipelineSearchBody(BaseModel):
    query: str
    top_k: int = Field(default=5, ge=1, le=20)
    retriever_id: str = "semantic_search"
    debug: bool = True
    node_id: str | None = None


class PipelineReindexBody(BaseModel):
    scope: Literal["model_mismatch", "stale", "all"] = "stale"
    limit: int | None = Field(default=None, ge=1, le=500)


class PipelineEvalBody(BaseModel):
    action: Literal["run", "queries", "runs"] = "run"
    eval_query_id: str | None = None
    retriever_id: Literal[
        "semantic_search",
        "fallback_keyword_only",
        "hybrid_search",
    ] = "hybrid_search"
    top_k: int = Field(default=5, ge=1, le=20)
    limit: int = Field(default=20, ge=1, le=100)


def _raise_for_error(result: PipelineExecutionError) -> None:
    raise HTTPException(status_code=400, detail=result.to_dict())


def _result_payload(result: Any) -> dict[str, Any]:
    if isinstance(result, PipelineExecutionError):
        _raise_for_error(result)
    return result.to_dict()


def create_pipeline_runtime_router(
    registry: PipelineRegistry = default_pipeline_registry,
    configuration: PipelineConfiguration = default_pipeline_configuration,
    rag_service_factory: Callable[[], RagService] = get_default_rag_service,
    graph_service_factory: Callable[[], GraphRagService] = build_default_graph_rag_service,
    *,
    prefix: str = "/api",
) -> APIRouter:
    context = PipelineExecutionContext(
        rag_service_factory=rag_service_factory,
        graph_service_factory=graph_service_factory,
    )
    executor = PipelineExecutor(registry, configuration, context)
    router = APIRouter(prefix=prefix, tags=["pipeline-runtime"])

    @router.get("/pipeline/surfaces")
    async def pipeline_surfaces() -> dict[str, Any]:
        return executor.surfaces()

    @router.post("/pipeline/ingest")
    async def pipeline_ingest(body: PipelineIngestBody) -> dict[str, Any]:
        profile_id = configuration.active_profile_id
        if profile_id == "graph_rag":
            if body.import_type == "wordbook_json":
                payload = {
                    "import_type": "wordbook_json",
                    "source": body.source,
                    "payload": body.payload,
                }
            elif body.import_type == "structured":
                payload = {
                    "import_type": "structured",
                    "source": body.source,
                    "nodes": body.nodes,
                    "edges": body.edges,
                }
            else:
                payload = {
                    "import_type": "csv",
                    "source": body.source,
                    "nodes_csv": body.nodes_csv,
                    "edges_csv": body.edges_csv,
                }
        else:
            if body.content is None or not body.content.strip():
                raise HTTPException(
                    status_code=400,
                    detail={
                        "code": "PIPELINE_INGEST_CONTENT_REQUIRED",
                        "message": "content is required for vector_rag ingest",
                    },
                )
            payload = {
                "content": body.content,
                "source": body.source,
                "role": body.role,
                "metadata": body.metadata,
                "created_at": body.created_at,
            }
        return _result_payload(executor.execute_surface("ingest", payload))

    @router.post("/pipeline/search")
    async def pipeline_search(body: PipelineSearchBody) -> dict[str, Any]:
        payload = body.model_dump()
        if configuration.active_profile_id == "vector_rag":
            payload["caller"] = "webui_debug"
            payload.pop("node_id", None)
        return _result_payload(executor.execute_surface("search", payload))

    @router.get("/pipeline/manage")
    async def pipeline_manage(
        resource: Literal["chunks", "nodes", "edges", "node", "nodes_edges"] = "chunks",
        limit: int = 50,
        offset: int = 0,
        status: Literal[
            "active",
            "all",
            "embedded",
            "needs_embedding",
            "stale",
            "deleted",
        ] = "active",
        node_id: str | None = None,
    ) -> dict[str, Any]:
        if configuration.active_profile_id == "graph_rag":
            payload = {
                "action": resource if resource != "chunks" else "nodes_edges",
                "limit": limit,
                "offset": offset,
            }
            if node_id:
                payload["node_id"] = node_id
        else:
            payload = {
                "action": "list",
                "limit": limit,
                "offset": offset,
                "status": status,
            }
        return _result_payload(executor.execute_surface("manage", payload))

    @router.get("/pipeline/memory")
    async def pipeline_memory(
        view: Literal["combined", "chunks", "graph"] = "combined",
        limit: int = 50,
        offset: int = 0,
        node_id: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"view": view, "limit": limit, "offset": offset}
        if node_id:
            payload["node_id"] = node_id
        return _result_payload(executor.execute_surface("memory", payload))

    @router.post("/pipeline/reindex")
    async def pipeline_reindex(body: PipelineReindexBody) -> dict[str, Any]:
        payload = {"action": "reindex", **body.model_dump()}
        return _result_payload(executor.execute_surface("reindex", payload))

    @router.post("/pipeline/eval")
    async def pipeline_eval(body: PipelineEvalBody) -> dict[str, Any]:
        payload = body.model_dump()
        if body.action == "run" and not body.eval_query_id:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "PIPELINE_EVAL_QUERY_REQUIRED",
                    "message": "eval_query_id is required when action is run",
                },
            )
        return _result_payload(executor.execute_surface("eval", payload))

    return router
