"""Pipeline profile and stage primitives."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

PipelineStatus = Literal["stable", "experimental", "coming_soon", "disabled"]

STAGE_IDS = (
    "ingest",
    "segmentation",
    "extraction",
    "embedding",
    "store",
    "retrieval",
    "rerank",
    "visualization",
    "eval",
)


@dataclass(frozen=True)
class StageModule:
    module_id: str
    name: str
    status: PipelineStatus
    implementation_path: str
    description: str
    capabilities: tuple[str, ...] = ()
    disabled_reason: str | None = None
    config_schema: dict[str, Any] = field(default_factory=dict)

    def to_dict(
        self,
        *,
        compatible: bool,
        disabled_reason: str | None = None,
    ) -> dict[str, Any]:
        return {
            "module_id": self.module_id,
            "name": self.name,
            "status": self.status,
            "implementation_path": self.implementation_path,
            "description": self.description,
            "capabilities": list(self.capabilities),
            "compatible": compatible,
            "disabled_reason": disabled_reason or self.disabled_reason,
            "config_schema": dict(self.config_schema),
        }


@dataclass(frozen=True)
class PipelineStage:
    stage_id: str
    name: str
    selected_module_id: str
    modules: tuple[StageModule, ...]
    order: int
    description: str = ""

    def __post_init__(self) -> None:
        if self.stage_id not in STAGE_IDS:
            raise ValueError(f"unsupported pipeline stage: {self.stage_id}")
        module_ids = {module.module_id for module in self.modules}
        if self.selected_module_id not in module_ids:
            raise ValueError(
                f"selected module {self.selected_module_id} is not in {self.stage_id}"
            )

    def to_dict(
        self,
        *,
        compatible_modules: list[dict[str, Any]],
    ) -> dict[str, Any]:
        return {
            "stage_id": self.stage_id,
            "name": self.name,
            "order": self.order,
            "description": self.description,
            "selected_module_id": self.selected_module_id,
            "modules": compatible_modules,
        }


@dataclass(frozen=True)
class PipelineProfile:
    profile_id: str
    name: str
    description: str
    stages: tuple[PipelineStage, ...]
    surfaces: dict[str, Any]

    def __post_init__(self) -> None:
        stage_ids = [stage.stage_id for stage in self.stages]
        missing = [stage_id for stage_id in STAGE_IDS if stage_id not in stage_ids]
        if missing:
            raise ValueError(
                f"profile {self.profile_id} is missing stage(s): {', '.join(missing)}"
            )
        if len(stage_ids) != len(set(stage_ids)):
            raise ValueError(f"profile {self.profile_id} has duplicate stages")

    def stage(self, stage_id: str) -> PipelineStage | None:
        for stage in self.stages:
            if stage.stage_id == stage_id:
                return stage
        return None
