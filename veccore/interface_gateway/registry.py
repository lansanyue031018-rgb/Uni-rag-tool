"""Interface connector registry for agent-facing capability boundaries."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Literal

from veccore.interface_gateway.mcp_tools import tool_definitions

ConnectorStatus = Literal["stable", "experimental", "coming_soon", "disabled"]
CapabilitySurface = Literal["agent", "webui_admin"]


@dataclass(frozen=True)
class InterfaceCapability:
    id: str
    name: str
    core_capability: str
    surface: CapabilitySurface
    exposed_to_agent: bool
    mcp_tool: str | None
    rest_endpoint: str | None
    description: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class InterfaceConnector:
    id: str
    name: str
    target_agent: str
    transport_id: str
    status: ConnectorStatus
    description: str
    exposed_tools: list[str] = field(default_factory=list)
    exposed_capability_ids: list[str] = field(default_factory=list)
    permissions: dict[str, bool] = field(default_factory=dict)
    config_hint: list[str] = field(default_factory=list)
    response_policy: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def default_interface_capabilities() -> list[InterfaceCapability]:
    return [
        InterfaceCapability(
            id="core.health",
            name="RAG health",
            core_capability="health",
            surface="agent",
            exposed_to_agent=True,
            mcp_tool="rag_health",
            rest_endpoint="GET /api/rag/health",
            description="为 Agent 与本地诊断提供稳定健康状态载荷。",
        ),
        InterfaceCapability(
            id="core.ingest_message",
            name="Ingest message",
            core_capability="ingest_message",
            surface="agent",
            exposed_to_agent=True,
            mcp_tool="rag_ingest_message",
            rest_endpoint="POST /api/ingest/message",
            description="将原始消息持久写入 Markdown 与 SQLite 的入库能力。",
        ),
        InterfaceCapability(
            id="core.search",
            name="Agent search",
            core_capability="search",
            surface="agent",
            exposed_to_agent=True,
            mcp_tool="rag_search",
            rest_endpoint="POST /api/search/test",
            description="不暴露 WebUI 调试分数的 Agent 安全检索路径。",
        ),
        InterfaceCapability(
            id="admin.chunk_management",
            name="Chunk management",
            core_capability="chunk_management",
            surface="webui_admin",
            exposed_to_agent=False,
            mcp_tool=None,
            rest_endpoint="GET/PATCH/DELETE /api/chunks/{chunk_id}",
            description="用于检查、编辑、软删除 chunk 与触发重新嵌入的管理能力。",
        ),
        InterfaceCapability(
            id="admin.embedding_reindex",
            name="Embedding reindex",
            core_capability="embedding_reindex",
            surface="webui_admin",
            exposed_to_agent=False,
            mcp_tool=None,
            rest_endpoint="POST /api/reindex/embedding",
            description="本阶段由本地管理端同步触发的嵌入重建流程。",
        ),
        InterfaceCapability(
            id="admin.retrieval_logs",
            name="Retrieval logs",
            core_capability="retrieval_logs",
            surface="webui_admin",
            exposed_to_agent=False,
            mcp_tool=None,
            rest_endpoint="GET /api/retrieval-logs",
            description="仅供 WebUI 查看检索日志与调试分数的管理能力。",
        ),
        InterfaceCapability(
            id="admin.eval_loop",
            name="Retrieval eval loop",
            core_capability="eval",
            surface="webui_admin",
            exposed_to_agent=False,
            mcp_tool=None,
            rest_endpoint="POST /api/eval/run",
            description="手动种子数据与指标计算组成的检索评估流程。",
        ),
    ]


def default_interface_connectors() -> list[InterfaceConnector]:
    stable_tools = [tool["name"] for tool in tool_definitions()]
    stable_capabilities = ["core.health", "core.ingest_message", "core.search"]
    agent_permissions = {
        "health": True,
        "ingest": True,
        "search": True,
        "get_chunk": False,
        "reembed": False,
        "admin": False,
        "debug_search": False,
        "eval": False,
    }
    local_http_tools = stable_tools.copy()
    return [
        InterfaceConnector(
            id="generic_mcp_connector",
            name="Generic MCP Connector",
            target_agent="generic_mcp_client",
            transport_id="mcp_stdio_transport",
            status="stable",
            description="面向本地 Agent 的标准 MCP stdio 连接器。",
            exposed_tools=stable_tools,
            exposed_capability_ids=stable_capabilities,
            permissions=agent_permissions,
            config_hint=["python -m veccore.interface_gateway.mcp_stdio_server"],
            response_policy={
                "on_unavailable": "return_message",
                "on_timeout": "fallback_keyword_search",
            },
        ),
        InterfaceConnector(
            id="codex_desktop_mcp_connector",
            name="Codex Desktop MCP Connector",
            target_agent="codex_desktop",
            transport_id="mcp_stdio_transport",
            status="stable",
            description="围绕 MCP stdio 服务的 Codex Desktop config.toml 配置包装层。",
            exposed_tools=stable_tools,
            exposed_capability_ids=stable_capabilities,
            permissions=agent_permissions,
            config_hint=[
                "command=powershell",
                "args=-File scripts/run-mcp-server.ps1",
            ],
            response_policy={
                "on_unavailable": "return_message",
                "on_low_confidence": "return_empty_with_reason",
            },
        ),
        InterfaceConnector(
            id="unirag_http_mcp_connector",
            name="UniRAG HTTP MCP Connector",
            target_agent="codex_or_http_mcp_client",
            transport_id="http_streamable_mcp_transport",
            status="stable",
            description="复用 Console API 端口的 HTTP MCP 连接器，适合常驻 HTTP MCP 客户端。",
            exposed_tools=local_http_tools,
            exposed_capability_ids=stable_capabilities,
            permissions=agent_permissions,
            config_hint=[
                "url=http://127.0.0.1:8765/mcp",
                "enabled_tools=rag_health,rag_ingest_message,rag_search",
            ],
            response_policy={
                "on_unavailable": "return_message",
                "on_timeout": "retry_http_request",
            },
        ),
        InterfaceConnector(
            id="rest_api_connector",
            name="REST API Connector",
            target_agent="script_or_backend_client",
            transport_id="rest_http_transport",
            status="experimental",
            description="供脚本与后端服务接入的 HTTP 集成表面。",
            exposed_tools=[],
            exposed_capability_ids=stable_capabilities,
            permissions=agent_permissions,
            config_hint=[
                "GET /api/rag/health",
                "POST /api/ingest/message",
                "POST /api/search/test with debug=false for agent-safe use",
            ],
            response_policy={"on_unavailable": "http_error"},
        ),
        InterfaceConnector(
            id="openclaw_mcp_connector",
            name="OpenClaw MCP Connector",
            target_agent="openclaw_or_openai_style_agent",
            transport_id="mcp_stdio_transport",
            status="coming_soon",
            description="面向 OpenClaw 风格工具协议的预留连接器，当前尚未启用。",
            exposed_tools=[],
            exposed_capability_ids=[],
            permissions={**agent_permissions, "ingest": False, "search": False},
            config_hint=["coming soon"],
            response_policy={"on_unavailable": "return_message"},
        ),
    ]


class InterfaceRegistry:
    def __init__(
        self,
        connectors: list[InterfaceConnector] | None = None,
        capabilities: list[InterfaceCapability] | None = None,
        active_connector_id: str = "generic_mcp_connector",
    ) -> None:
        self._connectors = connectors or default_interface_connectors()
        self._capabilities = capabilities or default_interface_capabilities()
        self._active_connector_id = active_connector_id

    def list_connectors(self) -> list[InterfaceConnector]:
        return sorted(self._connectors, key=lambda connector: connector.id)

    def list_capabilities(self) -> list[InterfaceCapability]:
        return sorted(self._capabilities, key=lambda capability: capability.id)

    def active_connector_id(self) -> str:
        return self._active_connector_id

    def connector_health(self, connector_id: str) -> dict[str, object]:
        connector = next(
            (
                connector
                for connector in self._connectors
                if connector.id == connector_id
            ),
            None,
        )
        if connector is None:
            return {
                "ok": False,
                "connector_id": connector_id,
                "status": "unknown_connector",
                "message": "connector is not registered; core console and RAG APIs are unaffected",
            }
        return {
            "ok": connector.status in {"stable", "experimental"},
            "connector_id": connector.id,
            "status": connector.status,
            "transport_id": connector.transport_id,
            "exposed_tools": connector.exposed_tools,
            "message": "connector metadata is available",
        }

    def to_connectors_payload(self) -> dict[str, object]:
        connectors = self.list_connectors()
        capabilities = self.list_capabilities()
        return {
            "ok": True,
            "active_connector": self._active_connector_id,
            "connectors": [connector.to_dict() for connector in connectors],
            "count": len(connectors),
            "agent_exposed_tools": sorted(
                {
                    tool
                    for connector in connectors
                    for tool in connector.exposed_tools
                    if connector.status in {"stable", "experimental"}
                }
            ),
            "admin_only_capabilities": [
                capability.id
                for capability in capabilities
                if not capability.exposed_to_agent
            ],
        }

    def to_capabilities_payload(self) -> dict[str, object]:
        capabilities = self.list_capabilities()
        return {
            "ok": True,
            "capabilities": [capability.to_dict() for capability in capabilities],
            "count": len(capabilities),
            "agent_exposed": [
                capability.id
                for capability in capabilities
                if capability.exposed_to_agent
            ],
            "webui_admin_only": [
                capability.id
                for capability in capabilities
                if capability.surface == "webui_admin"
            ],
            "mcp_tools": [
                capability.mcp_tool
                for capability in capabilities
                if capability.mcp_tool is not None
            ],
        }
