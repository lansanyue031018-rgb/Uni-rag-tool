"""Minimal MCP stdio adapter for the RAG runtime."""

from __future__ import annotations

import json
import sys
from typing import Any, BinaryIO, Callable

from veccore.interface_gateway.mcp_tools import McpToolDispatcher
from veccore.rag.service import RagService, build_default_rag_service

JSON = dict[str, Any]


def tool_definitions() -> list[JSON]:
    return McpToolDispatcher().list_tools_result()["tools"]


class McpStdioServer:
    def __init__(self, service_factory: Callable[[], RagService] = build_default_rag_service) -> None:
        self._dispatcher = McpToolDispatcher(service_factory)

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
            return self._dispatcher.initialize_result()
        if method == "tools/list":
            return self._dispatcher.list_tools_result()
        if method == "tools/call":
            if not isinstance(params, dict):
                raise ValueError("tools/call params must be an object")
            return self._dispatcher.call_tool(
                params.get("name"),
                params.get("arguments"),
            )
        raise ValueError(f"unsupported method: {method}")


def _read_content_length_message(stream: BinaryIO, first_line: bytes) -> JSON | None:
    headers = [first_line]
    while True:
        line = stream.readline()
        if line == b"":
            return None
        if line in (b"\r\n", b"\n"):
            break
        headers.append(line)
    content_length = 0
    for header in headers:
        name, _, value = header.decode("ascii", errors="replace").partition(":")
        if name.lower() == "content-length":
            content_length = int(value.strip())
    if content_length <= 0:
        return None
    raw = stream.read(content_length)
    return json.loads(raw.decode("utf-8"))


def read_message(stream: BinaryIO) -> JSON | None:
    first_line = stream.readline()
    if first_line == b"":
        return None
    if first_line.lower().startswith(b"content-length:"):
        return _read_content_length_message(stream, first_line)
    if not first_line.strip():
        return None
    return json.loads(first_line.decode("utf-8"))


def write_message(stream: BinaryIO, payload: JSON) -> None:
    raw = json.dumps(payload, ensure_ascii=False)
    encoded = raw.encode("utf-8")
    framed = f"Content-Length: {len(encoded)}\r\n\r\n".encode("ascii") + encoded
    stream.write(framed)
    stream.flush()


def main() -> None:
    server = McpStdioServer()
    while True:
        message = read_message(sys.stdin.buffer)
        if message is None:
            break
        response = server.handle(message)
        if response is not None:
            write_message(sys.stdout.buffer, response)


if __name__ == "__main__":
    main()
