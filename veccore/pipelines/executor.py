"""Executable pipeline stage dispatcher."""

from __future__ import annotations

import importlib
from collections.abc import Callable
from typing import Any

from .context import PipelineExecutionContext
from .contracts import (
    SURFACE_OUTPUT_KIND,
    SURFACE_STAGE_MAP,
    PipelineExecutionError,
    PipelineExecutionResult,
    StageContract,
)
from .registry import PipelineConfiguration, PipelineRegistry
from .stages import PipelineStage, StageModule


class PipelineExecutor:
    def __init__(
        self,
        registry: PipelineRegistry,
        configuration: PipelineConfiguration,
        context: PipelineExecutionContext | None = None,
    ) -> None:
        self.registry = registry
        self.configuration = configuration
        self.context = context or PipelineExecutionContext()

    def active_profile_payload(self) -> dict[str, Any]:
        profile_id = self.configuration.active_profile_id
        return self.registry.profile_payload(
            profile_id,
            active_profile_id=profile_id,
            include_stages=True,
        )

    def surfaces(self) -> dict[str, Any]:
        profile = self.configuration.active_profile()
        return {
            "ok": True,
            "active_profile_id": profile.profile_id,
            "surfaces": profile.surfaces,
            "contracts": [
                self.contract_for_stage(stage.stage_id).to_dict()
                for stage in sorted(profile.stages, key=lambda item: item.order)
            ],
        }

    def contract_for_stage(self, stage_id: str) -> StageContract:
        profile = self.configuration.active_profile()
        stage = profile.stage(stage_id)
        if stage is None:
            raise KeyError(stage_id)
        module = self._selected_module(stage)
        if module is None:
            raise KeyError(stage_id)
        return StageContract(
            profile_id=profile.profile_id,
            stage_id=stage.stage_id,
            input_kind=f"{profile.profile_id}.{stage.stage_id}.input",
            output_kind=f"{profile.profile_id}.{stage.stage_id}.output",
            selected_module_id=module.module_id,
            implementation_path=module.implementation_path,
        )

    def execute_surface(
        self,
        surface: str,
        payload: dict[str, Any] | None = None,
    ) -> PipelineExecutionResult | PipelineExecutionError:
        stage_id = SURFACE_STAGE_MAP[surface]
        payload = dict(payload or {})
        payload["surface"] = surface
        return self.execute_stage(
            stage_id,
            payload,
            module_id=self._module_for_surface(surface, payload),
            output_kind=SURFACE_OUTPUT_KIND[surface],
        )

    def execute_stage(
        self,
        stage_id: str,
        payload: dict[str, Any] | None = None,
        *,
        module_id: str | None = None,
        output_kind: str | None = None,
    ) -> PipelineExecutionResult | PipelineExecutionError:
        profile = self.configuration.active_profile()
        stage = profile.stage(stage_id)
        if stage is None:
            return PipelineExecutionError(
                code="PIPELINE_STAGE_NOT_FOUND",
                message=f"pipeline stage not found: {stage_id}",
                profile_id=profile.profile_id,
                stage_id=stage_id,
            )
        module = self._selected_module(stage, module_id)
        if module is None:
            return PipelineExecutionError(
                code="PIPELINE_MODULE_NOT_COMPATIBLE",
                message=(
                    f"module {module_id} is not compatible with "
                    f"{profile.profile_id}/{stage_id}"
                ),
                profile_id=profile.profile_id,
                stage_id=stage_id,
                module_id=module_id,
            )
        implementation = self._resolve_implementation(
            module.implementation_path,
            profile_id=profile.profile_id,
            stage_id=stage_id,
            module_id=module.module_id,
        )
        if isinstance(implementation, PipelineExecutionError):
            return implementation

        try:
            data = implementation(
                service=self._service_for_profile(profile.profile_id),
                context=self.context,
                **dict(payload or {}),
            )
        except ValueError as exc:
            return PipelineExecutionError(
                code="PIPELINE_STAGE_VALIDATION_ERROR",
                message=str(exc),
                profile_id=profile.profile_id,
                stage_id=stage_id,
                module_id=module.module_id,
                implementation_path=module.implementation_path,
            )
        except TypeError as exc:
            return PipelineExecutionError(
                code="PIPELINE_STAGE_CALL_ERROR",
                message=str(exc),
                profile_id=profile.profile_id,
                stage_id=stage_id,
                module_id=module.module_id,
                implementation_path=module.implementation_path,
            )

        ok = bool(not isinstance(data, dict) or data.get("ok", True))
        return PipelineExecutionResult(
            ok=ok,
            profile_id=profile.profile_id,
            stage_id=stage_id,
            module_id=module.module_id,
            implementation_path=module.implementation_path,
            output_kind=output_kind or f"{profile.profile_id}.{stage_id}.output",
            data=data,
            code=data.get("code") if isinstance(data, dict) else None,
            message=data.get("message") if isinstance(data, dict) else None,
        )

    def _module_for_surface(self, surface: str, payload: dict[str, Any]) -> str | None:
        profile_id = self.configuration.active_profile_id
        if profile_id == "graph_rag":
            if surface == "ingest":
                if payload.get("import_type") == "wordbook_json":
                    return "wordbook_json_parser"
                if payload.get("import_type") == "structured":
                    return "structured_graph_importer"
                return "csv_graph_importer"
            if surface == "search":
                return "graph_vector_retriever"
            if surface == "reindex":
                return "graph_node_edge_embedding"
            if surface == "eval":
                return "graph_basic_eval"
        return None

    def _selected_module(
        self,
        stage: PipelineStage,
        module_id: str | None = None,
    ) -> StageModule | None:
        selected_id = module_id or self.configuration.selected_module_id(
            self.configuration.active_profile_id,
            stage,
        )
        for module in stage.modules:
            if module.module_id == selected_id:
                return module
        return None

    def _resolve_implementation(
        self,
        implementation_path: str,
        *,
        profile_id: str,
        stage_id: str,
        module_id: str,
    ) -> Callable[..., Any] | PipelineExecutionError:
        module_path, _, attr_name = implementation_path.rpartition(".")
        if not module_path or not attr_name:
            return PipelineExecutionError(
                code="PIPELINE_IMPLEMENTATION_INVALID",
                message=f"invalid implementation path: {implementation_path}",
                profile_id=profile_id,
                stage_id=stage_id,
                module_id=module_id,
                implementation_path=implementation_path,
            )
        try:
            module = importlib.import_module(module_path)
            implementation = getattr(module, attr_name)
        except (ImportError, AttributeError) as exc:
            return PipelineExecutionError(
                code="PIPELINE_IMPLEMENTATION_NOT_FOUND",
                message=str(exc),
                profile_id=profile_id,
                stage_id=stage_id,
                module_id=module_id,
                implementation_path=implementation_path,
            )
        if not callable(implementation):
            return PipelineExecutionError(
                code="PIPELINE_IMPLEMENTATION_NOT_CALLABLE",
                message=f"implementation is not callable: {implementation_path}",
                profile_id=profile_id,
                stage_id=stage_id,
                module_id=module_id,
                implementation_path=implementation_path,
            )
        return implementation

    def _service_for_profile(self, profile_id: str) -> object:
        if profile_id == "graph_rag":
            return self.context.graph_service
        return self.context.rag_service
