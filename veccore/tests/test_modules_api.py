from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from veccore.console_api.app import app as console_app
from veccore.console_api.interface import create_interface_router
from veccore.console_api.mcp import create_mcp_router
from veccore.console_api.modules import create_modules_router, module_registry_health_payload
from veccore.console_api.rag import create_rag_router
from veccore.core.config import ModuleConfiguration
from veccore.core.defaults import build_default_registry
from veccore.interface_gateway.registry import InterfaceRegistry
from veccore.rag.service import RagService
from veccore.vectorstores.sqlite_blob import SQLiteBlobVectorStore


class BrokenInterfaceRegistry(InterfaceRegistry):
    def to_connectors_payload(self) -> dict[str, object]:
        raise RuntimeError("connector registry unavailable")


class ModulesApiTests(unittest.TestCase):
    def setUp(self) -> None:
        registry = build_default_registry()
        configuration = ModuleConfiguration(registry)
        app = FastAPI()
        app.include_router(create_modules_router(registry, configuration))
        self.client = TestClient(app)

    def test_standalone_console_app_exposes_health_and_modules(self) -> None:
        client = TestClient(console_app)

        health = client.get("/health")
        modules = client.get("/api/modules")

        self.assertEqual(200, health.status_code)
        self.assertEqual("ok", health.json()["status"])
        self.assertEqual(200, modules.status_code)
        self.assertTrue(modules.json()["modules"])

    def test_list_modules(self) -> None:
        response = self.client.get("/api/modules")

        self.assertEqual(200, response.status_code)
        payload = response.json()
        self.assertTrue(payload["ok"])
        self.assertGreaterEqual(payload["count"], 5)
        self.assertEqual(
            {
                "embedding",
                "chunking",
                "vectorstore",
                "retrieval",
                "rerank",
                "evaluation",
                "visualization",
                "extraction",
                "agent_connector",
                "transport_adapter",
            },
            set(payload["categories"]),
        )

    def test_list_modules_by_category(self) -> None:
        response = self.client.get("/api/modules/vectorstore")

        self.assertEqual(200, response.status_code)
        payload = response.json()
        self.assertTrue(payload["ok"])
        self.assertTrue(payload["modules"])
        self.assertTrue(
            all(module["category"] == "vectorstore" for module in payload["modules"])
        )

    def test_module_registry_health_is_observable(self) -> None:
        response = self.client.get("/api/modules/health")

        self.assertEqual(200, response.status_code)
        payload = response.json()
        self.assertEqual("ok", payload["status"])
        self.assertEqual({}, payload["active_modules"])
        self.assertGreaterEqual(payload["registry"]["count"], 5)

    def test_activate_coming_soon_module_returns_conflict(self) -> None:
        response = self.client.patch(
            "/api/settings/active-modules",
            json={"modules": {"vectorstore": "pgvector"}},
        )

        self.assertEqual(409, response.status_code)
        payload = response.json()["detail"]
        self.assertEqual("COMING_SOON", payload["code"])
        self.assertTrue(payload["message"])


