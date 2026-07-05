"""HTTP JSON-RPC MCP adapter for the RAG runtime."""

from __future__ import annotations

from typing import Any, Callable

from veccore.interface_gateway.mcp_tools import McpToolDispatcher
from veccore.rag.service import RagService, build_default_rag_service

JSON = dict[str, Any]


class McpHttpServer:
    def __init__(
        self,
        service_factory: Callable[[], RagService] = build_default_rag_service,
    ) -> None:
        self._dispatcher = McpToolDispatcher(service_factory)

    def handle(self, message: JSON) -> JSON | None:
        request_id = message.get("id")
        method = message.get("method")
        if method == "notifications/initialized":
            return None
        try:
            result = self._dispatch(method, message.get("params") or {})
            return {"jsonrpc": "2.0", "id": request_id, "result": result}
        except ValueError as exc:
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "error": {"code": -32602, "message": str(exc)},
            }
        except Exception as exc:  # pragma: no cover - defensive branch
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "error": {"code": -32000, "message": str(exc)},
            }

    def _dispatch(self, method: object, params: object) -> JSON:
        if method == "initialize":
            return self._dispatcher.initialize_result()
        if method == "tools/list":
            return self._dispatcher.list_tools_result()
        if method == "tools/call":
            if not isinstance(params, dict):
                raise ValueError("tools/call params must be an object")
            return self._dispatcher.call_tool(
                params.get("name"),
                params.get("arguments"),
            )
        raise ValueError(f"unsupported method: {method}")
