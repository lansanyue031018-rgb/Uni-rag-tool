"""Standalone Phase 1 console API application."""

from __future__ import annotations

from fastapi import FastAPI

from .graph_rag import create_graph_rag_router
from .interface import create_interface_router
from .mcp import create_mcp_router
from .modules import (
    create_modules_router,
    default_configuration,
    default_registry,
    module_registry_health_payload,
)
from .pipelines import create_pipelines_router, default_pipeline_configuration
from .pipeline_runtime import create_pipeline_runtime_router
from .rag import create_rag_router
from .runtime_config import create_runtime_config_router
from .visualization import create_visualization_router

app = FastAPI(title="UniRAG VecCore Console", version="0.1.0")
app.include_router(create_modules_router())
app.include_router(create_pipelines_router())
app.include_router(create_pipeline_runtime_router())
app.include_router(create_rag_router())
app.include_router(create_runtime_config_router())
app.include_router(create_interface_router())
app.include_router(create_mcp_router())
app.include_router(create_visualization_router())
app.include_router(create_graph_rag_router())


@app.get("/health", tags=["health"])
async def health() -> dict[str, object]:
    payload = module_registry_health_payload(default_registry, default_configuration)
    payload["active_pipeline"] = default_pipeline_configuration.active_profile_id
    return payload
