"""Interface connector endpoints for the console API."""

from __future__ import annotations

from fastapi import APIRouter

from veccore.interface_gateway.registry import InterfaceRegistry

default_interface_registry = InterfaceRegistry()


def create_interface_router(
    registry: InterfaceRegistry = default_interface_registry,
    *,
    prefix: str = "/api",
) -> APIRouter:
    router = APIRouter(prefix=prefix, tags=["interface"])

    def http_mcp_payload() -> dict[str, object]:
        host = "127.0.0.1"
        port = 8765
        endpoint_url = f"http://{host}:{port}/mcp"
        return {
            "enabled": True,
            "endpoint_url": endpoint_url,
            "local_only_safe": True,
            "host": host,
            "port": port,
            "host_is_loopback": True,
            "host_is_wildcard": False,
            "host_is_lan_like": False,
            "unauthenticated_warning": "当前 HTTP MCP 无认证，仅建议本机 127.0.0.1 使用，不建议公网暴露。",
            "tools": ["rag_health", "rag_ingest_message", "rag_search"],
        }

    @router.get("/interface/connectors")
    async def list_connectors() -> dict[str, object]:
        payload = registry.to_connectors_payload()
        payload["http_mcp"] = http_mcp_payload()
        return payload

    @router.get("/interface/capabilities")
    async def list_capabilities() -> dict[str, object]:
        return registry.to_capabilities_payload()

    return router
