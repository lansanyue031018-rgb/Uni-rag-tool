from __future__ import annotations

import unittest
import importlib.util
import warnings
from pathlib import Path

from fastapi import FastAPI

warnings.filterwarnings(
    "ignore",
    message="Using `httpx` with `starlette.testclient` is deprecated.*",
)

from fastapi.testclient import TestClient

from vecmem.console_api.app import app as console_app
from vecmem.console_api.modules import create_modules_router
from vecmem.core.config import ModuleConfiguration
from vecmem.core.defaults import build_default_registry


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
            {"embedding", "vectorstore", "retrieval", "evaluation", "visualization"},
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

        response = client.get("/modules")

        self.assertEqual(200, response.status_code)
        self.assertTrue(response.json()["modules"])


if __name__ == "__main__":
    unittest.main()
