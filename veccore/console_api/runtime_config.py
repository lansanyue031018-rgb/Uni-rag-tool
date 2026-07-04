"""Runtime configuration endpoints for local desktop/admin use."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

SENSITIVE_NAMES = {"VECCORE_EMBEDDING_API_KEY"}


CONFIG_FIELDS: list[dict[str, Any]] = [
    {
        "name": "VECCORE_ACTIVE_PIPELINE",
        "label": "Active Pipeline Profile",
        "module_ids": [],
        "type": "string",
        "restart_required": False,
    },
    {
        "name": "VECCORE_EMBEDDING_API_BASE",
        "label": "Embedding API Base",
        "module_ids": ["openai_compatible_embedding", "graph_node_edge_embedding"],
        "type": "string",
        "restart_required": True,
    },
    {
        "name": "VECCORE_EMBEDDING_API_KEY",
        "label": "Embedding API Key",
        "module_ids": ["openai_compatible_embedding", "graph_node_edge_embedding"],
        "type": "password",
        "sensitive": True,
        "restart_required": True,
    },
    {
        "name": "VECCORE_EMBEDDING_MODEL",
        "label": "Embedding Model",
        "module_ids": ["openai_compatible_embedding", "graph_node_edge_embedding"],
        "type": "string",
        "restart_required": True,
        "reindex_required": True,
    },
    {
        "name": "VECCORE_EMBEDDING_TIMEOUT_SECONDS",
        "label": "Embedding Timeout Seconds",
        "module_ids": ["openai_compatible_embedding", "graph_node_edge_embedding"],
        "type": "number",
        "restart_required": True,
    },
    {
        "name": "VECCORE_CHUNK_SIZE",
        "label": "Chunk Size",
        "module_ids": ["fixed_length_chunker"],
        "type": "number",
        "restart_required": True,
        "reindex_required": True,
    },
    {
        "name": "VECCORE_CHUNK_OVERLAP",
        "label": "Chunk Overlap",
        "module_ids": ["fixed_length_chunker"],
        "type": "number",
        "restart_required": True,
        "reindex_required": True,
    },
    {
        "name": "VECCORE_RAG_DB_PATH",
        "label": "SQLite RAG DB Path",
        "module_ids": ["sqlite_blob_vectorstore"],
        "type": "path",
        "restart_required": True,
    },
    {
        "name": "VECCORE_GRAPH_RAG_DB_PATH",
        "label": "SQLite Graph RAG DB Path",
        "module_ids": ["graph_rag_store_sqlite"],
        "type": "path",
        "restart_required": True,
    },
    {
        "name": "VECCORE_RAW_MD_DIR",
        "label": "Raw Markdown Directory",
        "module_ids": ["fixed_length_chunker", "list_chunk_view"],
        "type": "path",
        "restart_required": True,
    },
]

ALLOWED_NAMES = {field["name"] for field in CONFIG_FIELDS}


class RuntimeConfigPatchBody(BaseModel):
    values: dict[str, str | None] = Field(default_factory=dict)


def parse_env_content(content: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        separator = line.find("=")
        if separator <= 0:
            continue
        name = line[:separator].strip()
        value = line[separator + 1 :].strip()
        if not name.replace("_", "A").isalnum() or name[0].isdigit():
            continue
        if (
            len(value) >= 2
            and ((value[0] == '"' and value[-1] == '"') or (value[0] == "'" and value[-1] == "'"))
        ):
            value = value[1:-1]
        values[name] = value
    return values


def serialize_env(values: dict[str, str]) -> str:
    return "\n".join(f"{name}={value}" for name, value in sorted(values.items())) + "\n"


def runtime_config_path() -> Path | None:
    configured = os.environ.get("VECCORE_RUNTIME_CONFIG_PATH")
    if configured:
        return Path(configured)
    return None


def read_runtime_values(path: Path | None) -> dict[str, str]:
    if path and path.exists():
        return parse_env_content(path.read_text(encoding="utf-8"))
    return {}


def mask_value(name: str, value: str | None) -> str:
    if not value:
        return ""
    if name not in SENSITIVE_NAMES:
        return value
    if len(value) <= 8:
        return "****"
    return f"{value[:4]}...{value[-4:]}"


def source_for(name: str, file_values: dict[str, str]) -> str:
    if name in file_values:
        return "runtime_env"
    if os.environ.get(name):
        return "process_env"
    return "default"


def validate_values(values: dict[str, str | None]) -> dict[str, str]:
    unknown = sorted(set(values) - ALLOWED_NAMES)
    if unknown:
        raise HTTPException(
            status_code=400,
            detail={"code": "UNKNOWN_CONFIG_FIELD", "fields": unknown},
        )
    normalized: dict[str, str] = {}
    for name, value in values.items():
        text = "" if value is None else str(value).strip()
        if name in {"VECCORE_CHUNK_SIZE", "VECCORE_CHUNK_OVERLAP"} and text:
            try:
                number = int(text)
            except ValueError as exc:
                raise HTTPException(
                    status_code=400,
                    detail={"code": "INVALID_CONFIG_VALUE", "field": name},
                ) from exc
            if number < 0:
                raise HTTPException(
                    status_code=400,
                    detail={"code": "INVALID_CONFIG_VALUE", "field": name},
                )
        if name == "VECCORE_EMBEDDING_TIMEOUT_SECONDS" and text:
            try:
                number = float(text)
            except ValueError as exc:
                raise HTTPException(
                    status_code=400,
                    detail={"code": "INVALID_CONFIG_VALUE", "field": name},
                ) from exc
            if number <= 0:
                raise HTTPException(
                    status_code=400,
                    detail={"code": "INVALID_CONFIG_VALUE", "field": name},
                )
        if name == "VECCORE_ACTIVE_PIPELINE" and text:
            if text not in {"vector_rag", "graph_rag"}:
                raise HTTPException(
                    status_code=400,
                    detail={"code": "INVALID_CONFIG_VALUE", "field": name},
                )
        normalized[name] = text
    return normalized


def config_payload() -> dict[str, object]:
    path = runtime_config_path()
    file_values = read_runtime_values(path)
    values = []
    for field in CONFIG_FIELDS:
        name = field["name"]
        raw_value = file_values.get(name, os.environ.get(name, ""))
        values.append(
            {
                **field,
                "value": mask_value(name, raw_value),
                "has_value": bool(raw_value),
                "source": source_for(name, file_values),
            }
        )
    return {
        "ok": True,
        "runtime_config_path": str(path) if path else None,
        "writable": path is not None,
        "user_data_dir": os.environ.get("UNIRAG_USER_DATA_DIR"),
        "data_dir": os.environ.get("UNIRAG_DATA_DIR"),
        "log_dir": os.environ.get("UNIRAG_LOG_DIR"),
        "fields": values,
    }


def create_runtime_config_router(*, prefix: str = "/api") -> APIRouter:
    router = APIRouter(prefix=prefix, tags=["runtime-config"])

    @router.get("/runtime/config")
    async def get_runtime_config() -> dict[str, object]:
        return config_payload()

    @router.patch("/runtime/config")
    async def update_runtime_config(body: RuntimeConfigPatchBody) -> dict[str, object]:
        path = runtime_config_path()
        if path is None:
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "RUNTIME_CONFIG_NOT_WRITABLE",
                    "message": "No runtime config path is configured for this process.",
                },
            )
        updated_values = validate_values(body.values)
        path.parent.mkdir(parents=True, exist_ok=True)
        existing = read_runtime_values(path)
        existing.update(updated_values)
        path.write_text(serialize_env(existing), encoding="utf-8")
        return {
            **config_payload(),
            "restart_required": True,
            "message": "Runtime config saved. Restart the desktop backend to apply changes.",
        }

    return router
