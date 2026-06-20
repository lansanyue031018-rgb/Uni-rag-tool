"""Minimal MCP stdio adapter for the RAG runtime."""

from __future__ import annotations

import json
import sys
from typing import Any, Callable, TextIO

from veccore.rag.service import RagService, build_default_rag_service

JSON = dict[str, Any]


def _json_text(payload: object) -> list[dict[str, str]]:
    return [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}]


def tool_definitions() -> list[JSON]:
    return [
        {
            "name": "rag_health",
            "description": "Return RAG pipeline, embedding, and vector store health.",
            "inputSchema": {"type": "object", "properties": {}},
        },
        {
            "name": "rag_ingest_message",
            "description": "Ingest one or more messages into the local RAG store.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "text": {"type": "string"},
                    "texts": {"type": "array", "items": {"type": "string"}},
                    "source": {"type": "string"},
                    "role": {"type": "string"},
                    "metadata": {"type": "object"},
                },
            },
        },
        {
            "name": "rag_search",
            "description": "Search the local RAG store and pass results through rerank.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "top_k": {"type": "integer", "minimum": 1, "maximum": 20},
                },
                "required": ["query"],
            },
        },
    ]


class McpStdioServer:
    def __init__(self, service_factory: Callable[[], RagService] = build_default_rag_service) -> None:
        self._service_factory = service_factory

    def handle(self, message: JSON) -> JSON | None:
        method = message.get("method")
        request_id = message.get("id")
        if method == "notifications/initialized":
            return None
        try:
            result = self._dispatch(method, message.get("params") or {})
            return {"jsonrpc": "2.0", "id": request_id, "result": result}
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "error": {"code": -32000, "message": str(exc)},
            }

    def _dispatch(self, method: object, params: object) -> JSON:
        if method == "initialize":
            return {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "veccore-rag", "version": "0.2.0"},
            }
        if method == "tools/list":
            return {"tools": tool_definitions()}
        if method == "tools/call":
            if not isinstance(params, dict):
                raise ValueError("tools/call params must be an object")
            return self._call_tool(params)
        raise ValueError(f"unsupported method: {method}")

    def _call_tool(self, params: JSON) -> JSON:
        name = params.get("name")
        arguments = params.get("arguments") or {}
        if not isinstance(arguments, dict):
            raise ValueError("tool arguments must be an object")
        service = self._service_factory()
        if name == "rag_health":
            return {"content": _json_text(service.health()), "isError": False}
        if name == "rag_ingest_message":
            texts = arguments.get("texts")
            if not texts:
                text = arguments.get("text")
                texts = [text] if isinstance(text, str) else []
            result = service.ingest_messages(
                texts=[str(text) for text in texts],
                source=str(arguments.get("source") or "mcp"),
                role=str(arguments.get("role") or "user"),
                metadata=arguments.get("metadata")
                if isinstance(arguments.get("metadata"), dict)
                else None,
            )
            return {"content": _json_text(result), "isError": not bool(result.get("ok"))}
        if name == "rag_search":
            result = service.search(
                query=str(arguments.get("query") or ""),
                top_k=int(arguments.get("top_k") or 5),
            )
            return {"content": _json_text(result), "isError": not bool(result.get("ok"))}
        raise ValueError(f"unknown tool: {name}")


def _read_content_length_message(stream: TextIO, first_line: str) -> JSON | None:
    headers = [first_line]
    while True:
        line = stream.readline()
        if line == "":
            return None
        if line in ("\r\n", "\n"):
            break
        headers.append(line)
    content_length = 0
    for header in headers:
        name, _, value = header.partition(":")
        if name.lower() == "content-length":
            content_length = int(value.strip())
    if content_length <= 0:
        return None
    raw = stream.read(content_length)
    return json.loads(raw)


def read_message(stream: TextIO) -> JSON | None:
    first_line = stream.readline()
    if first_line == "":
        return None
    if first_line.lower().startswith("content-length:"):
        return _read_content_length_message(stream, first_line)
    if not first_line.strip():
        return None
    return json.loads(first_line)


def write_message(stream: TextIO, payload: JSON) -> None:
    raw = json.dumps(payload, ensure_ascii=False)
    encoded = raw.encode("utf-8")
    framed = f"Content-Length: {len(encoded)}\r\n\r\n".encode("ascii") + encoded
    buffer = getattr(stream, "buffer", None)
    if buffer is not None:
        buffer.write(framed)
        buffer.flush()
        return
    stream.write(framed.decode("utf-8"))
    stream.flush()


def main() -> None:
    server = McpStdioServer()
    while True:
        message = read_message(sys.stdin)
        if message is None:
            break
        response = server.handle(message)
        if response is not None:
            write_message(sys.stdout, response)


if __name__ == "__main__":
    main()