class InterfaceApiTests(unittest.TestCase):
    def setUp(self) -> None:
        app = FastAPI()
        app.include_router(create_interface_router(InterfaceRegistry()))
        self.client = TestClient(app)

    def test_standalone_console_app_exposes_interface_endpoints(self) -> None:
        client = TestClient(console_app)

        connectors = client.get("/api/interface/connectors")
        capabilities = client.get("/api/interface/capabilities")

        self.assertEqual(200, connectors.status_code)
        self.assertEqual(200, capabilities.status_code)
        self.assertTrue(connectors.json()["connectors"])
        self.assertTrue(capabilities.json()["capabilities"])

    def test_lists_agent_connectors_without_admin_tools(self) -> None:
        response = self.client.get("/api/interface/connectors")

        self.assertEqual(200, response.status_code)
        payload = response.json()
        connector_ids = {connector["id"] for connector in payload["connectors"]}

        self.assertEqual("generic_mcp_connector", payload["active_connector"])
        self.assertIn("generic_mcp_connector", connector_ids)
        self.assertIn("codex_desktop_mcp_connector", connector_ids)
        self.assertIn("unirag_http_mcp_connector", connector_ids)
        self.assertIn("rest_api_connector", connector_ids)
        self.assertIn("openclaw_mcp_connector", connector_ids)
        self.assertEqual(
            ["rag_health", "rag_ingest_message", "rag_search"],
            payload["agent_exposed_tools"],
        )
        self.assertEqual("http://127.0.0.1:8765/mcp", payload["http_mcp"]["endpoint_url"])
        self.assertTrue(payload["http_mcp"]["local_only_safe"])
        self.assertIn("admin.eval_loop", payload["admin_only_capabilities"])

        generic = next(
            connector
            for connector in payload["connectors"]
            if connector["id"] == "generic_mcp_connector"
        )
        self.assertFalse(generic["permissions"]["admin"])
        self.assertFalse(generic["permissions"]["debug_search"])
        self.assertFalse(generic["permissions"]["eval"])

    def test_capability_mapping_marks_webui_admin_boundaries(self) -> None:
        response = self.client.get("/api/interface/capabilities")

        self.assertEqual(200, response.status_code)
        payload = response.json()
        capability_by_id = {
            capability["id"]: capability
            for capability in payload["capabilities"]
        }

        self.assertEqual(
            ["rag_health", "rag_ingest_message", "rag_search"],
            payload["mcp_tools"],
        )
        self.assertEqual(
            ["core.health", "core.ingest_message", "core.search"],
            payload["agent_exposed"],
        )
        self.assertFalse(
            capability_by_id["admin.embedding_reindex"]["exposed_to_agent"]
        )
        self.assertFalse(capability_by_id["admin.eval_loop"]["exposed_to_agent"])
        self.assertEqual(
            "POST /api/search/test",
            capability_by_id["core.search"]["rest_endpoint"],
        )

    def test_unknown_connector_health_is_isolated(self) -> None:
        registry = InterfaceRegistry()

        result = registry.connector_health("missing_connector")

        self.assertFalse(result["ok"])
        self.assertEqual("unknown_connector", result["status"])
        self.assertIn("unaffected", result["message"])

    def test_connector_registry_failure_does_not_break_console_or_rag(self) -> None:
        registry = build_default_registry()
        configuration = ModuleConfiguration(registry)
        with tempfile.TemporaryDirectory() as tmpdir:
            service = RagService(
                store=SQLiteBlobVectorStore(str(Path(tmpdir) / "rag.db")),
                embedder=None,
                embedding_config_error="test embedding disabled",
                raw_md_dir=str(Path(tmpdir) / "raw-md"),
            )
            try:
                app = FastAPI()
                app.include_router(create_modules_router(registry, configuration))
                app.include_router(create_rag_router(lambda: service))
                app.include_router(create_interface_router(BrokenInterfaceRegistry()))

                @app.get("/health")
                async def health() -> dict[str, object]:
                    return module_registry_health_payload(registry, configuration)

                client = TestClient(app, raise_server_exceptions=False)

                interface = client.get("/api/interface/connectors")
                health_response = client.get("/health")
                modules = client.get("/api/modules")
                rag_health = client.get("/api/rag/health")

                self.assertEqual(500, interface.status_code)
                self.assertEqual(200, health_response.status_code)
                self.assertEqual("ok", health_response.json()["status"])
                self.assertEqual(200, modules.status_code)
                self.assertTrue(modules.json()["modules"])
                self.assertEqual(200, rag_health.status_code)
                self.assertEqual("ok", rag_health.json()["status"])
            finally:
                service.close()


