"""Module registry endpoints shared by standalone and dashboard APIs."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from veccore.core.config import ModuleConfiguration
from veccore.core.defaults import build_default_registry
from veccore.core.registry import ModuleRegistry

default_registry = build_default_registry()
default_configuration = ModuleConfiguration(default_registry)


class ActiveModulesBody(BaseModel):
    modules: dict[str, str] = Field(default_factory=dict)


def module_list_payload(
    registry: ModuleRegistry,
    category: str | None = None,
) -> dict[str, object]:
    modules = registry.list(category=category)
    return {
        "ok": True,
        "category": category,
        "categories": sorted({module.category for module in registry.list()}),
        "modules": [module.to_dict() for module in modules],
        "count": len(modules),
    }


def module_registry_health_payload(
    registry: ModuleRegistry,
    configuration: ModuleConfiguration,
) -> dict[str, object]:
    modules = registry.list()
    return {
        "status": "ok",
        "registry": {
            "count": len(modules),
            "categories": sorted({module.category for module in modules}),
        },
        "active_modules": dict(configuration.active_modules),
    }


def create_modules_router(
    registry: ModuleRegistry = default_registry,
    configuration: ModuleConfiguration = default_configuration,
    *,
    prefix: str = "/api",
) -> APIRouter:
    router = APIRouter(prefix=prefix, tags=["modules"])

    @router.get("/modules")
    async def list_modules() -> dict[str, object]:
        return {
            **module_list_payload(registry),
            "active_modules": dict(configuration.active_modules),
        }

    @router.get("/modules/health")
    async def module_registry_health() -> dict[str, object]:
        return module_registry_health_payload(registry, configuration)

    @router.get("/modules/{category}")
    async def list_modules_by_category(category: str) -> dict[str, object]:
        return module_list_payload(registry, category=category)

    @router.patch("/settings/active-modules")
    async def update_active_modules(body: ActiveModulesBody) -> dict[str, object]:
        result = configuration.activate(body.modules)
        if not result["ok"]:
            raise HTTPException(status_code=409, detail=result)
        return result

    return router
