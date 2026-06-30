"""Pipeline profile endpoints for the console API."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from veccore.pipelines import (
    PipelineConfiguration,
    PipelineRegistry,
    build_default_pipeline_registry,
)

default_pipeline_registry = build_default_pipeline_registry()
default_pipeline_configuration = PipelineConfiguration(default_pipeline_registry)


class ActivePipelineBody(BaseModel):
    profile_id: str


class ActiveStageModuleBody(BaseModel):
    module_id: str


def pipelines_payload(
    registry: PipelineRegistry = default_pipeline_registry,
    configuration: PipelineConfiguration = default_pipeline_configuration,
) -> dict[str, object]:
    active_profile_id = configuration.active_profile_id
    return {
        "ok": True,
        "active_profile_id": active_profile_id,
        "profiles": [
            registry.profile_payload(
                profile_id,
                active_profile_id=active_profile_id,
                selected_modules=configuration.selected_modules_for(profile_id),
                include_stages=True,
            )
            for profile_id in sorted(registry.profiles)
        ],
    }


def active_pipeline_payload(
    registry: PipelineRegistry = default_pipeline_registry,
    configuration: PipelineConfiguration = default_pipeline_configuration,
) -> dict[str, object]:
    active_profile_id = configuration.active_profile_id
    return {
        "ok": True,
        "active_profile_id": active_profile_id,
        "active_profile": registry.profile_payload(
            active_profile_id,
            active_profile_id=active_profile_id,
            selected_modules=configuration.selected_modules_for(active_profile_id),
            include_stages=True,
        ),
    }


def create_pipelines_router(
    registry: PipelineRegistry = default_pipeline_registry,
    configuration: PipelineConfiguration = default_pipeline_configuration,
    *,
    prefix: str = "/api",
) -> APIRouter:
    router = APIRouter(prefix=prefix, tags=["pipelines"])

    @router.get("/pipelines")
    async def list_pipelines() -> dict[str, object]:
        return pipelines_payload(registry, configuration)

    @router.get("/pipelines/active")
    async def active_pipeline() -> dict[str, object]:
        return active_pipeline_payload(registry, configuration)

    @router.patch("/pipelines/active")
    async def update_active_pipeline(body: ActivePipelineBody) -> dict[str, object]:
        result = configuration.activate(body.profile_id)
        if not result["ok"]:
            raise HTTPException(status_code=404, detail=result)
        return {
            **result,
            "active_profile": registry.profile_payload(
                body.profile_id,
                active_profile_id=body.profile_id,
                selected_modules=configuration.selected_modules_for(body.profile_id),
                include_stages=True,
            ),
        }

    @router.patch("/pipelines/active/stages/{stage_id}")
    async def update_active_stage_module(
        stage_id: str,
        body: ActiveStageModuleBody,
    ) -> dict[str, object]:
        profile_id = configuration.active_profile_id
        result = configuration.activate_stage_module(
            profile_id,
            stage_id,
            body.module_id,
        )
        if not result["ok"]:
            raise HTTPException(status_code=409, detail=result)
        return {
            **result,
            "active_profile": registry.profile_payload(
                profile_id,
                active_profile_id=profile_id,
                selected_modules=configuration.selected_modules_for(profile_id),
                include_stages=True,
            ),
        }

    @router.get("/pipelines/{profile_id}/stages")
    async def pipeline_stages(profile_id: str) -> dict[str, object]:
        profile = registry.get(profile_id)
        if profile is None:
            raise HTTPException(
                status_code=404,
                detail={
                    "code": "PIPELINE_PROFILE_NOT_FOUND",
                    "message": f"pipeline profile not found: {profile_id}",
                },
            )
        return {
            "ok": True,
            "profile_id": profile_id,
            "stages": registry.stage_payloads(
                profile_id,
                selected_modules=configuration.selected_modules_for(profile_id),
            ),
        }

    return router
