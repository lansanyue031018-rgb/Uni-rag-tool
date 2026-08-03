"""Shared MCP tool definitions and dispatch for UniRAG RAG access."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable

from veccore.rag.service import RagService, build_default_rag_service

JSON = dict[str, Any]
MCP_PROTOCOL_VERSION = "2024-11-05"
MCP_SERVER_INFO = {"name": "veccore-rag", "version": "0.2.0"}


@dataclass(frozen=True)
class McpToolDefinition:
    name: str
    description: str
    input_schema: JSON

    def to_payload(self) -> JSON:
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.input_schema,
        }


RAG_TOOL_DEFINITIONS: tuple[McpToolDefinition, ...] = (
    McpToolDefinition(
        name="rag_health",
        description=(
            "返回 RAG 流程、嵌入与向量存储的健康状态，并提供 Agent 调用约定。"
        ),
        input_schema={
            "type": "object",
            "description": "无需参数。建议 Agent 在使用其他 RAG 工具前先调用。",
            "properties": {},
            "examples": [{}],
        },
    ),
    McpToolDefinition(
        name="rag_ingest_message",
        description="将一条或多条消息写入本地 RAG 存储。",
        input_schema={
            "type": "object",
            "properties": {
                "text": {
                    "type": "string",
                    "description": "UTF-8 编码的单条脱敏文本。",
                },
                "texts": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "UTF-8 编码的多条脱敏文本。",
                },
                "source": {
                    "type": "string",
                    "description": "可选的非敏感来源标签。",
                },
                "role": {
                    "type": "string",
                    "description": "消息角色，默认 user。",
                },
                "metadata": {
                    "type": "object",
                    "description": "可选的非敏感结构化元数据。",
                },
            },
            "examples": [
                {
                    "text": "脱敏后的中文设计结论",
                    "source": "mcp",
                    "role": "assistant",
                    "metadata": {},
                }
            ],
        },
    ),
    McpToolDefinition(
        name="rag_search",
        description="检索本地 RAG 存储，并将结果继续传入重排阶段。",
        input_schema={
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "UTF-8 编码的中文或英文检索问题。",
                },
                "top_k": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 20,
                    "default": 5,
                    "description": "最多返回多少条结果。",
                },
            },
            "required": ["query"],
            "examples": [{"query": "中文检索问题", "top_k": 5}],
        },
    ),
)


def _json_text(payload: object) -> list[dict[str, str]]:
    return [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}]


def tool_definitions() -> list[JSON]:
    return [definition.to_payload() for definition in RAG_TOOL_DEFINITIONS]


def _agent_usage() -> JSON:
    return {
        "encoding": "UTF-8",
        "content_type": "application/json; charset=utf-8",
        "tools": {
            "rag_health": "读取 RAG、嵌入与向量存储健康状态。",
            "rag_ingest_message": "将确认已脱敏的文本持久写入本地 RAG。",
            "rag_search": "检索本地 RAG 并返回召回结果。",
        },
        "recommended_flow": [
            "先调用 rag_health。",
            "需要查询时调用 rag_search。",
            "确认内容已脱敏后再调用 rag_ingest_message。",
        ],
        "few_shot": {
            "rag_health": {},
            "rag_ingest_message": {
                "text": "脱敏后的中文设计结论",
                "source": "mcp",
                "role": "assistant",
                "metadata": {},
            },
            "rag_search": {"query": "中文检索问题", "top_k": 5},
        },
    }


class McpToolDispatcher:
    def __init__(
        self,
        service_factory: Callable[[], RagService] = build_default_rag_service,
    ) -> None:
        self._service_factory = service_factory

    def initialize_result(self) -> JSON:
        return {
            "protocolVersion": MCP_PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": dict(MCP_SERVER_INFO),
        }

    def list_tools_result(self) -> JSON:
        return {"tools": tool_definitions()}

    def call_tool(self, name: object, arguments: object | None = None) -> JSON:
        if not isinstance(name, str) or not name.strip():
            raise ValueError("tool name must be a non-empty string")
        normalized_arguments = arguments or {}
        if not isinstance(normalized_arguments, dict):
            raise ValueError("tool arguments must be an object")
        service = self._service_factory()
        if name == "rag_health":
            health = {**service.health(), "agent_usage": _agent_usage()}
            return {"content": _json_text(health), "isError": False}
        if name == "rag_ingest_message":
            texts = normalized_arguments.get("texts")
            if not texts:
                text = normalized_arguments.get("text")
                texts = [text] if isinstance(text, str) else []
            result = service.ingest_messages(
                texts=[str(text) for text in texts],
                source=str(normalized_arguments.get("source") or "mcp"),
                role=str(normalized_arguments.get("role") or "user"),
                metadata=normalized_arguments.get("metadata")
                if isinstance(normalized_arguments.get("metadata"), dict)
                else None,
            )
            return {"content": _json_text(result), "isError": not bool(result.get("ok"))}
        if name == "rag_search":
            result = service.search(
                query=str(normalized_arguments.get("query") or ""),
                top_k=int(normalized_arguments.get("top_k") or 5),
            )
            return {"content": _json_text(result), "isError": not bool(result.get("ok"))}
        raise ValueError(f"unknown tool: {name}")
