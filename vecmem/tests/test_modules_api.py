from __future__ import annotations

import unittest
import importlib.util
import subprocess
import sys
import warnings
from pathlib import Path
from urllib.error import URLError
from unittest.mock import patch

from fastapi import FastAPI

warnings.filterwarnings(
    "ignore",
    message="Using `httpx` with `starlette.testclient` is deprecated.*",
)

from fastapi.testclient import TestClient

from vecmem.console_api.app import app as console_app
from vecmem.console_api.interface import create_interface_router
from vecmem.console_api.modules import create_modules_router
from vecmem.core.config import ModuleConfiguration
from vecmem.core.defaults import build_default_registry
from vecmem.interface_gateway.registry import InterfaceRegistry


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
                "vectorstore",
                "retrieval",
                "rerank",
                "evaluation",
                "visualization",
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
        self.assertEqual("该模块敬请期待", payload["message"])

    def test_dashboard_source_exposes_module_observability(self) -> None:
        dashboard_root = (
            Path(__file__).parents[1]
            / "plugins"
            / "vecmem-manager"
            / "dashboard"
        )
        dashboard = (dashboard_root / "dist" / "index.js").read_text(encoding="utf-8")

        self.assertIn('BASE + "/modules"', dashboard)
        self.assertIn("敬请期待", dashboard)

    def test_dashboard_plugin_exposes_modules_endpoint(self) -> None:
        plugin_api = (
            Path(__file__).parents[1]
            / "plugins"
            / "vecmem-manager"
            / "dashboard"
            / "plugin_api.py"
        )
        spec = importlib.util.spec_from_file_location("vecmem_manager_plugin_api", plugin_api)
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        app = FastAPI()
        app.include_router(module.router)
        client = TestClient(app)

        upstream_payload = {
            "ok": True,
            "modules": [{"id": "pgvector", "status": "coming_soon"}],
            "count": 1,
        }
        with patch.object(
            module,
            "_fetch_console_json",
            return_value=upstream_payload,
        ) as fetch:
            response = client.get("/modules")

        self.assertEqual(200, response.status_code)
        self.assertEqual(upstream_payload, response.json())
        fetch.assert_called_once_with("/api/modules")

    def test_dashboard_modules_endpoint_reports_console_unavailable(self) -> None:
        plugin_api = (
            Path(__file__).parents[1]
            / "plugins"
            / "vecmem-manager"
            / "dashboard"
            / "plugin_api.py"
        )
        spec = importlib.util.spec_from_file_location("vecmem_manager_plugin_api", plugin_api)
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        app = FastAPI()
        app.include_router(module.router)
        client = TestClient(app)

        with patch.object(module, "urlopen", side_effect=URLError("offline")):
            response = client.get("/modules")

        self.assertEqual(503, response.status_code)
        self.assertEqual(
            "CONSOLE_API_UNAVAILABLE",
            response.json()["detail"]["code"],
        )

    def test_dashboard_plugin_imports_without_repository_package(self) -> None:
        plugin_api = (
            Path(__file__).parents[1]
            / "plugins"
            / "vecmem-manager"
            / "dashboard"
            / "plugin_api.py"
        )
        script = (
            "import importlib.util\n"
            f"path = {str(plugin_api)!r}\n"
            "spec = importlib.util.spec_from_file_location('isolated_plugin_api', path)\n"
            "module = importlib.util.module_from_spec(spec)\n"
            "spec.loader.exec_module(module)\n"
        )

        result = subprocess.run(
            [sys.executable, "-I", "-c", script],
            cwd=plugin_api.parent,
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertEqual(0, result.returncode, result.stderr)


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
        self.assertIn("rest_api_connector", connector_ids)
        self.assertIn("openclaw_mcp_connector", connector_ids)
        self.assertEqual(
            ["rag_health", "rag_ingest_message", "rag_search"],
            payload["agent_exposed_tools"],
        )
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


if __name__ == "__main__":
    unittest.main()
