"""HTTP MCP router mounted into the console API."""

from __future__ import annotations

from typing import Callable

from fastapi import APIRouter, Body, HTTPException, Request
from fastapi.responses import JSONResponse

from veccore.interface_gateway.mcp_http import McpHttpServer
from veccore.rag.service import RagService, build_default_rag_service


def create_mcp_router(
    service_factory: Callable[[], RagService] = build_default_rag_service,
) -> APIRouter:
    router = APIRouter(tags=["mcp"])
    server = McpHttpServer(service_factory)

    @router.post("/mcp")
    async def mcp_endpoint(
        request: Request,
        body: dict[str, object] = Body(...),
    ) -> JSONResponse:
        if body.get("jsonrpc") != "2.0":
            raise HTTPException(status_code=400, detail="jsonrpc must be '2.0'")
        response = server.handle(body)
        if response is None:
            response = {
                "jsonrpc": "2.0",
                "id": body.get("id"),
                "result": {"ok": True},
            }
        client = request.client.host if request.client else None
        if client and isinstance(response.get("result"), dict):
            response["result"].setdefault(
                "transport",
                {"kind": "http_streamable_mcp", "client_host": client},
            )
        return JSONResponse(
            content=response,
            media_type="application/json; charset=utf-8",
        )

    return router