class HttpMcpApiTests(unittest.TestCase):
    def test_standalone_console_app_exposes_http_mcp_route(self) -> None:
        client = TestClient(console_app)
        response = client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        )

        self.assertEqual(200, response.status_code)
        self.assertEqual("2024-11-05", response.json()["result"]["protocolVersion"])

    def test_http_mcp_initialize_list_and_call(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            service = RagService(
                store=SQLiteBlobVectorStore(str(Path(tmpdir) / "rag.db")),
                embedder=None,
                embedding_config_error="test embedding disabled",
                raw_md_dir=str(Path(tmpdir) / "raw-md"),
            )
            try:
                app = FastAPI()
                app.include_router(create_mcp_router(lambda: service))
                client = TestClient(app)

                initialize = client.post(
                    "/mcp",
                    json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
                )
                tools_list = client.post(
                    "/mcp",
                    json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
                )
                ingest = client.post(
                    "/mcp",
                    json={
                        "jsonrpc": "2.0",
                        "id": 3,
                        "method": "tools/call",
                        "params": {
                            "name": "rag_ingest_message",
                            "arguments": {"text": "http mcp smoke memory", "source": "http-mcp"},
                        },
                    },
                )
                search = client.post(
                    "/mcp",
                    json={
                        "jsonrpc": "2.0",
                        "id": 4,
                        "method": "tools/call",
                        "params": {
                            "name": "rag_search",
                            "arguments": {"query": "http mcp smoke", "top_k": 5},
                        },
                    },
                )
                health = client.post(
                    "/mcp",
                    json={
                        "jsonrpc": "2.0",
                        "id": 5,
                        "method": "tools/call",
                        "params": {"name": "rag_health", "arguments": {}},
                    },
                )

                self.assertEqual(200, initialize.status_code)
                self.assertEqual(200, tools_list.status_code)
                self.assertEqual(200, ingest.status_code)
                self.assertEqual(200, search.status_code)
                self.assertEqual(200, health.status_code)
                self.assertEqual("2024-11-05", initialize.json()["result"]["protocolVersion"])
                self.assertEqual(
                    ["rag_health", "rag_ingest_message", "rag_search"],
                    [tool["name"] for tool in tools_list.json()["result"]["tools"]],
                )
                self.assertFalse(ingest.json()["result"]["isError"])
                self.assertFalse(search.json()["result"]["isError"])
                self.assertFalse(health.json()["result"]["isError"])
            finally:
                service.close()

    def test_http_mcp_responses_declare_utf8_charset(self) -> None:
        client = TestClient(console_app)

        response = client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        )

        self.assertEqual("application/json; charset=utf-8", response.headers["content-type"])

    def test_http_mcp_tools_list_describes_utf8_arguments_and_examples(self) -> None:
        client = TestClient(console_app)

        response = client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        )
        tools = {
            tool["name"]: tool
            for tool in response.json()["result"]["tools"]
        }

        ingest_schema = tools["rag_ingest_message"]["inputSchema"]
        search_schema = tools["rag_search"]["inputSchema"]
        self.assertIn("UTF-8", ingest_schema["properties"]["text"]["description"])
        self.assertEqual(
            "脱敏后的中文设计结论",
            ingest_schema["examples"][0]["text"],
        )
        self.assertIn("UTF-8", search_schema["properties"]["query"]["description"])
        self.assertEqual("中文检索问题", search_schema["examples"][0]["query"])

    def test_http_mcp_rag_health_includes_agent_usage(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            service = RagService(
                store=SQLiteBlobVectorStore(str(Path(tmpdir) / "rag.db")),
                embedder=None,
                embedding_config_error="test embedding disabled",
                raw_md_dir=str(Path(tmpdir) / "raw-md"),
            )
            try:
                app = FastAPI()
                app.include_router(create_mcp_router(lambda: service))
                client = TestClient(app)

                response = client.post(
                    "/mcp",
                    json={
                        "jsonrpc": "2.0",
                        "id": 3,
                        "method": "tools/call",
                        "params": {"name": "rag_health", "arguments": {}},
                    },
                )
                payload = json.loads(response.json()["result"]["content"][0]["text"])
                usage = payload["agent_usage"]

                self.assertEqual("UTF-8", usage["encoding"])
                self.assertEqual(
                    "application/json; charset=utf-8",
                    usage["content_type"],
                )
                self.assertEqual(
                    ["rag_health", "rag_ingest_message", "rag_search"],
                    list(usage["tools"]),
                )
                self.assertEqual(
                    "脱敏后的中文设计结论",
                    usage["few_shot"]["rag_ingest_message"]["text"],
                )
            finally:
                service.close()


if __name__ == "__main__":
    unittest.main()
