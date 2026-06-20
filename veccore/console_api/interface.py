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

    @router.get("/interface/connectors")
    async def list_connectors() -> dict[str, object]:
        return registry.to_connectors_payload()

    @router.get("/interface/capabilities")
    async def list_capabilities() -> dict[str, object]:
        return registry.to_capabilities_payload()

    return router
