"""Pipeline profile registry and active-profile configuration."""

from __future__ import annotations

import os
from types import MappingProxyType
from typing import Any, Mapping

from veccore.console_api.runtime_config import (
    read_runtime_values,
    runtime_config_path,
    serialize_env,
)

from .profiles import build_graph_rag_profile, build_vector_rag_profile
from .stages import PipelineProfile, PipelineStage

DEFAULT_PIPELINE_ID = "vector_rag"
ACTIVE_PIPELINE_ENV = "VECCORE_ACTIVE_PIPELINE"


class PipelineRegistry:
    def __init__(self, profiles: Mapping[str, PipelineProfile]) -> None:
        if DEFAULT_PIPELINE_ID not in profiles:
            raise ValueError("default vector_rag profile must be registered")
        self._profiles = dict(profiles)

    @property
    def profiles(self) -> Mapping[str, PipelineProfile]:
        return MappingProxyType(self._profiles)

    def get(self, profile_id: str) -> PipelineProfile | None:
        return self._profiles.get(profile_id)

    def require(self, profile_id: str) -> PipelineProfile:
        profile = self.get(profile_id)
        if profile is None:
            raise KeyError(profile_id)
        return profile

    def profile_payload(
        self,
        profile_id: str,
        *,
        active_profile_id: str,
        selected_modules: Mapping[str, str] | None = None,
        include_stages: bool = True,
    ) -> dict[str, Any]:
        profile = self.require(profile_id)
        payload = {
            "profile_id": profile.profile_id,
            "name": profile.name,
            "description": profile.description,
            "active": profile.profile_id == active_profile_id,
            "surfaces": profile.surfaces,
        }
        if include_stages:
            payload["stages"] = self.stage_payloads(
                profile.profile_id,
                selected_modules=selected_modules,
            )
        return payload

    def stage_payloads(
        self,
        profile_id: str,
        selected_modules: Mapping[str, str] | None = None,
    ) -> list[dict[str, Any]]:
        profile = self.require(profile_id)
        return [
            self._stage_payload(
                profile.profile_id,
                stage,
                selected_module_id=(selected_modules or {}).get(stage.stage_id),
            )
            for stage in sorted(profile.stages, key=lambda item: item.order)
        ]

    def _stage_payload(
        self,
        profile_id: str,
        stage: PipelineStage,
        selected_module_id: str | None = None,
    ) -> dict[str, Any]:
        modules = [
            module.to_dict(compatible=True)
            for module in stage.modules
        ]
        seen_module_ids = {module["module_id"] for module in modules}
        for other in self._profiles.values():
            if other.profile_id == profile_id:
                continue
            other_stage = other.stage(stage.stage_id)
            if other_stage is None:
                continue
            for module in other_stage.modules:
                if module.module_id in seen_module_ids:
                    continue
                modules.append(
                    module.to_dict(
                        compatible=False,
                        disabled_reason=(
                            f"Only compatible with {other.name}; "
                            f"current profile is {self.require(profile_id).name}."
                        ),
                    )
                )
                seen_module_ids.add(module.module_id)
        payload = stage.to_dict(compatible_modules=modules)
        if selected_module_id:
            payload["selected_module_id"] = selected_module_id
        return payload


class PipelineConfiguration:
    def __init__(self, registry: PipelineRegistry) -> None:
        self._registry = registry
        self._active_profile_id = self._load_active_profile_id()
        self._stage_module_overrides: dict[str, dict[str, str]] = {}

    @property
    def active_profile_id(self) -> str:
        return self._active_profile_id

    def active_profile(self) -> PipelineProfile:
        return self._registry.require(self._active_profile_id)

    def selected_modules_for(self, profile_id: str) -> Mapping[str, str]:
        return MappingProxyType(self._stage_module_overrides.get(profile_id, {}))

    def selected_module_id(self, profile_id: str, stage: PipelineStage) -> str:
        return self._stage_module_overrides.get(profile_id, {}).get(
            stage.stage_id,
            stage.selected_module_id,
        )

    def activate(self, profile_id: str) -> dict[str, Any]:
        if self._registry.get(profile_id) is None:
            return {
                "ok": False,
                "code": "PIPELINE_PROFILE_NOT_FOUND",
                "message": f"pipeline profile not found: {profile_id}",
                "profile_id": profile_id,
            }
        self._active_profile_id = profile_id
        os.environ[ACTIVE_PIPELINE_ENV] = profile_id
        persisted = self._persist_active_profile(profile_id)
        return {
            "ok": True,
            "active_profile_id": profile_id,
            "persisted": persisted,
            "restart_required": False,
        }

    def activate_stage_module(
        self,
        profile_id: str,
        stage_id: str,
        module_id: str,
    ) -> dict[str, Any]:
        profile = self._registry.get(profile_id)
        if profile is None:
            return {
                "ok": False,
                "code": "PIPELINE_PROFILE_NOT_FOUND",
                "message": f"pipeline profile not found: {profile_id}",
                "profile_id": profile_id,
            }
        stage = profile.stage(stage_id)
        if stage is None:
            return {
                "ok": False,
                "code": "PIPELINE_STAGE_NOT_FOUND",
                "message": f"pipeline stage not found: {stage_id}",
                "profile_id": profile_id,
                "stage_id": stage_id,
            }
        module = next((item for item in stage.modules if item.module_id == module_id), None)
        if module is None:
            return {
                "ok": False,
                "code": "PIPELINE_MODULE_NOT_COMPATIBLE",
                "message": f"module {module_id} is not compatible with {profile_id}/{stage_id}",
                "profile_id": profile_id,
                "stage_id": stage_id,
                "module_id": module_id,
            }
        if module.status == "coming_soon":
            return {
                "ok": False,
                "code": "COMING_SOON",
                "message": "pipeline module is not implemented yet",
                "profile_id": profile_id,
                "stage_id": stage_id,
                "module_id": module_id,
            }
        if module.status == "disabled":
            return {
                "ok": False,
                "code": "PIPELINE_MODULE_DISABLED",
                "message": "pipeline module is disabled",
                "profile_id": profile_id,
                "stage_id": stage_id,
                "module_id": module_id,
            }
        self._stage_module_overrides.setdefault(profile_id, {})[stage_id] = module_id
        return {
            "ok": True,
            "profile_id": profile_id,
            "stage_id": stage_id,
            "module_id": module_id,
            "persisted": False,
        }

    def _load_active_profile_id(self) -> str:
        path = runtime_config_path()
        file_values = read_runtime_values(path)
        candidate = file_values.get(ACTIVE_PIPELINE_ENV) or os.environ.get(
            ACTIVE_PIPELINE_ENV
        )
        if candidate and self._registry.get(candidate):
            return candidate
        return DEFAULT_PIPELINE_ID

    def _persist_active_profile(self, profile_id: str) -> bool:
        path = runtime_config_path()
        if path is None:
            return False
        path.parent.mkdir(parents=True, exist_ok=True)
        values = read_runtime_values(path)
        values[ACTIVE_PIPELINE_ENV] = profile_id
        path.write_text(serialize_env(values), encoding="utf-8")
        return True


def build_default_pipeline_registry() -> PipelineRegistry:
    profiles = {
        "vector_rag": build_vector_rag_profile(),
        "graph_rag": build_graph_rag_profile(),
    }
    return PipelineRegistry(profiles)
