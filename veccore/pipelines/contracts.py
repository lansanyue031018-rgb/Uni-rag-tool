"""Pipeline execution contracts shared by API and executor."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


SURFACE_STAGE_MAP = {
    "ingest": "ingest",
    "search": "retrieval",
    "manage": "store",
    "memory": "visualization",
    "reindex": "embedding",
    "eval": "eval",
}

SURFACE_OUTPUT_KIND = {
    "ingest": "ingest_result",
    "search": "retrieval_result",
    "manage": "management_view",
    "memory": "memory_view",
    "reindex": "reindex_job",
    "eval": "eval_result",
}


@dataclass(frozen=True)
class StageContract:
    profile_id: str
    stage_id: str
    input_kind: str
    output_kind: str
    selected_module_id: str
    implementation_path: str

    def to_dict(self) -> dict[str, str]:
        return {
            "profile_id": self.profile_id,
            "stage_id": self.stage_id,
            "input_kind": self.input_kind,
            "output_kind": self.output_kind,
            "selected_module_id": self.selected_module_id,
            "implementation_path": self.implementation_path,
        }


@dataclass(frozen=True)
class PipelineExecutionError:
    code: str
    message: str
    profile_id: str
    stage_id: str | None = None
    module_id: str | None = None
    implementation_path: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": False,
            "code": self.code,
            "message": self.message,
            "profile_id": self.profile_id,
            "stage_id": self.stage_id,
            "module_id": self.module_id,
            "implementation_path": self.implementation_path,
        }


@dataclass(frozen=True)
class PipelineExecutionResult:
    ok: bool
    profile_id: str
    stage_id: str
    module_id: str
    implementation_path: str
    output_kind: str
    data: Any
    code: str | None = None
    message: str | None = None

    def to_dict(self) -> dict[str, Any]:
        payload = {
            "ok": self.ok,
            "profile_id": self.profile_id,
            "stage_id": self.stage_id,
            "module_id": self.module_id,
            "implementation_path": self.implementation_path,
            "output_kind": self.output_kind,
            "data": self.data,
        }
        if self.code:
            payload["code"] = self.code
        if self.message:
            payload["message"] = self.message
        return payload
